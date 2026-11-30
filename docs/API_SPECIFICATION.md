# Growvia — API Specification (v1)

**Base URL:** `/api/v1`  
**Content-Type:** `application/json`  
**Authentication:** `Authorization: Bearer <access_token>` (JWT) + `HttpOnly` refresh cookie (`growvia_refresh_token`).

---

## 1. Standard Conventions

### 1.1 Pagination Envelope
```json
{
  "items": [],
  "total": 142,
  "page": 1,
  "page_size": 20,
  "total_pages": 8
}
```

### 1.2 Standard Error Envelope
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid session transition from 'completed' to 'accepted'.",
    "details": {},
    "request_id": "req_9f2a1d8b"
  }
}
```

---

## 2. Endpoint Groups

### 2.1 System & Health
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health/live` | Public | Process liveness probe |
| `GET` | `/health/ready` | Public | Verifies PostgreSQL (`SELECT 1`) & Redis (`PING`) |

### 2.2 Authentication (`/auth`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/auth/register` | Public | Register with email, password (Argon2id), full name |
| `POST` | `/auth/login` | Public | Authenticate with email/password; sets refresh cookie + returns access JWT |
| `POST` | `/auth/refresh` | Refresh Cookie | Rotates refresh token; detects reuse and revokes token family |
| `POST` | `/auth/logout` | Bearer | Revokes current access JTI (in Redis) & refresh token family |
| `GET` | `/auth/google/login` | Public | Generates OAuth `state` + PKCE challenge in Redis, redirects to Google |
| `GET` | `/auth/google/callback` | Public | Validates `state` + PKCE, exchanges code, creates/links account, sets session |
| `GET` | `/auth/me` | Bearer | Returns authenticated user profile, verification status, and roles |
| `POST` | `/auth/ws-ticket` | Bearer | Issues short-lived (30s) single-use WebSocket auth ticket in Redis |

### 2.3 Colleges & Verification (`/colleges`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/colleges` | Public | Search/list Indian colleges (`q`, `state`, `city`, `institution_type`) |
| `POST` | `/colleges/verify/request` | Bearer | Initiate college email domain OTP verification |
| `POST` | `/colleges/verify/confirm` | Bearer | Submit OTP code to mark `college_verified = true` |
| `POST` | `/colleges` | Admin | Add a new verified institution & allowed domains |

### 2.4 Profiles & User Skills (`/users`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/users/{username}` | Optional Bearer | Public student profile with verified skills, endorsements, stats |
| `PATCH` | `/users/me` | Bearer | Update bio, college, degree, branch, graduation year, portfolio URLs |
| `PUT` | `/users/me/skills` | Bearer | Add/update offered or wanted skills |
| `DELETE` | `/users/me/skills/{user_skill_id}` | Bearer | Remove a user skill |
| `POST` | `/users/{user_id}/block` | Bearer | Block a user |
| `DELETE` | `/users/{user_id}/block` | Bearer | Unblock a user |

### 2.5 Skills & Peer Listings (`/skills`, `/listings`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/skills` | Public | Search canonical skill taxonomy (`q`, `category`) |
| `GET` | `/listings` | Optional Bearer | Discover peer skill listings (`skill`, `college_id`, `campus_scope`, `mode`, `q`) |
| `POST` | `/listings` | Bearer | Publish a skill-sharing listing |
| `GET` | `/listings/{listing_id}` | Optional Bearer | Listing detail + mentor summary & verified rating |
| `PATCH` | `/listings/{listing_id}` | Bearer (Owner) | Update listing |
| `DELETE` | `/listings/{listing_id}` | Bearer (Owner/Mod) | Soft-delete listing |

### 2.6 Skill Sessions & Reviews (`/sessions`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/sessions` | Bearer | Request a session from a listing |
| `GET` | `/sessions` | Bearer | List my sessions (`role=mentor|learner`, `status`) |
| `POST` | `/sessions/{session_id}/accept` | Bearer (Mentor) | Accept session & set `scheduled_start`/`meeting_link` |
| `POST` | `/sessions/{session_id}/decline` | Bearer (Mentor) | Decline requested session |
| `POST` | `/sessions/{session_id}/cancel` | Bearer (Participant) | Cancel requested/accepted session |
| `POST` | `/sessions/{session_id}/complete` | Bearer (Mentor/Learner) | Mark session completed |
| `POST` | `/sessions/{session_id}/reviews` | Bearer (Participant) | Submit 1–5 rating & optional skill endorsement (only after `completed`) |

### 2.7 Projects & Hackathon Squads (`/projects`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/projects` | Optional Bearer | Browse recruiting projects (`category`, `skill`, `campus_scope`, `college_id`) |
| `POST` | `/projects` | Bearer | Create project squad post + auto-initialize squad conversation |
| `GET` | `/projects/{project_id}` | Optional Bearer | Project details & required skills |
| `POST` | `/projects/{project_id}/apply` | Bearer | Apply for an open role |
| `GET` | `/projects/{project_id}/applications` | Bearer (Owner) | View applicants |
| `PATCH` | `/projects/{project_id}/applications/{app_id}` | Bearer (Owner) | Shortlist/accept/reject applicant (accept adds user to squad chat) |

### 2.8 Career Roadmaps & Analytics (`/careers`, `/analytics`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/careers/roadmaps` | Public | List career tracks |
| `GET` | `/careers/roadmaps/{slug}` | Optional Bearer | Roadmap milestones (+ current user's progress if signed in) |
| `PUT` | `/careers/milestones/{milestone_id}/progress` | Bearer | Update milestone status |
| `GET` | `/analytics/me` | Bearer | Real SQL-computed personal dashboard stats (sessions, hours, endorsements, squads) |
| `GET` | `/analytics/campus/{college_id}` | Optional Bearer | Real SQL-computed campus activity stats (active mentors, top skills, completed sessions) |

### 2.9 Messaging, Notifications & Moderation
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/conversations` | Bearer | List user's conversations with unread count & last message |
| `POST` | `/conversations/direct` | Bearer | Get or create 1:1 conversation (enforces block checks) |
| `GET` | `/conversations/{id}/messages` | Bearer (Member) | Cursor/paginated message history |
| `POST` | `/conversations/{id}/messages` | Bearer (Member) | Send message (persisted to PG + broadcast via Redis Pub/Sub) |
| `WS` | `/ws?ticket=<one_time_ticket>` | Ticket | Bidirectional real-time messaging, typing indicators, & live notifications |
| `GET` | `/notifications` | Bearer | Paginated notifications + `unread_count` |
| `POST` | `/notifications/{id}/read` | Bearer | Mark notification read |
| `POST` | `/notifications/read-all` | Bearer | Mark all notifications read |
| `POST` | `/reports` | Bearer | Submit abuse/spam report |
| `GET` | `/moderation/reports` | Moderator/Admin | Review open reports |
| `POST` | `/moderation/reports/{id}/resolve` | Moderator/Admin | Resolve/dismiss report + write `audit_logs` |
