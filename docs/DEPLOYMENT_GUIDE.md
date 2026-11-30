# Growvia Production Deployment Guide

This guide covers deploying Growvia to production using managed PostgreSQL (Supabase), Redis, the containerized FastAPI backend, and the Nginx-served React frontend.

> **Important:** Growvia rejects startup if `APP_ENV=production` is paired with `APP_DEBUG=true`, default/weak `JWT_SECRET_KEY` (`< 32` chars or containing `dev-only-insecure`/`CHANGE_ME`), or `REFRESH_COOKIE_SECURE=false`.

---

## 1. Prerequisites & Secrets Preparation

1. Copy [`.env.production.example`](../.env.production.example) to your server secrets store / `.env` (never commit `.env` to Git).
2. Generate a strong `JWT_SECRET_KEY`:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
3. Configure **Managed PostgreSQL (Supabase)**:
   - Use the **Session / Transaction Pooler** connection string (`postgresql+asyncpg://...`) with TLS enabled (`?ssl=require`) when deploying from IPv4 hosts.
   - Keep database access restricted to backend service credentials and private/pooler endpoints; ensure RLS policies remain enabled on all `public.*` tables.
4. Configure **HTTPS Origins & Cookies**:
   - `FRONTEND_URL=https://your-domain.com`
   - `BACKEND_URL=https://api.your-domain.com`
   - `CORS_ORIGINS=["https://your-domain.com"]`
   - `REFRESH_COOKIE_SECURE=true`
5. Configure **Supabase Auth URLs**:
   - Add `https://your-domain.com/auth/google/callback`, `/verify-email`, and `/reset-password` to Supabase **Redirect URLs**.
   - Enable **Leaked Password Protection** in Supabase Auth settings (flagged by Supabase Security Advisor).
6. Optional **SMTP Email Delivery**:
   - Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL` before allowing students to opt into email notifications.

---

## 2. Database Migrations & Seed Check

Run Alembic migrations against the production database from a trusted deploy runner before rolling backend containers:

```bash
cd backend
alembic upgrade head
```

Verify current linear head (`20261130_0010`):

```bash
alembic current
```

Supabase Postgres (`gcccwesojsqxwtpateig`) already has migrations `0001` through `0010` applied and the 5 canonical reputation badges seeded in `public.badge_definitions`.

---

## 3. Container Build & Launch

Deploy using [`docker-compose.prod.yml`](../docker-compose.prod.yml) behind a TLS-terminating reverse proxy (Cloudflare, Caddy, AWS ALB, or Nginx with Let's Encrypt):

```bash
docker compose -f docker-compose.prod.yml --env-file .env build
docker compose -f docker-compose.prod.yml --env-file .env up -d
```

- **Backend:** [`backend/Dockerfile`](../backend/Dockerfile) runs `uvicorn app.main:app` as non-root user `growvia` on port `8000` with built-in `/api/v1/health/live` healthcheck.
- **Frontend:** [`frontend/Dockerfile`](../frontend/Dockerfile) builds `dist/` with Vite and serves static assets via Nginx ([`frontend/nginx.conf`](../frontend/nginx.conf)) with SPA fallback and `/api/` + `/api/v1/messages/ws/` WebSocket proxy headers.
- **Redis:** Used for auth rate limiting, token revocation, and WebSocket messaging support (`appendonly yes`).

---

## 4. Verification After Cloud Rollout

After pointing DNS + TLS to your production host, verify:

1. `GET https://api.your-domain.com/api/v1/health/ready` returns `200` with `database: ok`, `redis: ok`, and `supabase_auth: ok`.
2. `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy` are returned on responses.
3. WebSocket upgrade works at `wss://your-domain.com/api/v1/messages/ws/<conversation_id>?token=<jwt>`.
4. Verify `GET /api/v1/admin/overview` returns `401` unauthenticated and `403` for a standard student.

---

## 5. Logging, Monitoring & Backups

- **Structured JSON Logs:** Backend emits JSON logs (`LOG_FORMAT=json`) with unique `X-Request-ID` correlation per HTTP request (`RequestContextMiddleware`). Ship container stdout to Datadog, CloudWatch, Grafana Loki, or Better Stack.
- **Database Backups & Recovery:** Enable automated daily snapshots + Point-in-Time Recovery (PITR) on Supabase / managed PostgreSQL. Test restore drills into a staging project using `pg_restore` and verify `credit_wallets` / `credit_ledger_transactions` balance invariants before promoting.
- **Redis Persistence:** AOF persistence (`--appendonly yes`) is enabled in `docker-compose.prod.yml`; rate-limit counters recover automatically if Redis restarts.
