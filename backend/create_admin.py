import getpass
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.mailer import validate_genuine_email, validate_strong_password
from app.core.security import hash_password
from app.models.entities import User


def create_first_admin(db: Session, full_name: str, email: str, password: str) -> bool:
    full_name = full_name.strip()
    if not full_name:
        raise ValueError("Full name cannot be empty.")

    normalized_email = validate_genuine_email(email, check_dns=settings.VERIFY_EMAIL_DNS)
    validate_strong_password(password)

    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        if existing.role == "analyst_admin":
            return False
        raise ValueError("That email already belongs to a non-admin account.")

    if db.query(User).filter(User.role == "analyst_admin").first():
        raise ValueError("An administrator already exists; bootstrap is only for the first admin.")

    db.add(
        User(
            full_name=full_name,
            email=normalized_email,
            password_hash=hash_password(password),
            role="analyst_admin",
            cohort="STAFF",
            is_verified=True,
        )
    )
    db.commit()
    return True


def main() -> None:
    full_name = input("Administrator name: ")
    email = input("Administrator email: ")
    password = getpass.getpass("Administrator password: ")
    confirmation = getpass.getpass("Confirm administrator password: ")
    if password != confirmation:
        raise ValueError("Passwords do not match.")

    db = SessionLocal()
    try:
        created = create_first_admin(db, full_name, email, password)
    finally:
        db.close()

    print("Administrator created." if created else "Administrator already exists; no changes made.")


if __name__ == "__main__":
    main()
