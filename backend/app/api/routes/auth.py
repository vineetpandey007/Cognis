import hashlib
import hmac
import logging
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import case
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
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
from app.models.entities import AuthRateLimit, RevokedToken, User, Course, Enrollment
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
logger = logging.getLogger(__name__)

_AUTH_RATE_LIMIT_WINDOW_SECONDS = 60
_AUTH_RATE_LIMIT_IP_MAX = 60
_AUTH_RATE_LIMIT_IDENTIFIER_MAX = 10


def _auth_rate_limit_key(scope: str, identity: str) -> str:
    value = f"{scope}:{identity.strip().lower()}".encode("utf-8")
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), value, hashlib.sha256).hexdigest()


def _increment_auth_rate_limit(db: Session, key_hash: str, now: datetime) -> int:
    dialect = db.get_bind().dialect.name
    if dialect == "sqlite":
        insert = sqlite_insert(AuthRateLimit)
    elif dialect == "postgresql":
        insert = postgresql_insert(AuthRateLimit)
    else:
        raise RuntimeError(f"Unsupported database dialect for atomic auth rate limits: {dialect}")

    expired_window = AuthRateLimit.window_started_at <= now - timedelta(
        seconds=_AUTH_RATE_LIMIT_WINDOW_SECONDS
    )
    statement = insert.values(
        key_hash=key_hash,
        window_started_at=now,
        request_count=1,
    ).on_conflict_do_update(
        index_elements=[AuthRateLimit.key_hash],
        set_={
            "window_started_at": case(
                (expired_window, now),
                else_=AuthRateLimit.window_started_at,
            ),
            "request_count": case(
                (expired_window, 1),
                else_=AuthRateLimit.request_count + 1,
            ),
        },
    ).returning(AuthRateLimit.request_count)
    return db.execute(statement).scalar_one()


def enforce_auth_rate_limit(db: Session, request: Request, identifier: str, route: str) -> None:
    now = datetime.now(timezone.utc)
    ip_address = request.client.host if request.client else "unknown"
    email_count = _increment_auth_rate_limit(db, _auth_rate_limit_key("email", identifier), now)
    ip_count = _increment_auth_rate_limit(
        db,
        _auth_rate_limit_key(f"ip:{route}", ip_address),
        now,
    )
    db.query(AuthRateLimit).filter(
        AuthRateLimit.window_started_at < now - timedelta(days=1)
    ).delete(synchronize_session=False)
    db.commit()
    if email_count > _AUTH_RATE_LIMIT_IDENTIFIER_MAX or ip_count > _AUTH_RATE_LIMIT_IP_MAX:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts",
        )


def _otp_dispatch_response(email: str) -> OtpDispatchResponse:
    return OtpDispatchResponse(
        message="If this address is eligible, you'll receive a 6-digit code.",
        email=email,
        delivery_mode="accepted",
    )


def _send_otp_without_disclosing_eligibility(db: Session, email: str, purpose: str) -> None:
    try:
        otp_service.generate_and_send_otp(db, email, purpose)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            return
        if exc.status_code not in {
            status.HTTP_502_BAD_GATEWAY,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        }:
            raise
        logger.error("OTP email dispatch failed with HTTP %s", exc.status_code)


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
    enforce_auth_rate_limit(db, request, payload.email, "register")
    genuine_email = validate_genuine_email(payload.email, check_dns=settings.VERIFY_EMAIL_DNS)

    existing = db.query(User).filter(User.email == genuine_email).first()
    if existing:
        return _otp_dispatch_response(genuine_email)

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
    _send_otp_without_disclosing_eligibility(db, genuine_email, "verify_email")
    return _otp_dispatch_response(genuine_email)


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
def verify_email(
    payload: VerifyOtpPayload,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    norm_email = payload.email.strip().lower()
    enforce_auth_rate_limit(db, request, norm_email, "verify_email")
    otp_service.verify_otp_code(db, norm_email, "verify_email", payload.otp_code)
    user = db.query(User).filter(User.email == norm_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired OTP code.")

    user.is_verified = True
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=str(user.user_id), role=user.role, token_version=user.token_version)
    set_auth_cookie(response, token)
    return TokenResponse(user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse, response_model_exclude_none=True)
def login(payload: UserLogin, request: Request, response: Response, db: Session = Depends(get_db)):
    enforce_auth_rate_limit(db, request, payload.email, "login")
    user = authenticate_password(payload, db)
    token = create_access_token(subject=str(user.user_id), role=user.role, token_version=user.token_version)
    set_auth_cookie(response, token)
    return TokenResponse(user=UserOut.model_validate(user))


@router.post("/token", response_model=TokenResponse, response_model_exclude_none=True)
def create_bearer_token(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    enforce_auth_rate_limit(db, request, payload.email, "token")
    user = authenticate_password(payload, db)
    token = create_access_token(subject=str(user.user_id), role=user.role, token_version=user.token_version)
    return TokenResponse(access_token=token, token_type="bearer", user=UserOut.model_validate(user))


@router.post("/forgot-password", response_model=OtpDispatchResponse)
@router.post("/resend-otp", response_model=OtpDispatchResponse)
@router.post("/otp/request", response_model=OtpDispatchResponse)
def request_otp(payload: OtpRequestPayload, request: Request, db: Session = Depends(get_db)):
    enforce_auth_rate_limit(db, request, payload.email, "otp_request")
    norm_email = payload.email.strip().lower()
    otp_service.claim_otp_resend_cooldown(db, norm_email, payload.purpose)
    user = db.query(User).filter(User.email == norm_email).first()
    eligible = user is not None and (payload.purpose != "login" or user.is_verified)
    if eligible:
        try:
            otp_service.generate_and_send_otp(
                db,
                norm_email,
                payload.purpose,
                cooldown_claimed=True,
            )
        except HTTPException as exc:
            if exc.status_code not in {
                status.HTTP_502_BAD_GATEWAY,
                status.HTTP_503_SERVICE_UNAVAILABLE,
            }:
                raise
            logger.error("OTP email dispatch failed with HTTP %s", exc.status_code)
    return _otp_dispatch_response(norm_email)


@router.post("/login-otp", response_model=TokenResponse, response_model_exclude_none=True)
def login_with_otp(
    payload: VerifyOtpPayload,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    norm_email = payload.email.strip().lower()
    enforce_auth_rate_limit(db, request, norm_email, "login_otp")
    otp_service.verify_otp_code(db, norm_email, "login", payload.otp_code)
    user = db.query(User).filter(User.email == norm_email).first()
    if not user or not user.is_verified:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired OTP code.")

    token = create_access_token(subject=str(user.user_id), role=user.role, token_version=user.token_version)
    set_auth_cookie(response, token)
    return TokenResponse(user=UserOut.model_validate(user))


@router.post("/reset-password", response_model=TokenResponse, response_model_exclude_none=True)
def reset_password(
    payload: ResetPasswordPayload,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    norm_email = payload.email.strip().lower()
    enforce_auth_rate_limit(db, request, norm_email, "reset_password")
    otp_service.verify_otp_code(db, norm_email, "reset_password", payload.otp_code)
    user = db.query(User).filter(User.email == norm_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired OTP code.")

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
