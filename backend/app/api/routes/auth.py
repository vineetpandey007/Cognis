from datetime import datetime, timezone
from collections import OrderedDict
from threading import Lock
from time import monotonic
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import get_db
from app.core.mailer import validate_genuine_email
from app.core.security import (
    ACCESS_TOKEN_COOKIE,
    decode_access_token,
    hash_password,
    password_needs_rehash,
    verify_password,
    create_access_token,
)
from app.models.entities import RevokedToken, User, Course, Enrollment
from app.schemas.payloads import (
    UserRegister,
    UserLogin,
    TokenResponse,
    UserOut,
    OtpRequestPayload,
    VerifyOtpPayload,
    ResetPasswordPayload,
    OtpDispatchResponse,
)
from app.api.deps import get_current_user, require_analyst_admin
from app.services import otp_service

router = APIRouter(prefix="/auth", tags=["Authentication"])

# shortcut: in-memory limits reset on restart and are per-process; use shared storage for multi-worker deployments.
_AUTH_RATE_LIMIT_WINDOW_SECONDS = 60
_AUTH_RATE_LIMIT_IP_MAX = 60
_AUTH_RATE_LIMIT_IDENTIFIER_MAX = 10
_AUTH_RATE_LIMIT_MAX_KEYS = 10_000
_auth_attempts: OrderedDict[tuple[str, str], tuple[float, int]] = OrderedDict()
_auth_attempts_lock = Lock()
_last_auth_prune = 0.0


def _record_auth_attempt(key: tuple[str, str], now: float, limit: int) -> bool:
    window_start, count = _auth_attempts.get(key, (now, 0))
    if now - window_start >= _AUTH_RATE_LIMIT_WINDOW_SECONDS:
        window_start, count = now, 0
    if key not in _auth_attempts and len(_auth_attempts) >= _AUTH_RATE_LIMIT_MAX_KEYS:
        _auth_attempts.popitem(last=False)
    count += 1
    _auth_attempts[key] = (window_start, count)
    _auth_attempts.move_to_end(key)
    return count <= limit


def enforce_auth_rate_limit(request: Request, identifier: str):
    global _last_auth_prune
    now = monotonic()
    ip_address = request.client.host if request.client else "unknown"
    with _auth_attempts_lock:
        if not _record_auth_attempt(("ip", ip_address), now, _AUTH_RATE_LIMIT_IP_MAX):
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many authentication attempts")

        if now - _last_auth_prune >= _AUTH_RATE_LIMIT_WINDOW_SECONDS:
            for key, (window_start, _) in list(_auth_attempts.items()):
                if now - window_start >= _AUTH_RATE_LIMIT_WINDOW_SECONDS:
                    del _auth_attempts[key]
            _last_auth_prune = now

        if not _record_auth_attempt(
            ("identifier", identifier.strip().lower()),
            now,
            _AUTH_RATE_LIMIT_IDENTIFIER_MAX,
        ):
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many authentication attempts")


def set_auth_cookie(response: Response, token: str):
    effective_secure = settings.COOKIE_SECURE or settings.COOKIE_SAMESITE.lower() == "none"
    response.set_cookie(
        key=ACCESS_TOKEN_COOKIE,
        value=token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=effective_secure,
        samesite=settings.COOKIE_SAMESITE,
        domain=settings.COOKIE_DOMAIN,
        path="/",
    )


def authenticate_password(payload: UserLogin, db: Session) -> User:
    norm_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == norm_email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified yet. Please complete OTP email verification.",
        )
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
        db.commit()
    return user


@router.post("/register", response_model=OtpDispatchResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, request: Request, db: Session = Depends(get_db)):
    enforce_auth_rate_limit(request, payload.email)
    genuine_email = validate_genuine_email(payload.email, check_dns=settings.VERIFY_EMAIL_DNS)

    existing = db.query(User).filter(User.email == genuine_email).first()
    if existing:
        if not existing.is_verified:
            mode = otp_service.generate_and_send_otp(db, genuine_email, "verify_email")
            return OtpDispatchResponse(
                message="Account pending verification. A fresh 6-digit OTP has been sent.",
                email=genuine_email,
                delivery_mode=mode,
            )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    user = User(
        full_name=payload.full_name.strip(),
        email=genuine_email,
        password_hash=hash_password(payload.password),
        role="student",
        cohort=payload.cohort,
        is_verified=False,
    )
    db.add(user)
    db.flush()

    if user.role == "student":
        courses = db.query(Course).all()
        for c in courses:
            db.add(Enrollment(user_id=user.user_id, course_id=c.course_id))

    db.commit()
    mode = otp_service.generate_and_send_otp(db, genuine_email, "verify_email")
    return OtpDispatchResponse(
        message="Registration initiated. Verify your email with the 6-digit OTP to activate your account.",
        email=genuine_email,
        delivery_mode=mode,
    )


