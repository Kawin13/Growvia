# Growvia

**Connect. Learn. Evolve.**

Growvia is an India-wide, multi-college student peer skill-sharing and growth platform built with FastAPI, React + TypeScript, PostgreSQL (Supabase), and Redis.

---

## Implemented Platform Capabilities (Phases 0–10)

| Domain | Highlights |
|---|---|
| **Authentication & Profiles** | Supabase Auth (Email/Password + Google OAuth 2.0 PKCE), HS256 JWT + JWKS verification, rotating refresh cookies, Argon2id hashing, role-based access control (`student`, `campus_ambassador`, `moderator`, `admin`), privacy visibility (`public`, `campus_only`, `private`). |
| **Colleges & Onboarding** | Centralized Indian college directory (`colleges` + manual `college_requests`), city/state/verification filtering, skills offered/wanted (`Beginner`/`Intermediate`/`Advanced`), availability & learning format configuration. |
| **Skill Discovery & Matching** | Admin-managed skill categories & catalogue, paginated PostgreSQL discovery, explainable rule-based peer matching (`mode=matches`), bidirectional user blocks, suspension exclusion, strict contact privacy. |
| **Quick Help & Learning Requests** | Expirable Quick Help posts with peer interest & acceptance, structured `PENDING -> ACCEPTED -> SCHEDULED -> COMPLETED` learning request workflow, duplicate/self-accept guards, immutable `request_audit_logs`. |
| **Sessions & Real-Time Messaging** | Timezone-aware UTC storage & local-time rendering, overlap prevention, double completion confirmation, FastAPI WebSocket real-time chat + REST fallback, validated attachments (5 MB cap, MIME whitelist), read receipts, rate limiting. |
| **Credit Wallet & Ledger Engine** | Non-monetary internal points economy, double-entry ledger with `SELECT ... FOR UPDATE` row locks, hold/release/settle/freeze lifecycle, idempotency keys, configurable policy, dispute handling. |
| **Reputation & Student Portfolio** | Multi-dimensional reviews (`rating`, `teaching_quality`, `communication`, `reliability`), anti-farming quality-weighted reputation score, condition-gated badges (`First Contributor`, `Helpful Peer`, `Consistent Learner`, `Project Collaborator`, `Knowledge Sharer`), privacy-safe `/portfolio/:username`, Markdown & JSON exports. |
| **Administration & Moderation** | DB-derived metrics dashboard, student search/inspect/suspend/restore, content/user/message reports queue, immutable moderation history, unusual-activity ledger filter, college verification & duplicate merge. |
| **Daily Engagement & Challenges** | Admin-managed challenges across 7 domains (`programming`, `sql`, `aptitude`, `communication`, `ui_ux`, `ai_data_science`, `problem_solving`), objective auto-grading & subjective reviewer grading, ledger rewards, DB-derived `/dashboard/daily`, in-app Notification Centre with SMTP-gated email preferences. |

---

## Repository Layout

```text
Growvia/
├── .env.example                 # Local development environment template
├── .env.production.example      # Production environment template (no secrets)
├── docker-compose.prod.yml      # Production container orchestration (backend, frontend, redis)
├── backend/
│   ├── Dockerfile               # Non-root Python 3.11 FastAPI runtime image
│   ├── alembic/versions/        # Linear migrations 0001 -> 0010
│   ├── app/
│   │   ├── api/v1/endpoints/    # Modular FastAPI routers
│   │   ├── core/                # Config, database, Redis, security, logging, rate limiting
│   │   ├── middleware/          # Security headers & request ID logging
│   │   ├── models/              # SQLAlchemy 2 ORM models
│   │   ├── repositories/        # Data access queries
│   │   ├── schemas/             # Pydantic v2 contracts
│   │   ├── services/            # Transactional business logic
│   │   └── tests/               # Pytest automated test suite
│   └── pyproject.toml
├── frontend/
│   ├── Dockerfile               # Multi-stage Node 22 build + Nginx static + WS proxy
│   ├── nginx.conf               # SPA routing, security headers, /api + WebSocket proxy
│   ├── src/
│   │   ├── app/                 # Router & PublicLayout
│   │   ├── components/          # UI primitives
│   │   ├── features/            # Auth context & protected routes
│   │   ├── lib/                 # Axios API client & Supabase client
│   │   ├── pages/               # Student & Admin pages
│   │   └── test/                # Vitest + Testing Library suite
│   └── package.json
└── docs/
    ├── API_SPECIFICATION.md
    ├── DATABASE_DESIGN.md
    ├── DEPLOYMENT_GUIDE.md
    ├── KNOWN_ISSUES.md
    ├── PRODUCT_REQUIREMENTS.md
    ├── SECURITY.md
    ├── SECURITY_CHECKLIST.md
    ├── SYSTEM_ARCHITECTURE.md
    └── TEST_REPORT.md
```

---

## Local Quickstart

1. **Configure Environment:** Copy `.env.example` to `.env` (root) and populate Supabase / Postgres / Redis credentials. Never commit `.env`.
2. **Backend:**
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m alembic upgrade head
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
3. **Frontend:**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
4. **Live API Documentation:** Open `http://127.0.0.1:8000/api/v1/docs` (Swagger UI), `http://127.0.0.1:8000/api/v1/redoc`, or `/api/v1/openapi.json`.

---

## Documentation Index

- [Deployment Guide](docs/DEPLOYMENT_GUIDE.md)
- [Security Checklist](docs/SECURITY_CHECKLIST.md)
- [Test Report](docs/TEST_REPORT.md)
- [Known Issues & Manual Steps](docs/KNOWN_ISSUES.md)
- [API Specification](docs/API_SPECIFICATION.md)
- [Database Design](docs/DATABASE_DESIGN.md)
- [System Architecture](docs/SYSTEM_ARCHITECTURE.md)
