from datetime import datetime, timedelta, timezone
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import pytest
import jwt
from unittest.mock import MagicMock
from alembic import command
from alembic.config import Config
from fastapi import HTTPException, Request, Response
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.main import app
from app.core.config import Settings, settings
from app.core.database import Base, get_db
import app.core.database as database
from app.api.routes import auth as auth_routes
from app.api.routes.auth import set_auth_cookie
from app.models.entities import (
    AuthRateLimit,
    Course,
    CourseModule,
    OtpCode,
    OtpResendCooldown,
    QuizQuestion,
    RevokedToken,
    TelemetryEvent,
    User,
)
from app.services import otp_service
from app.services.course_module_service import backfill_course_modules
from app.services.lms_service import backfill_quiz_questions
from app.core.security import PASSWORD_HASH_ITERATIONS, create_access_token, hash_password, verify_password
from app.core import mailer
import create_admin

engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)
EXPECTED_TABLES = {
    "users",
    "otp_codes",
    "auth_rate_limits",
    "otp_resend_cooldowns",
    "revoked_tokens",
    "courses",
    "course_modules",
    "enrollments",
    "quiz_questions",
    "telemetry_events",
    "audit_logs",
}


def _legacy_password_hash(plain_password: str) -> str:
    salt = "legacy-test-salt"
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        plain_password.encode("utf-8"),
        salt.encode("utf-8"),
        120_000,
    )
    return f"{salt}${digest.hex()}"


def _create_verified_test_user(email: str, password: str, role: str = "student") -> int:
    db = TestingSessionLocal()
    db.query(User).filter(User.email == email).delete()
    user = User(
        full_name="Session Invalidation Test",
        email=email,
        password_hash=hash_password(password),
        role=role,
        cohort="test",
        is_verified=True,
    )
    db.add(user)
    db.commit()
    user_id = user.user_id
    db.close()
    return user_id


def setup_module(_module):
    settings.VERIFY_EMAIL_DNS = False
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    course = Course(title="SQL & BI", domain="Data Analytics", total_modules=5)
    db.add(course)
    db.flush()
    db.add_all(
        CourseModule(
            course_id=course.course_id,
            module_number=number,
            title=f"Module {number}",
            content_summary=f"Summary for module {number}.",
        )
        for number in range(1, 6)
    )
    backfill_quiz_questions(db)
    db.commit()
    db.close()


def test_alembic_upgrade_creates_all_tables(tmp_path, monkeypatch):
    database_path = str(tmp_path / "migrations.db").replace("\\", "/")
    database_url = f"sqlite:///{database_path}"
    monkeypatch.setattr(settings, "DATABASE_URL", database_url)
    alembic_config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))

    command.upgrade(alembic_config, "head")

    migrated_engine = create_engine(database_url)
    try:
        table_names = set(inspect(migrated_engine).get_table_names())
        assert table_names - {"alembic_version"} == EXPECTED_TABLES
        assert "alembic_version" in table_names
    finally:
        migrated_engine.dispose()


def test_token_version_migration_upgrade_and_downgrade(tmp_path, monkeypatch):
    database_path = str(tmp_path / "token-version-migration.db").replace("\\", "/")
    database_url = f"sqlite:///{database_path}"
    monkeypatch.setattr(settings, "DATABASE_URL", database_url)
    alembic_config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))

    command.upgrade(alembic_config, "00ef38f8f1bb")
    migrated_engine = create_engine(database_url)
    try:
        with migrated_engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users "
                    "(user_id, full_name, email, password_hash, role, cohort, is_verified, created_at) "
                    "VALUES (1, 'Existing User', 'existing@example.test', 'hash', 'student', 'test', 1, CURRENT_TIMESTAMP)"
                )
            )

        command.upgrade(alembic_config, "head")
        with migrated_engine.connect() as connection:
            assert connection.execute(
                text("SELECT token_version FROM users WHERE user_id = 1")
            ).scalar_one() == 0

        command.downgrade(alembic_config, "00ef38f8f1bb")
        assert "token_version" not in {column["name"] for column in inspect(migrated_engine).get_columns("users")}

        command.upgrade(alembic_config, "head")
        with migrated_engine.connect() as connection:
            assert connection.execute(
                text("SELECT token_version FROM users WHERE user_id = 1")
            ).scalar_one() == 0
    finally:
        migrated_engine.dispose()


