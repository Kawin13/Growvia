# Growvia — Security Architecture

Growvia handles student identities, institutional affiliations, private direct messages, and career records. Security controls are built into the core layer rather than bolted on later.

---

## 1. Authentication & Credential Security

### 1.1 Password Hashing
- **Algorithm:** **Argon2id** (via `pwdlib[argon2]` / `argon2-cffi`).
- **Baseline Parameters:** `time_cost = 3`, `memory_cost = 65536` (64 MiB), `parallelism = 2`.
- **Policy:** Minimum 10 characters; enforce breach/common-password checks where applicable; never log or serialize `password_hash`.

### 1.2 JWT Access Tokens & Rotating Refresh Tokens
- **Access Token:** Short-lived JWT (`15 minutes`), signed with `JWT_SECRET_KEY` (minimum 256-bit entropy in production), containing `sub` (user UUID), `role`, `jti`, `iat`, `exp`, `type="access"`. Stored in memory on the frontend (never `localStorage`) to eliminate persistent XSS token theft.
- **Refresh Token:** Long-lived (`14 days`) high-entropy token delivered exclusively via **`HttpOnly`, `SameSite=Lax` (or `Strict`), `Secure` (prod) cookie** scoped to `/api/v1/auth`.
- **Token Rotation & Reuse Detection:**
  - Only the **SHA-256 hash** of each refresh token is stored in `refresh_tokens`.
  - Every `/auth/refresh` call invalidates the presented token and issues a new token in the same `token_family_id`.
  - If an already-used/revoked refresh token is presented (indicating theft/replay), the backend **immediately revokes the entire `token_family_id`** and forces re-authentication.
- **Logout Revocation:** Access token `jti` is added to a Redis denylist (`revoked_jti:{jti}`) with TTL equal to remaining token lifetime.

### 1.3 Google OAuth 2.0
- Uses **Authorization Code Flow with PKCE (`S256`)** and cryptographic `state` stored in Redis (`TTL: 5m`, single-use) to prevent CSRF and authorization code interception.
- Account linking only happens automatically when Google confirms `email_verified == true`; otherwise explicit authentication is required to prevent account takeover.

### 1.4 WebSocket Authentication
- Raw JWTs are **never** passed in query strings.
- Client calls `POST /api/v1/auth/ws-ticket` (authenticated via Bearer JWT), receives a single-use random ticket stored in Redis (`TTL: 30s`), and connects to `/api/v1/ws?ticket=...`. The server atomically consumes (`GETDEL`) the ticket on handshake.

---

## 2. Authorization & Multi-College Trust Boundaries

- **RBAC:** `student`, `campus_ambassador`, `moderator`, `admin`. Enforced via FastAPI dependencies (`require_roles(...)`).
- **Object-Level Ownership (BOLA/IDOR Prevention):** Every mutation or private read (`sessions`, `applications`, `conversations`, `notifications`) verifies participant/owner membership in the service/repository layer against `current_user.id`.
- **Blocking Enforcement:** `user_blocks` checked bidirectionally before creating conversations, sending messages, or requesting skill sessions.
- **College Verification Integrity:** College domain verification OTPs are generated with `secrets`, stored hashed (SHA-256) with `10m` TTL and max 5 verification attempts.

---

## 3. Input Validation, Transport & Abuse Prevention

- **Strict Schema Validation:** Pydantic v2 models reject malformed types, enforce string length limits, and sanitize URLs (`http://` / `https://` allowlist only, blocking `javascript:` URIs).
- **SQL Injection Defense:** 100% parameterized SQLAlchemy 2 queries; zero string-interpolated SQL.
- **XSS Defense:** React automatic escaping, strict URL scheme validation, and security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, production `Content-Security-Policy` & `Strict-Transport-Security`).
- **CORS:** Explicit origin allowlist from `CORS_ORIGINS` (never `*` with `allow_credentials=True`).
- **Rate Limiting:** Redis sliding-window limiter:
  - `/auth/login`, `/auth/register`, `/colleges/verify/*`: strict per-IP and per-account limits (`10/min`).
  - General authenticated API: `120/min` per user/IP.
  - WebSocket message flood guard per connection.

---

## 4. Secrets Management & Auditability

- `.env` is gitignored; only `.env.example` with safe placeholders is committed.
- Startup validation fails fast if `APP_ENV=production` and `JWT_SECRET_KEY` is weak/default or `APP_DEBUG=true`.
- Sensitive actions (login failures, role changes, college verification overrides, moderation actions, account deletions) write immutable records to `audit_logs` and structured JSON logs with PII/secret redaction.
