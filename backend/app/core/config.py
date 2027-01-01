import secrets
from typing import List, Literal, Optional
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "Cognis — LMS & Data Analytics Suite"
    ENVIRONMENT: str = "development"
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720
    DATABASE_URL: str = "sqlite:///./cognis.db"
    AUTO_MIGRATE: bool = True
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    COOKIE_DOMAIN: Optional[str] = None

    @field_validator("COOKIE_SAMESITE", mode="before")
    @classmethod
    def normalize_cookie_samesite(cls, value: object) -> object:
        return value.lower() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_production_secret_key(self) -> "Settings":
        if self.ENVIRONMENT.strip().lower() in {"production", "prod"}:
            secret_key = self.SECRET_KEY.strip()
            placeholders = {
                "dev-secret-key-replace-in-prod-9f8e7d6c5b4a",
                "change-this-to-a-long-random-secret-key-in-production",
            }
            if len(secret_key) < 32 or secret_key in placeholders:
                raise ValueError(
                    "SECRET_KEY must be at least 32 characters and must not use a development placeholder in production."
                )
        elif not self.SECRET_KEY.strip() or self.SECRET_KEY.strip() in {
            "dev-secret-key-replace-in-prod-9f8e7d6c5b4a",
            "change-this-to-a-long-random-secret-key-in-production",
        }:
            self.SECRET_KEY = secrets.token_urlsafe(48)
        return self

    # Genuine Email & OTP Settings
    VERIFY_EMAIL_DNS: bool = True
    OTP_EXPIRE_MINUTES: int = 10
    BREVO_API_KEY: str = ""
    MAIL_FROM_EMAIL: str = ""
    MAIL_FROM_NAME: str = "Cognis"
    OTP_DEV_MODE: bool = False

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


settings = Settings()
