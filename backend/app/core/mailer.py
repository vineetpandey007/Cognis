import re
import html
import httpx
from email_validator import validate_email, EmailNotValidError
from fastapi import HTTPException, status
from app.core.config import settings

DISPOSABLE_DOMAINS = {
    "mailinator.com", "guerrillamail.com", "guerrillamail.org", "sharklasers.com",
    "10minutemail.com", "10minutemail.net", "tempmail.com", "temp-mail.org",
    "temp-mail.io", "yopmail.com", "yopmail.fr", "yopmail.net", "trashmail.com",
    "throwawaymail.com", "getnada.com", "nada.email", "fakeinbox.com",
    "maildrop.cc", "dispostable.com", "mintemail.com", "mohmal.com",
    "emailondeck.com", "mytemp.email", "mailnesia.com", "burnermail.io",
    "tempr.email", "discard.email", "spamgourmet.com", "mailcatch.com",
    "example.com", "example.org", "example.net", "test.com", "fake.com",
}


def validate_genuine_email(email: str, check_dns: bool = True) -> str:
    cleaned = email.strip().lower()
    domain = cleaned.split("@")[-1] if "@" in cleaned else ""
    if domain in DISPOSABLE_DOMAINS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Disposable or temporary email domains are not allowed. Please use a genuine email address.",
        )
    try:
        info = validate_email(cleaned, check_deliverability=check_dns)
        return info.normalized.lower()
    except EmailNotValidError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid or undeliverable email address: {exc}",
        )


def validate_strong_password(password: str) -> str:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not re.search(r"[A-Z]", password):
        raise ValueError("Password must include at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        raise ValueError("Password must include at least one lowercase letter.")
    if not re.search(r"\d", password):
        raise ValueError("Password must include at least one number.")
    if not re.search(r"[^A-Za-z0-9\s]", password):
        raise ValueError("Password must include at least one special character.")
    return password


def send_otp_email(to_email: str, otp_code: str, purpose: str) -> str:
    purpose_labels = {
        "verify_email": "Email Verification",
        "login": "Login OTP",
        "reset_password": "Password Reset",
    }
    purpose_label = purpose_labels.get(purpose, "Security Verification")
    subject = f"Cognis — {purpose_label}"
    body = (
        f"Hello,\n\n"
        f"Your Cognis {purpose_label} code is: {otp_code}\n\n"
        f"This code expires in {settings.OTP_EXPIRE_MINUTES} minutes. "
        f"Never share this code with anyone.\n\n"
        f"— Cognis Security"
    )
    html_body = (
        "<!doctype html><html><body>"
        "<p>Hello,</p>"
        f"<p>Your Cognis {html.escape(purpose_label)} code is: "
        f"<strong>{html.escape(otp_code)}</strong></p>"
        f"<p>This code expires in {settings.OTP_EXPIRE_MINUTES} minutes. Never share it with anyone.</p>"
        "<p>— Cognis Security</p>"
        "</body></html>"
    )

    if not settings.BREVO_API_KEY or not settings.MAIL_FROM_EMAIL:
        if settings.OTP_DEV_MODE:
            print(
                f"\n[COGNIS OTP - OPT-IN DEV MODE] To: {to_email}; "
                f"Purpose: {purpose_label}; Code: {otp_code}\n",
                flush=True,
            )
            return "console_dev"
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OTP email delivery is not configured. Set BREVO_API_KEY and MAIL_FROM_EMAIL.",
        )

    try:
        response = httpx.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={
                "api-key": settings.BREVO_API_KEY,
                "accept": "application/json",
                "content-type": "application/json",
            },
            json={
                "sender": {"name": settings.MAIL_FROM_NAME, "email": settings.MAIL_FROM_EMAIL},
                "to": [{"email": to_email}],
                "subject": subject,
                "textContent": body,
                "htmlContent": html_body,
            },
            timeout=10,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OTP email delivery failed. Please try again later.",
        ) from exc
    return "brevo"
