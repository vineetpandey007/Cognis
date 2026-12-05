from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.main import app
from app.core.config import settings
from app.core.database import Base, get_db
from app.models.entities import Course, CourseModule, TelemetryEvent, User
from app.services import otp_service
from app.services.course_module_service import backfill_course_modules
from app.core.security import hash_password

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
    db.commit()
    db.close()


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
    assert client.post("/api/v1/auth/login", json={"email": "s1@gmail.com", "password": "Strong@123"}).status_code == 403

    s_ver = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "s1@gmail.com", "otp_code": captured_otps[("s1@gmail.com", "verify_email")]},
    )
    assert s_ver.status_code == 200
    s_token = s_ver.json()["access_token"]

    # 4. Login with OTP flow
    assert client.post("/api/v1/auth/otp/request", json={"email": "s1@gmail.com", "purpose": "login"}).status_code == 200
    otp_login = client.post(
        "/api/v1/auth/login-otp",
        json={"email": "s1@gmail.com", "otp_code": captured_otps[("s1@gmail.com", "login")]},
    )
    assert otp_login.status_code == 200 and "access_token" in otp_login.json()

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
    assert client.post("/api/v1/auth/login", json={"email": "s1@gmail.com", "password": "NewStrong@456"}).status_code == 200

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
        "/api/v1/auth/login",
        json={"email": "bootstrap.admin@gmail.com", "password": "Strong@123"},
    )
    bootstrap_token = bootstrap_login.json()["access_token"]

    student_provision = client.post(
        "/api/v1/auth/admin/provision",
        json={"full_name": "Admin One", "email": "a1@gmail.com", "password": "Strong@123"},
        headers={"Authorization": f"Bearer {s_token}"},
    )
    assert student_provision.status_code == 403
    a_provision = client.post(
        "/api/v1/auth/admin/provision",
        json={"full_name": "Admin One", "email": "a1@gmail.com", "password": "Strong@123"},
        headers={"Authorization": f"Bearer {bootstrap_token}"},
    )
    assert a_provision.status_code == 201
    assert a_provision.json()["role"] == "analyst_admin"
    assert a_provision.json()["is_verified"] is True
    a_token = client.post(
        "/api/v1/auth/login",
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
    q_res = client.post("/api/v1/lms/submit-quiz", json={"course_id": cid, "score": 88.0}, headers={"Authorization": f"Bearer {s_token}"})
    assert q_res.json()["crm_stage"] == "Interview_Ready"
    assert client.patch(f"/api/v1/crm/candidates/{enr_id}/stage", json={"new_stage": "Placed"}, headers={"Authorization": f"Bearer {a_token}"}).status_code == 200
    assert client.get("/api/v1/analytics/summary", headers={"Authorization": f"Bearer {a_token}"}).json()["placed_count"] == 1
