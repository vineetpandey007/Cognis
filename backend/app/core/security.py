import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import uuid4
import jwt
from app.core.config import settings

ACCESS_TOKEN_COOKIE = "cognis_access_token"
PASSWORD_HASH_ITERATIONS = 600_000
LEGACY_PASSWORD_HASH_ITERATIONS = 120_000


def hash_password(plain_password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        plain_password.encode("utf-8"),
        salt.encode("utf-8"),
        PASSWORD_HASH_ITERATIONS,
    )
    return f"{PASSWORD_HASH_ITERATIONS}${salt}${dk.hex()}"


def _parse_password_hash(stored_hash: str) -> tuple[int, str, str]:
    parts = stored_hash.split("$")
    if len(parts) == 2:
        salt, expected_hex = parts
        return LEGACY_PASSWORD_HASH_ITERATIONS, salt, expected_hex
    if len(parts) == 3:
        iterations_text, salt, expected_hex = parts
        iterations = int(iterations_text)
        if iterations <= 0:
            raise ValueError("Password hash iterations must be positive")
        return iterations, salt, expected_hex
    raise ValueError("Invalid password hash format")


def verify_password(plain_password: str, stored_hash: str) -> bool:
    try:
        iterations, salt, expected_hex = _parse_password_hash(stored_hash)
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            salt.encode("utf-8"),
            iterations,
        )
        return hmac.compare_digest(dk.hex(), expected_hex)
    except ValueError:
        return False


def password_needs_rehash(stored_hash: str) -> bool:
    try:
        iterations, _, _ = _parse_password_hash(stored_hash)
    except ValueError:
        return False
    return iterations != PASSWORD_HASH_ITERATIONS


def create_access_token(
    subject: str,
    role: str,
    token_version: int,
    expires_delta: Optional[timedelta] = None,
) -> str:
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {
        "sub": str(subject),
        "role": role,
        "token_version": token_version,
        "jti": str(uuid4()),
        "exp": expire,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except jwt.PyJWTError:
        return None