@router.post("/admin/provision", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def provision_admin(
    payload: UserRegister,
    _admin: User = Depends(require_analyst_admin),
    db: Session = Depends(get_db),
):
    genuine_email = validate_genuine_email(payload.email, check_dns=settings.VERIFY_EMAIL_DNS)
    if db.query(User).filter(User.email == genuine_email).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    user = User(
        full_name=payload.full_name.strip(),
        email=genuine_email,
        password_hash=hash_password(payload.password),
        role="analyst_admin",
        cohort=payload.cohort,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/verify-email", response_model=TokenResponse, response_model_exclude_none=True)
def verify_email(payload: VerifyOtpPayload, response: Response, db: Session = Depends(get_db)):
    norm_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == norm_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")

    otp_service.verify_otp_code(db, norm_email, "verify_email", payload.otp_code)
    user.is_verified = True
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=str(user.user_id), role=user.role, token_version=user.token_version)
    set_auth_cookie(response, token)
    return TokenResponse(user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse, response_model_exclude_none=True)
def login(payload: UserLogin, request: Request, response: Response, db: Session = Depends(get_db)):
    enforce_auth_rate_limit(request, payload.email)
    user = authenticate_password(payload, db)
    token = create_access_token(subject=str(user.user_id), role=user.role, token_version=user.token_version)
    set_auth_cookie(response, token)
    return TokenResponse(user=UserOut.model_validate(user))


@router.post("/token", response_model=TokenResponse, response_model_exclude_none=True)
def create_bearer_token(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    enforce_auth_rate_limit(request, payload.email)
    user = authenticate_password(payload, db)
    token = create_access_token(subject=str(user.user_id), role=user.role, token_version=user.token_version)
    return TokenResponse(access_token=token, token_type="bearer", user=UserOut.model_validate(user))


@router.post("/forgot-password", response_model=OtpDispatchResponse)
@router.post("/resend-otp", response_model=OtpDispatchResponse)
@router.post("/otp/request", response_model=OtpDispatchResponse)
def request_otp(payload: OtpRequestPayload, request: Request, db: Session = Depends(get_db)):
    enforce_auth_rate_limit(request, payload.email)
    norm_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == norm_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No registered account found for this email")

    if payload.purpose == "login" and not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified yet. Please verify your email first.",
        )

    mode = otp_service.generate_and_send_otp(db, norm_email, payload.purpose)
    return OtpDispatchResponse(
        message=f"A 6-digit OTP has been sent to {norm_email}.",
        email=norm_email,
        delivery_mode=mode,
    )


@router.post("/login-otp", response_model=TokenResponse, response_model_exclude_none=True)
def login_with_otp(payload: VerifyOtpPayload, response: Response, db: Session = Depends(get_db)):
    norm_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == norm_email).first()
    if not user or not user.is_verified:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Verified account not found")

    otp_service.verify_otp_code(db, norm_email, "login", payload.otp_code)
    token = create_access_token(subject=str(user.user_id), role=user.role, token_version=user.token_version)
    set_auth_cookie(response, token)
    return TokenResponse(user=UserOut.model_validate(user))


@router.post("/reset-password", response_model=TokenResponse, response_model_exclude_none=True)
def reset_password(payload: ResetPasswordPayload, response: Response, db: Session = Depends(get_db)):
    norm_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == norm_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")

    otp_service.verify_otp_code(db, norm_email, "reset_password", payload.otp_code)
    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    user.is_verified = True
    db.commit()
    set_auth_cookie(
        response,
        create_access_token(
            subject=str(user.user_id),
            role=user.role,
            token_version=user.token_version,
        ),
    )
    return TokenResponse(user=UserOut.model_validate(user))


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get(ACCESS_TOKEN_COOKIE)
    authorization = request.headers.get("authorization", "")
    if not token and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()

    payload = decode_access_token(token) if token else None
    jti = payload.get("jti") if payload else None
    if payload and payload.get("sub") is not None:
        try:
            user_id = int(payload["sub"])
        except (TypeError, ValueError):
            user_id = None
        if user_id is not None:
            db.query(User).filter(User.user_id == user_id).update(
                {User.token_version: User.token_version + 1},
                synchronize_session=False,
            )
    now = datetime.now(timezone.utc)
    db.query(RevokedToken).filter(RevokedToken.expires_at < now).delete(synchronize_session=False)
    if jti and payload.get("exp") is not None:
        try:
            with db.begin_nested():
                db.add(RevokedToken(
                    jti=jti,
                    expires_at=datetime.fromtimestamp(payload["exp"], timezone.utc),
                ))
                db.flush()
        except IntegrityError:
            pass
    db.commit()

    effective_secure = settings.COOKIE_SECURE or settings.COOKIE_SAMESITE.lower() == "none"
    response.delete_cookie(
        key=ACCESS_TOKEN_COOKIE,
        path="/",
        httponly=True,
        secure=effective_secure,
        samesite=settings.COOKIE_SAMESITE,
        domain=settings.COOKIE_DOMAIN,
    )
    return {"message": "Logged out"}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user
