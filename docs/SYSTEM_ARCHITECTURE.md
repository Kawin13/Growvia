# Growvia — System Architecture

## 1. Architectural Style

Growvia uses a **Modular Monolith** backend paired with a **Single-Page Application (SPA)** frontend.

Why a Modular Monolith over Microservices:
- Single deployable backend avoids distributed-transaction complexity, network serialization overhead, and premature DevOps sprawl.
- Clear bounded domain modules inside `backend/app/modules/` enforce separation of concerns (Router -> Service -> Repository -> ORM Model) while preserving transactional ACID guarantees in PostgreSQL.
- Modules communicate via explicit service interfaces or in-process domain events, keeping future extraction feasible if scale ever demands it.

---

## 2. High-Level Component Diagram

```mermaid
flowchart LR
    Browser["React + TypeScript + Vite SPA<br/>(Tailwind CSS + shadcn/ui)"]
    API["FastAPI Modular Monolith<br/>(REST + WebSockets)"]
    PG["PostgreSQL 16<br/>(Primary Relational Store)"]
    Redis["Redis<br/>(Cache, Rate Limit, Token Store, Pub/Sub)"]
    Google["Google OAuth 2.0<br/>(Identity Provider)"]
    SMTP["SMTP / Email Provider<br/>(College Email OTP)"]

    Browser -->|HTTPS REST /api/v1| API
    Browser -->|WSS /api/v1/ws| API
    API -->|SQLAlchemy 2 Async / asyncpg| PG
    API -->|redis-py Async| Redis
    API -->|OAuth Code + PKCE| Google
    API -->|Async Verification Mail| SMTP
```

---

## 3. Proposed Workspace & Folder Structure

```text
Growvia/
├── .env.example
├── .gitignore
├── README.md
├── docs/
│   ├── PRODUCT_REQUIREMENTS.md
│   ├── SYSTEM_ARCHITECTURE.md
│   ├── DATABASE_DESIGN.md
│   ├── API_SPECIFICATION.md
│   ├── DEVELOPMENT_ROADMAP.md
│   └── SECURITY.md
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   ├── env.py
│   │   └── script.py.mako
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                      # App factory, middleware, lifespan, router mount
│   │   ├── core/
│   │   │   ├── config.py                # Pydantic BaseSettings from environment
│   │   │   ├── database.py              # AsyncEngine, async_sessionmaker, Base
│   │   │   ├── redis.py                 # Redis pool lifecycle & helpers
│   │   │   ├── security.py              # Argon2id, JWT encode/decode, OAuth state/PKCE
│   │   │   ├── logging.py               # Structured JSON logger + request ID context
│   │   │   ├── exceptions.py            # Domain exceptions & RFC-7807/uniform error handlers
│   │   │   ├── rate_limit.py            # Redis sliding-window rate limiter dependency
│   │   │   └── dependencies.py          # Auth current_user, RBAC role guards, DB/Redis DI
│   │   ├── shared/
│   │   │   ├── pagination.py            # PaginatedRequest / PaginatedResponse
│   │   │   ├── timestamps.py            # CreatedAt / UpdatedAt SQLAlchemy mixins
│   │   │   └── schemas.py               # Standard API envelope / health schemas
│   │   └── modules/
│   │       ├── auth/                    # router, service, repository, schemas, models (refresh_tokens, oauth_accounts)
│   │       ├── users/                   # profiles, user_skills, blocks, privacy
│   │       ├── colleges/                # college directory, domain verification requests
│   │       ├── skills/                  # canonical taxonomy, skill listings, search
│   │       ├── sessions/                # booking workflow, state machine, reviews/endorsements
│   │       ├── projects/                # hackathon/project squads, applications
│   │       ├── careers/                 # roadmaps, milestones, user progress, resources
│   │       ├── messaging/               # conversations, messages, WS manager + Redis Pub/Sub
│   │       ├── notifications/           # notification records, WS dispatch, read state
│   │       ├── moderation/              # reports, moderation actions, audit logs
│   │       └── analytics/               # real SQL-computed user & campus stats
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── unit/
│   │   └── integration/
│   ├── alembic.ini
│   └── pyproject.toml
└── frontend/
    ├── index.html
    ├── package.json
    ├── tsconfig.json
    ├── tsconfig.app.json
    ├── vite.config.ts
    ├── components.json                  # shadcn/ui configuration
    └── src/
        ├── main.tsx
        ├── App.tsx
        ├── app/
        │   ├── router.tsx
        │   ├── providers.tsx            # QueryClient, AuthProvider, WebSocketProvider, Theme
        │   └── layouts/                 # AppShell, AuthLayout, AdminLayout
        ├── components/
        │   ├── ui/                      # shadcn/ui generated primitives
        │   └── common/                  # Navbar, EmptyState, ErrorBoundary, DataTable
        ├── features/
        │   ├── auth/
        │   ├── onboarding/
        │   ├── dashboard/
        │   ├── colleges/
        │   ├── skills/
        │   ├── sessions/
        │   ├── projects/
        │   ├── careers/
        │   ├── messaging/
        │   ├── notifications/
        │   └── moderation/
        ├── hooks/
        ├── lib/
        │   ├── api-client.ts            # Fetch/Axios wrapper with silent refresh retry
        │   ├── ws-client.ts             # Reconnecting WebSocket client
        │   └── utils.ts
        └── types/
```