def test_auth_state_migration_upgrade_and_downgrade(tmp_path, monkeypatch):
    database_path = str(tmp_path / "auth-state-migration.db").replace("\\", "/")
    database_url = f"sqlite:///{database_path}"
    monkeypatch.setattr(settings, "DATABASE_URL", database_url)
    alembic_config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    migrated_engine = create_engine(database_url)

    try:
        command.upgrade(alembic_config, "head")
        table_names = set(inspect(migrated_engine).get_table_names())
        assert {"auth_rate_limits", "otp_resend_cooldowns"} <= table_names

        command.downgrade(alembic_config, "5e1c2a94b7d0")
        table_names = set(inspect(migrated_engine).get_table_names())
        assert "auth_rate_limits" not in table_names
        assert "otp_resend_cooldowns" not in table_names

        command.upgrade(alembic_config, "head")
        table_names = set(inspect(migrated_engine).get_table_names())
        assert {"auth_rate_limits", "otp_resend_cooldowns"} <= table_names
    finally:
        migrated_engine.dispose()


def test_postgres_engine_normalizes_url_without_sqlite_connect_args(monkeypatch):
    captured = {}

    def capture_engine(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs

    monkeypatch.setattr(database, "create_engine", capture_engine)
    database.create_database_engine("postgres://user:password@localhost/cognis")

    assert captured["url"] == "postgresql://user:password@localhost/cognis"
    assert "connect_args" not in captured["kwargs"]


def test_healthz_reports_database_readiness():
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_auth_rate_limit_returns_429():
    payload = {"email": "rate-limit-test@example.com", "password": "incorrect"}
    responses = [client.post("/api/v1/auth/login", json=payload) for _ in range(11)]

    assert all(response.status_code == 401 for response in responses[:10])
    assert responses[10].status_code == 429


def test_hash_password_stores_current_iteration_count():
    stored_hash = hash_password("Strong@123")

    assert stored_hash.split("$", 1)[0] == str(PASSWORD_HASH_ITERATIONS) == "600000"
    assert verify_password("Strong@123", stored_hash)


@pytest.mark.parametrize("endpoint", ["login", "token"])
def test_legacy_password_login_rehashes_after_success(endpoint):
    password = "Strong@123"
    email = f"legacy-{endpoint}@cognis.dev"
    original_hash = _legacy_password_hash(password)
    db = TestingSessionLocal()
    db.add(User(
        full_name="Legacy Password User",
        email=email,
        password_hash=original_hash,
        role="student",
        is_verified=True,
    ))
    db.commit()
    db.close()

    response = TestClient(app).post(
        f"/api/v1/auth/{endpoint}",
        json={"email": email, "password": password},
    )

    assert response.status_code == 200
    db = TestingSessionLocal()
    upgraded_hash = db.query(User).filter(User.email == email).one().password_hash
    db.close()
    assert upgraded_hash != original_hash
    assert upgraded_hash.split("$", 1)[0] == str(PASSWORD_HASH_ITERATIONS)
    assert verify_password(password, upgraded_hash)


def test_failed_password_login_does_not_change_legacy_hash():
    email = "failed-legacy-login@cognis.dev"
    original_hash = _legacy_password_hash("Strong@123")
    db = TestingSessionLocal()
    db.add(User(
        full_name="Legacy Password User",
        email=email,
        password_hash=original_hash,
        role="student",
        is_verified=True,
    ))
    db.commit()
    db.close()

    response = TestClient(app).post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Wrong@123"},
    )

    assert response.status_code == 401
    db = TestingSessionLocal()
    unchanged_hash = db.query(User).filter(User.email == email).one().password_hash
    db.close()
    assert unchanged_hash == original_hash


def test_cookie_samesite_none_normalizes_and_forces_secure(monkeypatch):
    assert Settings(COOKIE_SAMESITE="NoNe", _env_file=None).COOKIE_SAMESITE == "none"
    monkeypatch.setattr(settings, "COOKIE_SAMESITE", "none")
    monkeypatch.setattr(settings, "COOKIE_SECURE", False)

    response = Response()
    set_auth_cookie(response, "test-token")
    set_cookie = response.headers["set-cookie"].lower()

    assert "samesite=none" in set_cookie
    assert "; secure" in set_cookie


@pytest.mark.parametrize(
    "secret_key",
    [
        "dev-secret-key-replace-in-prod-9f8e7d6c5b4a",
        "change-this-to-a-long-random-secret-key-in-production",
        "too-short",
        "",
    ],
)
def test_production_rejects_weak_or_placeholder_secret_keys(secret_key):
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(ENVIRONMENT="production", SECRET_KEY=secret_key, _env_file=None)


def test_production_accepts_configured_secret_key():
    settings_for_production = Settings(
        ENVIRONMENT="production",
        SECRET_KEY="random-production-secret-key-0123456789",
        _env_file=None,
    )

    assert settings_for_production.SECRET_KEY == "random-production-secret-key-0123456789"


def test_development_secret_key_is_generated_when_unconfigured():
    settings_for_development = Settings(ENVIRONMENT="development", SECRET_KEY="", _env_file=None)

    assert len(settings_for_development.SECRET_KEY) >= 32
    assert settings_for_development.SECRET_KEY not in {
        "dev-secret-key-replace-in-prod-9f8e7d6c5b4a",
        "change-this-to-a-long-random-secret-key-in-production",
    }


