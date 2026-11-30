# Growvia — Development Roadmap

Each phase ends with concrete verification criteria (migrations, automated tests, and build checks) before advancing.

---

## Phase 0 — Discovery & Architecture Planning (Current)
- [x] Inspect workspace, installed runtimes, PostgreSQL 16, Redis 8, ports, and environment configuration.
- [x] Author PRD, System Architecture, Database Design, API Specification, Security Architecture, Roadmap, `README.md`, and `.env.example`.
- [ ] **Exit Gate:** Founder/Lead review and sign-off on Phase 0 documentation & prerequisites.

---

## Phase 1 — Foundation, Database & Authentication
**Goal:** Bootable modular monolith + React/Vite/shadcn shell, Postgres/Redis connectivity, migrations, and production-grade auth.
- **Backend:**
  - Initialize `backend/` with isolated `.venv`, `pyproject.toml`, Pydantic settings, structured JSON logging, global error handlers, `/health/live` & `/health/ready`.
  - Configure SQLAlchemy 2 async engine + Alembic migrations.
  - Seed initial Indian colleges & canonical skills via idempotent CLI seed script.
  - Implement `auth` module: Argon2id registration/login, JWT access tokens + rotating HttpOnly refresh tokens (reuse detection), Redis token revocation, Google OAuth 2.0 (PKCE + `state`), and WebSocket ticket endpoint.
- **Frontend:**
  - Scaffold React + TypeScript + Vite + Tailwind CSS + `shadcn/ui`.
  - Build `api-client` (automatic 401 refresh lock/retry), `AuthProvider`, Login/Register/Google OAuth callback pages, and protected `AppShell`.
- **Verification:** Pytest integration tests for register, login, refresh rotation, reuse revocation, logout, and RBAC guards; frontend TypeScript + Vite build clean.

---

## Phase 2 — Multi-College Identity, Profiles & Skill Graph
**Goal:** Students onboard with college affiliation, verify institutional emails, and publish offered/wanted skills & listings.
- **Backend:**
  - `colleges` module: searchable college directory (`pg_trgm`) + OTP domain verification flow.
  - `users` module: profile editing, offered/wanted skills, user blocking.
  - `skills` module: canonical skill catalog, skill listings CRUD, multi-facet filtering (`campus_scope`, `college_id`, `mode`, `skill`).
- **Frontend:**
  - Onboarding wizard, College selector, College verification modal, Public/Editable Student Profile, Skill Marketplace browse & create listing flows.
- **Verification:** Integration tests for college verification OTP, block enforcement, and filtered listing search.

---

## Phase 3 — Peer Sessions, Reviews & Endorsements
**Goal:** End-to-end skill-sharing booking workflow with verified reputation.
- **Backend:**
  - `sessions` module: transactional booking, strict state machine transitions (`requested -> accepted -> completed | cancelled | declined | no_show`), participant authorization.
  - `session_reviews`: 1–5 rating + skill endorsement strictly gated on `completed` sessions; atomic update of endorsement counters.
- **Frontend:**
  - Booking drawer, Mentor/Learner session management tabs, review & endorsement modal.
- **Verification:** Tests covering invalid state transitions, self-booking prevention, and duplicate/unverified review rejection.

---

## Phase 4 — Cross-College Project Squads & Career Roadmaps
**Goal:** Multi-college team formation and structured career progression.
- **Backend:**
  - `projects` module: project squad CRUD, role applications, acceptance workflow that automatically adds accepted members to the project's squad `conversation_id`.
  - `careers` module: roadmaps, milestones, user progress tracking.
- **Frontend:**
  - Project Squads board, role application modal, squad management view, Career Roadmaps tracker.
- **Verification:** Integration tests for application lifecycle and automatic squad chat membership.

---

## Phase 5 — Real-Time Messaging, Notifications & Computed Analytics
**Goal:** Live WebSocket communication and zero-mock real analytics dashboards.
- **Backend:**
  - `messaging` & `notifications` modules: PostgreSQL persistence + Redis Pub/Sub fan-out + FastAPI WebSocket manager (ticket auth, heartbeat, reconnect resilience).
  - `analytics` module: SQL-computed personal & campus dashboards with short-TTL Redis caching and event-driven invalidation.
- **Frontend:**
  - Real-time Chat workspace, live Notification bell + popover, Student Dashboard & Campus Insights powered 100% by `/analytics/*` endpoints.
- **Verification:** WebSocket integration tests, Redis Pub/Sub fan-out tests, and SQL analytics accuracy tests against seeded fixtures.

---

## Phase 6 — Moderation, Hardening & Production Readiness
**Goal:** Safety controls, performance tuning, security audit, and deployment packaging.
- **Backend & Frontend:**
  - `moderation` module: reporting UI, moderator queue, action resolution + immutable `audit_logs`.
  - Security audit: rate-limit verification, CORS/CSP headers, SQL query `EXPLAIN ANALYZE` on hot endpoints, full E2E smoke suite.
- **Verification:** Full Pytest + Vitest + production build passing with zero warnings/critical findings.
