# Growvia Known Issues & Manual Production Setup

This document records genuine remaining gaps, advisories, and manual configuration steps discovered during Phase 11 verification.

---

## Known Issues & Dependency Advisories

1. **Frontend `zod` Advisory (`GHSA-mrhx-c7xc-m3w5`, High Severity):**
   - `npm audit --omit=dev` flagged `zod <4.6.6` (`^3.24.2` is currently pinned because `@hookform/resolvers` v3 targets Zod v3, and `npm audit fix --force` jumps to Zod v4 breaking changes).
   - **Impact:** Client-side form schemas only (backend re-validates every payload with Pydantic v2).
   - **Remediation:** Plan a dedicated upgrade to `zod >= 4.6.6` alongside `@hookform/resolvers >= 5.x` in a follow-up maintenance PR.

2. **Frontend Bundle Chunk Size Warning (> 500 kB minified):**
   - `vite build` builds cleanly (`1,068.21 kB` single main JS chunk / `300.50 kB` gzip) and warns about manual code-splitting.
   - **Remediation:** Optional future optimization using `React.lazy()` per route in `frontend/src/app/router.tsx`.

3. **SQLAlchemy Tear-Down Warning in SQLite Tests (`SAWarning`):**
   - Pytest prints an `SAWarning` during in-memory SQLite `Base.metadata.drop_all` due to the bidirectional FK cycle between `learning_requests` and `skill_sessions`.
   - **Impact:** Test teardown only; live PostgreSQL Alembic migrations and runtime queries are unaffected.

4. **Test Suite Scope Notes:**
   - Backend automated tests run against isolated in-memory SQLite via `aiosqlite` fixtures (`app/tests/conftest.py`), while live Supabase PostgreSQL was verified directly via DDL migrations, badge seeding, and live HTTP requests against `http://127.0.0.1:8000/api/v1/health/ready`.
   - Frontend Vitest tests mock API responses and Supabase session hooks for fast deterministic runs.

---

## Incomplete / External Steps Requiring Manual Configuration

1. **Public Cloud Hosting, Custom Domain & TLS Termination:**
   - Growvia is verified running locally (`127.0.0.1:8000` backend, `localhost:5173` Vite frontend, Redis `6379`) connected to managed Supabase Postgres (`gcccwesojsqxwtpateig`), **not** deployed to a public cloud domain yet.
   - You must provision your cloud host/containers (`docker-compose.prod.yml`), point your custom domain DNS, and terminate HTTPS/WSS (`443`) at your reverse proxy or load balancer.

2. **Transactional SMTP Email Provider (`SMTP_*`):**
   - `SMTP_HOST` is currently unset in local development, so auth verification links rely on Supabase Auth / server logs and student email notifications are intentionally disabled (`400 BadRequest` guard prevents fake opt-in).
   - Provide production SMTP credentials (e.g., Resend, Postmark, Amazon SES) in `.env` before enabling email digests.

3. **Supabase Leaked Password Protection:**
   - Supabase Security Advisor flagged `auth_leaked_password_protection` (HaveIBeenPwned check) as disabled on project `gcccwesojsqxwtpateig`. Enable it in **Supabase Dashboard -> Authentication -> Providers / Password Security**.

4. **External Error Monitoring & Off-Cluster Backups:**
   - Structured JSON logging (`X-Request-ID`) is active, but no external APM/error tracker (e.g., Sentry DSN) is wired yet. Connect container logs and configure Supabase automated backups/PITR before onboarding real students.