def test_disabled_user_tokens_are_rejected():
    db = TestingSessionLocal()
    user = User(
        full_name="Disabled Account",
        email="disabled-account@cognis.dev",
        password_hash=hash_password("NotARealPassword123!"),
        role="student",
        cohort="STAFF",
        is_verified=False,
    )
    db.add(user)
    db.commit()
    token = create_access_token(str(user.user_id), user.role, user.token_version)
    db.close()

    try:
        response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401
    finally:
        db = TestingSessionLocal()
        db.query(User).filter(User.email == "disabled-account@cognis.dev").delete()
        db.commit()
        db.close()


def test_brevo_email_sends_both_body_formats(monkeypatch):
    monkeypatch.setattr(settings, "BREVO_API_KEY", "brevo-test-key")
    monkeypatch.setattr(settings, "MAIL_FROM_EMAIL", "no-reply@example.test")
    monkeypatch.setattr(settings, "MAIL_FROM_NAME", "Cognis")
    monkeypatch.setattr(settings, "OTP_EXPIRE_MINUTES", 10)
    response = MagicMock()
    monkeypatch.setattr(mailer.httpx, "post", MagicMock(return_value=response))

    assert mailer.send_otp_email("user@example.test", "123456", "verify_email") == "brevo"

    mailer.httpx.post.assert_called_once()
    request = mailer.httpx.post.call_args
    assert request.args[0] == "https://api.brevo.com/v3/smtp/email"
    assert request.kwargs["timeout"] == 10
    assert request.kwargs["headers"]["api-key"] == "brevo-test-key"
    payload = request.kwargs["json"]
    assert payload["to"] == [{"email": "user@example.test"}]
    assert "Email Verification" in payload["textContent"]
    assert "expires in 10 minutes" in payload["textContent"]
    assert "123456" in payload["textContent"]
    assert "123456" in payload["htmlContent"]
    response.raise_for_status.assert_called_once()


def test_otp_email_requires_delivery_configuration(monkeypatch, capsys):
    monkeypatch.setattr(settings, "BREVO_API_KEY", "")
    monkeypatch.setattr(settings, "MAIL_FROM_EMAIL", "")
    post = MagicMock(side_effect=AssertionError("Brevo must not be called"))
    monkeypatch.setattr(mailer.httpx, "post", post)

    with pytest.raises(HTTPException) as error:
        mailer.send_otp_email("user@example.test", "654321", "login")

    assert error.value.status_code == 503
    assert "BREVO_API_KEY and MAIL_FROM_EMAIL" in error.value.detail
    post.assert_not_called()
    assert "654321" not in capsys.readouterr().out


def test_brevo_rejection_returns_gateway_error(monkeypatch):
    monkeypatch.setattr(settings, "BREVO_API_KEY", "brevo-test-key")
    monkeypatch.setattr(settings, "MAIL_FROM_EMAIL", "no-reply@example.test")
    response = MagicMock()
    response.raise_for_status.side_effect = mailer.httpx.HTTPStatusError(
        "provider rejected request", request=MagicMock(), response=MagicMock()
    )
    monkeypatch.setattr(mailer.httpx, "post", MagicMock(return_value=response))

    with pytest.raises(HTTPException) as error:
        mailer.send_otp_email("user@example.test", "654321", "login")

    assert error.value.status_code == 502
    assert "email delivery failed" in error.value.detail


def test_otp_is_never_written_to_console(monkeypatch, capsys):
    monkeypatch.setattr(settings, "BREVO_API_KEY", "")
    monkeypatch.setattr(settings, "MAIL_FROM_EMAIL", "")

    with pytest.raises(HTTPException) as error:
        mailer.send_otp_email("user@example.test", "654321", "login")

    assert error.value.status_code == 503
    assert "654321" not in capsys.readouterr().out


def test_auth_rate_limit_is_database_backed_across_sessions():
    request = Request({"type": "http", "client": ("192.0.2.1", 1234)})
    email = "db-rate-limit@example.test"
    for _ in range(auth_routes._AUTH_RATE_LIMIT_IDENTIFIER_MAX):
        with TestingSessionLocal() as db:
            auth_routes.enforce_auth_rate_limit(db, request, email, "login")

    with TestingSessionLocal() as db:
        with pytest.raises(HTTPException) as error:
            auth_routes.enforce_auth_rate_limit(db, request, email, "login")

    assert error.value.status_code == 429
    with TestingSessionLocal() as db:
        assert db.query(AuthRateLimit).count() >= 2


