import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, status
from sqlalchemy import case, update
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.mailer import send_otp_email
from app.models.entities import OtpCode, OtpResendCooldown

OTP_RESEND_COOLDOWN_SECONDS = 30
OTP_MAX_VERIFICATION_ATTEMPTS = 5


def _dialect_insert(db: Session, model):
    dialect = db.get_bind().dialect.name
    if dialect == "sqlite":
        return sqlite_insert(model)
    if dialect == "postgresql":
        return postgresql_insert(model)
    raise RuntimeError(f"Unsupported database dialect for atomic OTP operations: {dialect}")


def _hash_otp(email: str, purpose: str, otp_code: str) -> str:
    msg = f"{email.lower()}:{purpose}:{otp_code}".encode("utf-8")
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def claim_otp_resend_cooldown(db: Session, email: str, purpose: str) -> None:
    norm_email = email.strip().lower()
    now = datetime.now(timezone.utc)
    cooldown_key = _hash_otp(norm_email, purpose, "otp-resend-cooldown")
    cooldown_until = now + timedelta(seconds=OTP_RESEND_COOLDOWN_SECONDS)
    cooldown_insert = _dialect_insert(db, OtpResendCooldown).values(
        key_hash=cooldown_key,
        next_allowed_at=cooldown_until,
    )
    db.query(OtpResendCooldown).filter(
        OtpResendCooldown.next_allowed_at < now - timedelta(days=1)
    ).delete(synchronize_session=False)
    cooldown_statement = cooldown_insert.on_conflict_do_update(
        index_elements=[OtpResendCooldown.key_hash],
        set_={
            "next_allowed_at": case(
                (OtpResendCooldown.next_allowed_at <= now, cooldown_until),
                else_=OtpResendCooldown.next_allowed_at,
            )
        },
    ).returning(OtpResendCooldown.next_allowed_at)
    next_allowed_at = db.execute(cooldown_statement).scalar_one()
    if next_allowed_at.tzinfo is None:
        next_allowed_at = next_allowed_at.replace(tzinfo=timezone.utc)
    db.commit()
    if next_allowed_at != cooldown_until:
        wait_sec = max(1, int((next_allowed_at - now).total_seconds()) + 1)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Please wait {wait_sec}s before requesting another OTP.",
        )


def generate_and_send_otp(
    db: Session, email: str, purpose: str, *, cooldown_claimed: bool = False
) -> str:
    norm_email = email.strip().lower()
    now = datetime.now(timezone.utc)
    if not cooldown_claimed:
        claim_otp_resend_cooldown(db, norm_email, purpose)

    db.query(OtpCode).filter(
        OtpCode.email == norm_email, OtpCode.purpose == purpose, OtpCode.is_used == False  # noqa: E712
    ).update({"is_used": True})

    otp_code = f"{secrets.randbelow(1_000_000):06d}"
    record = OtpCode(
        email=norm_email,
        code_hash=_hash_otp(norm_email, purpose, otp_code),
        purpose=purpose,
        expires_at=now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
    )
    db.add(record)
    db.commit()

    return send_otp_email(norm_email, otp_code, purpose)


def verify_otp_code(db: Session, email: str, purpose: str, otp_code: str) -> None:
    norm_email = email.strip().lower()
    now = datetime.now(timezone.utc)

    record = (
        db.query(OtpCode)
        .filter(
            OtpCode.email == norm_email,
            OtpCode.purpose == purpose,
            OtpCode.is_used == False,  # noqa: E712
        )
        .order_by(OtpCode.created_at.desc())
        .with_for_update()
        .first()
    )

    expected = _hash_otp(norm_email, purpose, otp_code)
    stored_hash = record.code_hash if record else "0" * 64
    code_matches = hmac.compare_digest(stored_hash, expected)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OTP code.",
        )

    exp = record.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if now >= exp or record.attempts >= OTP_MAX_VERIFICATION_ATTEMPTS:
        db.execute(
            update(OtpCode)
            .where(OtpCode.otp_id == record.otp_id, OtpCode.is_used == False)  # noqa: E712
            .values(is_used=True)
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OTP code.",
        )

    active_code = (
        OtpCode.otp_id == record.otp_id,
        OtpCode.is_used == False,  # noqa: E712
        OtpCode.expires_at > now,
        OtpCode.attempts < OTP_MAX_VERIFICATION_ATTEMPTS,
    )
    if code_matches:
        result = db.execute(
            update(OtpCode)
            .where(*active_code)
            .values(is_used=True)
            .execution_options(synchronize_session=False)
        )
        db.commit()
        if result.rowcount == 1:
            return
    else:
        db.execute(
            update(OtpCode)
            .where(*active_code)
            .values(
                attempts=OtpCode.attempts + 1,
                is_used=case(
                    (OtpCode.attempts + 1 >= OTP_MAX_VERIFICATION_ATTEMPTS, True),
                    else_=False,
                ),
            )
            .execution_options(synchronize_session=False)
        )
        db.commit()

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid or expired OTP code.",
    )
