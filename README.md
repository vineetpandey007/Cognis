# Cognis — LMS, Placement CRM & Data Analytics Suite

**Cognis** is a full-stack, analytics-first Learning Management System (LMS), Placement Readiness CRM, and Business Intelligence (BI) Telemetry Dashboard built entirely with permissive open-source technologies (**FastAPI, SQLAlchemy, Pandas, React, Vite, Tailwind CSS, and Recharts**).

Instead of treating course delivery and career analytics as disconnected silos, Cognis writes every learner action to a normalized telemetry stream that powers live cohort health KPIs, automated placement-stage promotions, at-risk learner alerts, and one-click CSV data exports.

---

## Key Capabilities (Modules 0–7)

- **Role-Based Access Control (RBAC):** Isolated `student` and `analyst_admin` portals protected by salted `PBKDF2-SHA256` password hashing and `HS256` JWT Bearer authentication.
- **Learner Portal (`/learn`):** Interactive course progress tracking, module completion controls, assessment quiz submission, and automatic CRM stage promotion (`Enrolled` -> `Screening` at `>=40%` completion; `Interview_Ready` at `>=80%` completion and `>=75%` quiz average).
- **BI Command Center (`/analytics`):** Pandas-powered executive dashboard displaying total learners, average completion rate, average quiz score, placement pipeline funnel chart, cohort completion vs. quiz score comparison chart, at-risk learner alerts (`>5 days` inactive or `<60%` quiz average), and one-click enrollment snapshot CSV export (`cognis_enrollment_snapshot.csv`).
- **Placement CRM Pipeline (`/crm`):** Stage-filterable candidate management (`Enrolled` -> `Screening` -> `Interview_Ready` -> `Placed`) where every manual stage override is recorded in an immutable `audit_logs` table.
- **Non-production Synthetic Cohort Seeder:** Idempotent Python seeder (`seed.py`) pre-populating 50 realistic learners across 3 cohorts, 2 tracks, and historical telemetry events. It refuses to create demo or synthetic data when `ENVIRONMENT=production`.

---

## Tech Stack (100% Open Source)

| Layer | Technologies |
| :--- | :--- |
| **Backend API** | Python 3, FastAPI, Uvicorn, Pydantic v2, pydantic-settings |
| **Database & ORM** | SQLAlchemy 2.0, SQLite (local) / PostgreSQL-compatible |
| **Analytics & Auth** | Pandas, PyJWT (`HS256`), Python `hashlib` (`PBKDF2-SHA256`) |
| **Frontend UI** | React 18, Vite 5, React Router v6, Axios, Tailwind CSS v3, Recharts |
| **Testing** | Pytest, Starlette/HTTPX `TestClient` |

---

## Project Structure

```text
lms-analytics-portal/
├── backend/
│   ├── requirements.txt
│   ├── .env.example
│   ├── seed.py
│   ├── app/
│   │   ├── main.py
│   │   ├── core/          # Config, SQLAlchemy engine, PBKDF2/JWT security
│   │   ├── models/        # Normalized 5-table ORM schema
│   │   ├── schemas/       # Pydantic v2 request/response contracts
│   │   ├── services/      # LMS auto-promotion, CRM audit log, Pandas BI
│   │   └── api/           # RBAC dependencies & /api/v1 routers
│   └── tests/             # End-to-end Pytest suite
├── frontend/
│   ├── package.json
│   ├── vercel.json        # SPA routing rewrites
│   └── src/
│       ├── api/           # Axios JWT interceptor
│       ├── context/       # AuthContext session provider
│       ├── components/    # Navbar & KPI cards
│       └── pages/         # Login, Learner Portal, BI Dashboard, CRM Pipeline
├── docs/
│   └── ARCHITECTURE.md    # Schema, API reference & deployment guide
├── LICENSE
└── README.md
```

---

## Local Quick Start (Windows Command Prompt)

### 1. Backend API
```cmd
cd backend
python -m venv venv
venv\Scripts\activate.bat
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
python seed.py
python create_admin.py
pytest -v
uvicorn app.main:app --reload --port 8000
```
The seeder is for local development only. It creates demo learner accounts with unshared, random passwords and does not create an administrator. The interactive admin command prompts for the initial administrator's name, email, and password.
- Health Check: `http://localhost:8000/health`
- Interactive Swagger Docs: `http://localhost:8000/docs`

### Production Behind a Reverse Proxy
Set `FORWARDED_ALLOW_IPS` to your provider's trusted proxy IPs/CIDRs, then start Uvicorn with:
```sh
uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --proxy-headers --forwarded-allow-ips "$FORWARDED_ALLOW_IPS"
```
Do not use `*` unless every request is guaranteed to come through a trusted proxy.

### 2. Frontend UI (Open a second Command Prompt)
```cmd
cd frontend
npm install
copy .env.example .env
npm run dev
```
- Web Portal: `http://localhost:5173`

---

## Existing Demo Accounts

Older versions of the seeder used public, hardcoded demo passwords. Those credentials have been removed; accounts created by the current local seeder receive random passwords that are never displayed. To inspect legacy demo accounts in an existing database, run this query first:

```sql
SELECT user_id, full_name, email, role, is_verified
FROM users
WHERE email IN ('admin@cognis.dev', 'student@cognis.dev')
   OR email LIKE '%@learner.cognis.dev';
```

After reviewing the results, disable matching demo accounts without deleting their data:

```sql
UPDATE users
SET is_verified = FALSE
WHERE email IN ('admin@cognis.dev', 'student@cognis.dev')
   OR email LIKE '%@learner.cognis.dev';
```

The application rejects disabled accounts at login and on authenticated requests. To create the first administrator, use `python create_admin.py` from `backend/` after applying migrations; it prompts interactively and makes no changes if that administrator already exists.

---

## Documentation & License

- Detailed relational schema, REST API reference, and Render/Vercel deployment instructions are available in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
- Released under the [MIT License](LICENSE).