def test_auth_ip_rate_limit_is_scoped_per_route_across_requests():
    request = Request({"type": "http", "client": ("192.0.2.44", 1234)})
    for attempt in range(auth_routes._AUTH_RATE_LIMIT_IP_MAX):
        with TestingSessionLocal() as db:
            auth_routes.enforce_auth_rate_limit(
                db,
                request,
                f"ip-limit-{attempt}@example.test",
                "multi_request_login",
            )

    with TestingSessionLocal() as db:
        with pytest.raises(HTTPException) as error:
            auth_routes.enforce_auth_rate_limit(
                db,
                request,
                "ip-limit-final@example.test",
                "multi_request_login",
            )

    assert error.value.status_code == 429


def test_otp_hash_wrong_code_expiry_and_single_use(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        otp_service,
        "send_otp_email",
        lambda email, code, purpose: captured.update(code=code) or "test",
    )
    email = "otp-lifecycle@example.test"
    with TestingSessionLocal() as db:
        otp_service.generate_and_send_otp(db, email, "login")
        record = db.query(OtpCode).filter_by(email=email, purpose="login").one()
        assert record.code_hash != captured["code"]
        assert len(record.code_hash) == 64

        with pytest.raises(HTTPException) as wrong:
            otp_service.verify_otp_code(db, email, "login", "000000" if captured["code"] != "000000" else "000001")
        assert wrong.value.status_code == 400
        assert wrong.value.detail == "Invalid or expired OTP code."
        assert record.attempts == 1

        otp_service.verify_otp_code(db, email, "login", captured["code"])
        with pytest.raises(HTTPException) as reused:
            otp_service.verify_otp_code(db, email, "login", captured["code"])
        assert reused.value.status_code == 400
        assert reused.value.detail == wrong.value.detail

        expired_email = "otp-expired@example.test"
        expired = OtpCode(
            email=expired_email,
            code_hash=otp_service._hash_otp(expired_email, "login", "123456"),
            purpose="login",
            attempts=0,
            is_used=False,
            expires_at=datetime.now(timezone.utc) - timedelta(seconds=1),
        )
        db.add(expired)
        db.commit()
        with pytest.raises(HTTPException) as expired_error:
            otp_service.verify_otp_code(db, expired_email, "login", "123456")
        assert expired_error.value.status_code == 400
        assert expired.is_used


def test_otp_attempt_exhaustion_invalidates_code(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        otp_service,
        "send_otp_email",
        lambda email, code, purpose: captured.update(code=code) or "test",
    )
    email = "otp-lockout@example.test"
    with TestingSessionLocal() as db:
        otp_service.generate_and_send_otp(db, email, "login")
        wrong_code = "000000" if captured["code"] != "000000" else "000001"

        for _ in range(otp_service.OTP_MAX_VERIFICATION_ATTEMPTS - 1):
            with pytest.raises(HTTPException) as wrong:
                otp_service.verify_otp_code(db, email, "login", wrong_code)
            assert wrong.value.status_code == 400

        with pytest.raises(HTTPException) as locked:
            otp_service.verify_otp_code(db, email, "login", wrong_code)
        assert locked.value.status_code == 400
        assert locked.value.detail == "Invalid or expired OTP code."
        record = db.query(OtpCode).filter_by(email=email, purpose="login").one()
        assert record.attempts == otp_service.OTP_MAX_VERIFICATION_ATTEMPTS
        assert record.is_used
        with pytest.raises(HTTPException) as exhausted:
            otp_service.verify_otp_code(db, email, "login", wrong_code)
        assert exhausted.value.status_code == 400
        assert exhausted.value.detail == locked.value.detail


def test_otp_resend_cooldown_is_persistent_and_expires(monkeypatch):
    sent = []
    monkeypatch.setattr(
        otp_service,
        "send_otp_email",
        lambda email, code, purpose: sent.append(code) or "test",
    )
    email = "otp-cooldown@example.test"
    with TestingSessionLocal() as db:
        otp_service.generate_and_send_otp(db, email, "login")
        with pytest.raises(HTTPException) as cooldown:
            otp_service.generate_and_send_otp(db, email, "login")
        assert cooldown.value.status_code == 429
        assert db.query(OtpCode).filter_by(email=email, purpose="login").count() == 1

        cooldown_record = db.query(OtpResendCooldown).filter(
            OtpResendCooldown.key_hash == otp_service._hash_otp(
                email, "login", "otp-resend-cooldown"
            )
        ).one()
        cooldown_record.next_allowed_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
        otp_service.generate_and_send_otp(db, email, "login")
        records = db.query(OtpCode).filter_by(email=email, purpose="login").all()
        assert len(records) == 2
        assert records[0].is_used
        assert len(sent) == 2


