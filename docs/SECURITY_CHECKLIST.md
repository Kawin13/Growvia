# Growvia Phase 11 Security Audit Checklist

Audit completed on **2026-11-30** against the Growvia codebase, Supabase project `gcccwesojsqxwtpateig`, and dependency manifests.

| Area | Control Implemented & Verified | Status |
|---|---|---|
| **Authentication** | Dual-validated Supabase JWKS + HS256 JWT tokens, Argon2id (`time=3, mem=64MB`) password hashes, rotating HTTP-only refresh tokens, no public admin registration endpoint (`/auth/register` hardcodes `student`). | Verified |
| **Authorization (RBAC)** | `require_roles` enforces `admin` / `moderator` on `/admin/*`; strict `ADMIN`-only guard on `/admin/users/{id}/suspend`, `/restore`, `/wallet/adjust`, `/policy`, `/colleges/merge`; participants-only checks on sessions, messages, attachments, and reviews. | Verified |
| **Database Access & RLS** | Supabase `public.*` tables have Row-Level Security (RLS) enabled with explicit `growvia_backend` policies and scoped `anon`/`authenticated` read policies. Supabase Security Advisor reported **0 table/RLS errors** (only 1 dashboard auth setting warning — see Known Issues). | Verified |
| **SQL Injection** | 100% SQLAlchemy 2 parameterized queries / ORM expressions; zero raw string-interpolated SQL in application endpoints or services. | Verified |
| **XSS & Security Headers** | React JSX escaping everywhere (`dangerouslySetInnerHTML` unused). `SecurityHeadersMiddleware` injects `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `X-Permitted-Cross-Domain-Policies: none`, and `Strict-Transport-Security` when `APP_ENV=production`. | Verified |
| **CSRF & Refresh Cookies** | Stateful refresh endpoint uses `HttpOnly` + `SameSite=lax` cookies, `REFRESH_COOKIE_SECURE=true` enforced in production (`config.py` startup validator), and strict origin CORS list (`allow_methods`/`allow_headers` explicit). | Verified |
| **File Upload Validation** | Chat attachments enforce 5 MB size cap and strict MIME allowlist (`image/png`, `image/jpeg`, `image/webp`, `application/pdf`, `text/plain`) with `X-Content-Type-Options: nosniff` on download and participant-only access checks. | Verified |
| **Rate Limiting** | Redis-backed sliding-window rate limiter on login/auth-sensitive endpoints and real-time message flood protection. | Verified |
| **Secrets Hygiene** | `.gitignore` excludes `.env`, `.env.*`, and `dump.rdb` while allowing `.env.example` and `.env.production.example`. Production `Settings` fails fast if `APP_DEBUG=true` or dev JWT secret is left unchanged. | Verified |
| **Dependency Audit** | `pip check`: `No broken requirements found.` Frontend `npm audit --omit=dev`: **1 high advisory** in `zod <4.6.6` (`GHSA-mrhx-c7xc-m3w5`); `0` critical advisories. Tracked in `KNOWN_ISSUES.md`. | Action Tracked |
| **Wallet & Reputation Integrity** | Server-enforced credit amounts, `SELECT ... FOR UPDATE` row locking + idempotency keys, self-reported portfolio items forced to `verification_status="self_reported"`, zero fabricated ratings/metrics. | Verified |