---

## 4. Clean Architecture Layers (Backend Module Pattern)

Every module inside `backend/app/modules/<domain>/` follows strict layering:

1. **`router.py` (Transport Layer):** HTTP/WebSocket route definitions, Pydantic request/response validation, RBAC dependency injection. Contains zero SQL or business rules.
2. **`schemas.py` (Contract Layer):** Pydantic v2 input/output DTOs (`ConfigDict(from_attributes=True)`). Never exposes ORM models directly.
3. **`service.py` (Domain/Business Layer):** Enforces invariants, state machines, authorization ownership checks, Redis caching/invalidation, and triggers notifications/audit logs.
4. **`repository.py` (Persistence Layer):** Encapsulates SQLAlchemy 2 `select()`/`insert()`/`update()` queries against `AsyncSession`.
5. **`models.py` (Data Model Layer):** SQLAlchemy 2 declarative models mapped to PostgreSQL tables, constraints, and indexes.

---

## 5. Runtime Flows

### 5.1 Real-Time WebSocket Architecture (Multi-Worker Safe)
- Client connects to `ws://host/api/v1/ws` after obtaining a short-lived one-time WebSocket ticket (or authenticated handshake) via REST so raw JWTs are never placed in server access logs/URLs.
- Each FastAPI worker maintains an in-memory connection registry (`user_id -> set[WebSocket]`).
- When a message or notification is persisted in PostgreSQL, the service publishes an event payload to Redis Pub/Sub (`channel: user:{recipient_id}` or `channel: conv:{conversation_id}`).
- Every FastAPI worker subscribes to Redis Pub/Sub and delivers events to connected local sockets.

### 5.2 Caching & Consistency Strategy (Redis)
- **College Directory & Skill Taxonomy:** Read-heavy, low-churn data cached in Redis (`TTL: 15m`), explicitly invalidated on admin mutations.
- **Dashboard Metrics:** Computed via optimized PostgreSQL aggregate queries, optionally cached per user (`TTL: 60s`) and invalidated on session completion, endorsement, or squad acceptance.
- **Rate Limiting & Token Revocation:** Authoritative sliding-window counters and revoked JTI / refresh-family flags stored in Redis with TTL matching token expiry.

---

## 6. Dependency List

### 6.1 Backend Dependencies (`backend/pyproject.toml`)
| Package | Purpose |
|---|---|
| `fastapi` | Async REST & WebSocket API framework |
| `uvicorn[standard]` | ASGI server with `uvloop`/watchfiles/websockets |
| `sqlalchemy[asyncio]` (`>=2.0`) | Async ORM & SQL core |
| `asyncpg` | High-performance async PostgreSQL driver |
| `psycopg2-binary` | Sync PostgreSQL driver for Alembic migrations |
| `alembic` | Schema migration management |
| `pydantic` (`>=2.7`) & `pydantic-settings` | Validation and typed env config |
| `email-validator` | Strict email validation for Pydantic `EmailStr` |
| `pwdlib[argon2]` (or `argon2-cffi`) | Argon2id password hashing |
| `PyJWT[crypto]` | JWT signing and verification |
| `httpx` | Async HTTP client (Google OAuth 2.0 token/userinfo exchange & tests) |
| `redis` (`>=5.0`, `redis.asyncio`) | Async Redis client for cache, rate limits, Pub/Sub |
| `python-multipart` | Form/file upload parsing |
| `structlog` (or stdlib JSON formatter) | Structured JSON logging |
| **Dev/Test:** `pytest`, `pytest-asyncio`, `ruff`, `mypy`, `fakeredis` (optional unit only; integration tests use real PG/Redis) | Testing, linting, type checking |

### 6.2 Frontend Dependencies (`frontend/package.json`)
| Package | Purpose |
|---|---|
| `react`, `react-dom` | UI runtime |
| `typescript` | Static type safety |
| `vite` | Fast dev server & production bundler |
| `tailwindcss`, `@tailwindcss/vite` (or postcss) | Utility-first styling |
| `class-variance-authority`, `clsx`, `tailwind-merge`, `lucide-react` | `shadcn/ui` styling & icon foundation |
| `@radix-ui/*` (via `shadcn/ui`) | Accessible headless UI primitives |
| `react-router-dom` | Client-side routing & protected route guards |
| `@tanstack/react-query` | Server-state caching, mutations, invalidation |
| `react-hook-form`, `@hookform/resolvers`, `zod` | Type-safe forms & client validation |
| **Dev/Test:** `eslint`, `prettier`, `vitest`, `@testing-library/react` | Linting and frontend tests |