def test_otp_request_response_does_not_disclose_account_existence(monkeypatch):
    email = "otp-enumeration@example.com"
    _create_verified_test_user(email, "Strong@123")
    sent = []
    monkeypatch.setattr(
        otp_service,
        "send_otp_email",
        lambda to_email, code, purpose: sent.append(to_email) or "test",
    )
    unknown_response = client.post(
        "/api/v1/auth/otp/request",
        json={"email": "not-registered@example.com", "purpose": "login"},
    )
    known_response = client.post(
        "/api/v1/auth/otp/request",
        json={"email": email, "purpose": "login"},
    )

    assert unknown_response.status_code == known_response.status_code == 200
    assert unknown_response.json()["message"] == known_response.json()["message"]
    assert unknown_response.json()["delivery_mode"] == known_response.json()["delivery_mode"]
    assert sent == [email]


def test_otp_delivery_failure_does_not_disclose_account_existence(monkeypatch, caplog):
    email = "otp-delivery-enumeration@example.com"
    _create_verified_test_user(email, "Strong@123")

    def fail_delivery(*_args):
        raise HTTPException(status_code=503, detail="delivery unavailable")

    monkeypatch.setattr(otp_service, "send_otp_email", fail_delivery)
    unknown_response = client.post(
        "/api/v1/auth/otp/request",
        json={"email": "other-address@example.com", "purpose": "login"},
    )
    known_response = client.post(
        "/api/v1/auth/otp/request",
        json={"email": email, "purpose": "login"},
    )

    assert unknown_response.status_code == known_response.status_code == 200
    assert unknown_response.json()["message"] == known_response.json()["message"]
    assert unknown_response.json()["delivery_mode"] == known_response.json()["delivery_mode"]
    assert "OTP email dispatch failed with HTTP 503" in caplog.text
    assert email not in caplog.text


def test_seed_preserves_alembic_version_on_fresh_database(tmp_path):
    database_path = str(tmp_path / "seed.db").replace("\\", "/")
    database_url = f"sqlite:///{database_path}"
    environment = os.environ.copy()
    environment["DATABASE_URL"] = database_url

    subprocess.run(
        [sys.executable, "seed.py"],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        check=True,
    )

    seeded_engine = create_engine(database_url)
    try:
        table_names = set(inspect(seeded_engine).get_table_names())
        assert table_names - {"alembic_version"} == EXPECTED_TABLES
        with seeded_engine.connect() as connection:
            assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    finally:
        seeded_engine.dispose()


def test_seed_refuses_demo_and_synthetic_data_in_production(tmp_path):
    database_path = str(tmp_path / "production-seed.db").replace("\\", "/")
    database_url = f"sqlite:///{database_path}"
    environment = os.environ.copy()
    environment.update(
        DATABASE_URL=database_url,
        ENVIRONMENT="production",
        SECRET_KEY="random-production-secret-key-0123456789",
    )

    subprocess.run(
        [sys.executable, "seed.py"],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )

    with create_engine(database_url).connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM users")).scalar_one() == 0
        assert connection.execute(text("SELECT COUNT(*) FROM courses")).scalar_one() == 0
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def test_seed_adds_synthetic_data_outside_production(tmp_path):
    database_path = str(tmp_path / "development-seed.db").replace("\\", "/")
    database_url = f"sqlite:///{database_path}"
    environment = os.environ.copy()
    environment.update(DATABASE_URL=database_url, ENVIRONMENT="development")

    subprocess.run(
        [sys.executable, "seed.py"],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )

    with create_engine(database_url).connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM users")).scalar_one() == 50
        assert connection.execute(text("SELECT COUNT(*) FROM courses")).scalar_one() == 2
        assert connection.execute(text("SELECT COUNT(*) FROM users WHERE role = 'analyst_admin'")).scalar_one() == 0


def test_admin_cli_uses_hidden_runtime_input_and_is_idempotent(monkeypatch, tmp_path, capsys):
    database_url = f"sqlite:///{tmp_path / 'admin-cli.db'}"
    cli_engine = create_engine(database_url)
    Base.metadata.create_all(bind=cli_engine)
    cli_session_local = sessionmaker(autocommit=False, autoflush=False, bind=cli_engine)
    monkeypatch.setattr(create_admin, "SessionLocal", cli_session_local)
    monkeypatch.setattr(settings, "VERIFY_EMAIL_DNS", False)

    def run_cli():
        names_and_email = iter(["First Admin", "bootstrap@cognis.dev"])
        passwords = iter(["Bootstrap@123", "Bootstrap@123"])
        monkeypatch.setattr("builtins.input", lambda _prompt: next(names_and_email))
        monkeypatch.setattr(create_admin.getpass, "getpass", lambda _prompt: next(passwords))
        create_admin.main()

    try:
        run_cli()
        first_output = capsys.readouterr().out
        with cli_session_local() as db:
            original_hash = db.query(User).filter(User.email == "bootstrap@cognis.dev").one().password_hash

        run_cli()
        second_output = capsys.readouterr().out
        with cli_session_local() as db:
            admin_count = db.query(User).filter(User.role == "analyst_admin").count()
            repeated_hash = db.query(User).filter(User.email == "bootstrap@cognis.dev").one().password_hash

        assert "Administrator created." in first_output
        assert "already exists" in second_output
        assert "Bootstrap@123" not in first_output + second_output
        assert admin_count == 1
        assert repeated_hash == original_hash
    finally:
        cli_engine.dispose()


def test_backfill_course_modules_is_idempotent():
    db = TestingSessionLocal()
    course = Course(title="Applied Data Analytics & SQL Mastery", domain="Data Analytics", total_modules=6)
    db.add(course)
    db.flush()
    db.add(CourseModule(
        course_id=course.course_id,
        module_number=1,
        title="Existing title",
        content_summary="Keep this row.",
    ))
    db.commit()

    backfill_course_modules(db)
    db.commit()
    backfill_course_modules(db)
    db.commit()

    modules = db.query(CourseModule).filter(CourseModule.course_id == course.course_id).order_by(CourseModule.module_number).all()
    assert len(modules) == course.total_modules
    assert modules[0].title == "Existing title"
    db.close()


def test_backfill_quiz_questions_is_idempotent():
    db = TestingSessionLocal()
    backfill_quiz_questions(db)
    db.commit()
    initial_count = db.query(QuizQuestion).count()
    backfill_quiz_questions(db)
    db.commit()

    course = db.query(Course).filter(Course.title == "SQL & BI").one()
    questions = db.query(QuizQuestion).filter(QuizQuestion.course_id == course.course_id).all()
    assert db.query(QuizQuestion).count() == initial_count
    assert len(questions) == 3
    assert all(len(question.options_json) > 0 for question in questions)
    db.close()


def test_genuine_auth_otp_and_e2e_flow(monkeypatch):
    assert client.get("/health").status_code == 200

    captured_otps = {}

    def fake_send_otp(to_email: str, otp_code: str, purpose: str) -> str:
        captured_otps[(to_email, purpose)] = otp_code
        return "test_mock"

    monkeypatch.setattr(otp_service, "send_otp_email", fake_send_otp)

    # 1. Disposable email rejected
    bad_mail = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Fake User", "email": "spam@mailinator.com", "password": "Strong@123", "role": "student"},
    )
    assert bad_mail.status_code == 400

    # 2. Weak password rejected
    weak_pw = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Weak Pass", "email": "real.user@gmail.com", "password": "password123", "role": "student"},
    )
    assert weak_pw.status_code == 422

    # 3. Genuine registration -> requires OTP verification before password login
    s_reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Student One", "email": "s1@gmail.com", "password": "Strong@123", "role": "student"},
    )
    assert s_reg.status_code == 201
    assert captured_otps[("s1@gmail.com", "verify_email")] not in s_reg.text
    assert client.post("/api/v1/auth/login", json={"email": "s1@gmail.com", "password": "Strong@123"}).status_code == 403

    s_ver = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "s1@gmail.com", "otp_code": captured_otps[("s1@gmail.com", "verify_email")]},
    )
    assert s_ver.status_code == 200
    assert s_ver.json()["token_type"] == "cookie"
    assert "access_token" not in s_ver.json()
    assert "httponly" in s_ver.headers["set-cookie"].lower()
    assert s_ver.headers["set-cookie"].lower().find("samesite=lax") >= 0
    assert client.get("/api/v1/auth/me").status_code == 200
    client.cookies.clear()
    s_token_response = client.post(
        "/api/v1/auth/token",
        json={"email": "s1@gmail.com", "password": "Strong@123"},
    )
    assert s_token_response.status_code == 200
    assert s_token_response.json()["token_type"] == "bearer"
    s_token = s_token_response.json()["access_token"]

    # 4. Login with OTP flow
    assert client.post("/api/v1/auth/otp/request", json={"email": "s1@gmail.com", "purpose": "login"}).status_code == 200
    otp_login = client.post(
        "/api/v1/auth/login-otp",
        json={"email": "s1@gmail.com", "otp_code": captured_otps[("s1@gmail.com", "login")]},
    )
    assert otp_login.status_code == 200
    assert otp_login.json()["token_type"] == "cookie"
    assert "access_token" not in otp_login.json()
    client.cookies.clear()

    # 5. Forgot Password reset flow
    assert client.post("/api/v1/auth/otp/request", json={"email": "s1@gmail.com", "purpose": "reset_password"}).status_code == 200
    rst = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": "s1@gmail.com",
            "otp_code": captured_otps[("s1@gmail.com", "reset_password")],
            "new_password": "NewStrong@456",
        },
    )
    assert rst.status_code == 200
    assert rst.json()["token_type"] == "cookie"
    assert "access_token" not in rst.json()
    assert "httponly" in rst.headers["set-cookie"].lower()
    assert client.get("/api/v1/auth/me").status_code == 200
    assert TestClient(app).get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {s_token}"},
    ).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "s1@gmail.com", "password": "NewStrong@456"}).status_code == 200
    client.cookies.clear()

    # 6. Public admin registration is rejected; an existing admin provisions verified admins.
    public_admin_reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Admin One", "email": "a1@gmail.com", "password": "Strong@123", "role": "analyst_admin"},
    )
    assert public_admin_reg.status_code == 422

    db = TestingSessionLocal()
    db.add(
        User(
            full_name="Bootstrap Admin",
            email="bootstrap.admin@gmail.com",
            password_hash=hash_password("Strong@123"),
            role="analyst_admin",
            is_verified=True,
        )
    )
    db.commit()
    db.close()
    bootstrap_login = client.post(
        "/api/v1/auth/token",
        json={"email": "bootstrap.admin@gmail.com", "password": "Strong@123"},
    )
    bootstrap_token = bootstrap_login.json()["access_token"]

    student_provision = client.post(
        "/api/v1/auth/admin/provision",
        json={"full_name": "Admin One", "email": "a1@gmail.com", "password": "Strong@123"},
        headers={"Authorization": f"Bearer {s_token}"},
    )
    assert student_provision.status_code == 401
    s_token = client.post(
        "/api/v1/auth/token",
        json={"email": "s1@gmail.com", "password": "NewStrong@456"},
    ).json()["access_token"]
    a_provision = client.post(
        "/api/v1/auth/admin/provision",
        json={"full_name": "Admin One", "email": "a1@gmail.com", "password": "Strong@123"},
        headers={"Authorization": f"Bearer {bootstrap_token}"},
    )
    assert a_provision.status_code == 201
    assert a_provision.json()["role"] == "analyst_admin"
    assert a_provision.json()["is_verified"] is True
    a_token = client.post(
        "/api/v1/auth/token",
        json={"email": "a1@gmail.com", "password": "Strong@123"},
    ).json()["access_token"]

    assert client.get("/api/v1/analytics/summary", headers={"Authorization": f"Bearer {s_token}"}).status_code == 403
    courses = client.get("/api/v1/lms/my-courses", headers={"Authorization": f"Bearer {s_token}"}).json()
    cid, enr_id = courses[0]["course_id"], courses[0]["enrollment_id"]
    assert [module["module_number"] for module in courses[0]["modules"]] == list(range(1, 6))
    module_headers = {"Authorization": f"Bearer {s_token}"}
    complete_url = "/api/v1/lms/complete-module"
    assert client.post(complete_url, json={"course_id": cid, "module_number": 4}, headers=module_headers).status_code == 400
    first_completion = client.post(complete_url, json={"course_id": cid, "module_number": 1}, headers=module_headers)
    duplicate_completion = client.post(complete_url, json={"course_id": cid, "module_number": 1}, headers=module_headers)
    assert first_completion.status_code == duplicate_completion.status_code == 200
    assert duplicate_completion.json()["modules_completed"] == 1
    db = TestingSessionLocal()
    student_id = db.query(User).filter(User.email == "s1@gmail.com").one().user_id
    assert db.query(TelemetryEvent).filter(
        TelemetryEvent.user_id == student_id,
        TelemetryEvent.course_id == cid,
        TelemetryEvent.event_type == "module_complete",
        TelemetryEvent.metric_value == 1.0,
    ).count() == 1
    db.close()
    for module_number in range(2, 5):
        assert client.post(
            complete_url,
            json={"course_id": cid, "module_number": module_number},
            headers=module_headers,
        ).status_code == 200
    quiz_headers = {"Authorization": f"Bearer {s_token}"}
    quiz_response = client.get(f"/api/v1/lms/courses/{cid}/quiz", headers=quiz_headers)
    assert quiz_response.status_code == 200
    quiz = quiz_response.json()
    assert len(quiz) == 3
    assert all("correct_index" not in question for question in quiz)

    db = TestingSessionLocal()
    questions = (
        db.query(QuizQuestion)
        .filter(QuizQuestion.course_id == cid)
        .order_by(QuizQuestion.question_id)
        .all()
    )
    all_correct = {question.question_id: question.correct_index for question in questions}
    all_wrong = {
        question.question_id: (question.correct_index + 1) % len(quiz_item["options"])
        for question, quiz_item in zip(questions, quiz)
    }
    db.close()
    perfect = client.post(
        "/api/v1/lms/submit-quiz",
        json={"course_id": cid, "answers": all_correct},
        headers=quiz_headers,
    )
    assert perfect.status_code == 200
    assert perfect.json()["avg_quiz_score"] == 100.0
    assert perfect.json()["crm_stage"] == "Interview_Ready"
    wrong = client.post(
        "/api/v1/lms/submit-quiz",
        json={"course_id": cid, "answers": all_wrong},
        headers=quiz_headers,
    )
    assert wrong.status_code == 200
    assert wrong.json()["avg_quiz_score"] < perfect.json()["avg_quiz_score"]
    invalid = client.post(
        "/api/v1/lms/submit-quiz",
        json={"course_id": cid, "answers": {**all_correct, 999999: 0}},
        headers=quiz_headers,
    )
    assert invalid.status_code == 400
    missing = client.post(
        "/api/v1/lms/submit-quiz",
        json={"course_id": cid, "answers": {question_id: index for question_id, index in list(all_correct.items())[:-1]}},
        headers=quiz_headers,
    )
    assert missing.status_code == 400
    out_of_range = client.post(
        "/api/v1/lms/submit-quiz",
        json={"course_id": cid, "answers": {**all_correct, next(iter(all_correct)): 99}},
        headers=quiz_headers,
    )
    assert out_of_range.status_code == 400
    db = TestingSessionLocal()
    scores = [
        event.metric_value
        for event in db.query(TelemetryEvent)
        .filter(TelemetryEvent.user_id == student_id, TelemetryEvent.event_type == "quiz_submit")
        .order_by(TelemetryEvent.event_id)
        .all()
    ]
    assert scores == [100.0, 0.0]
    db.close()
    assert client.patch(f"/api/v1/crm/candidates/{enr_id}/stage", json={"new_stage": "Placed"}, headers={"Authorization": f"Bearer {a_token}"}).status_code == 200
    assert client.get("/api/v1/analytics/summary", headers={"Authorization": f"Bearer {a_token}"}).json()["placed_count"] == 1


def test_cookie_auth_logout_revokes_token():
    email = "session-invalidation-test@cognis.dev"
    password = "Strong@123"
    _create_verified_test_user(email, password, role="analyst_admin")
    cookie_client = TestClient(app)
    bearer_client = TestClient(app)
    login_response = cookie_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_response.status_code == 200
    assert login_response.json()["token_type"] == "cookie"
    assert "access_token" not in login_response.json()
    assert "httponly" in login_response.headers["set-cookie"].lower()
    assert "samesite=lax" in login_response.headers["set-cookie"].lower()
    assert cookie_client.get("/api/v1/auth/me").status_code == 200

    bearer_token = bearer_client.post(
        "/api/v1/auth/token",
        json={"email": email, "password": password},
    ).json()["access_token"]
    assert bearer_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {bearer_token}"},
    ).status_code == 200

    logout_response = cookie_client.post("/api/v1/auth/logout")
    assert logout_response.status_code == 200
    assert "max-age=0" in logout_response.headers["set-cookie"].lower()
    assert cookie_client.get("/api/v1/auth/me").status_code == 401
    assert bearer_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {bearer_token}"},
    ).status_code == 401

    token = cookie_client.post(
        "/api/v1/auth/token",
        json={"email": email, "password": password},
    ).json()["access_token"]
    bearer_client = TestClient(app)
    assert bearer_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    ).status_code == 200
    assert bearer_client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    ).status_code == 200
    assert bearer_client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    ).status_code == 200
    assert bearer_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    ).status_code == 401
    assert bearer_client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": "Bearer malformed"},
    ).status_code == 200

    db = TestingSessionLocal()
    db.add(RevokedToken(
        jti="expired-token",
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
    ))
    db.commit()
    db.close()
    assert bearer_client.post("/api/v1/auth/logout").status_code == 200
    db = TestingSessionLocal()
    assert db.query(RevokedToken).filter(RevokedToken.jti == "expired-token").count() == 0
    db.query(User).filter(User.email == email).delete()
    db.commit()
    db.close()


def test_auth_rejects_missing_or_mismatched_token_version():
    user_id = _create_verified_test_user("token-version-test@example.test", "Strong@123", role="analyst_admin")
    db = TestingSessionLocal()
    user = db.query(User).filter(User.user_id == user_id).one()
    current_version = user.token_version
    db.close()
    claims = {
        "sub": str(user_id),
        "role": "analyst_admin",
        "jti": "missing-version-token",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    missing_version_token = jwt.encode(claims, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    mismatched_token = create_access_token(
        str(user_id),
        "analyst_admin",
        current_version + 1,
    )
    bearer_client = TestClient(app)

    assert bearer_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {missing_version_token}"},
    ).status_code == 401
    assert bearer_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {mismatched_token}"},
    ).status_code == 401
    db = TestingSessionLocal()
    db.query(User).filter(User.user_id == user_id).delete()
    db.commit()
    db.close()
