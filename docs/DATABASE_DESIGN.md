# Growvia — Database Design (PostgreSQL 16)

## 1. Design Principles

- **Primary Keys:** UUIDs (`uuid` column type, generated application-side via `uuid4` or PostgreSQL `gen_random_uuid()`).
- **Timestamps:** All mutable tables include `created_at` and `updated_at` (`TIMESTAMPTZ`, UTC). Soft deletion (`deleted_at TIMESTAMPTZ NULL`) is used where audit history must be preserved (`users`, `skill_listings`, `projects`, `messages`).
- **Referential Integrity:** Explicit foreign keys (`ON DELETE RESTRICT` or `CASCADE` where appropriate), `CHECK` constraints for enums/ratings/positive durations, and unique partial indexes (`WHERE deleted_at IS NULL`).
- **Search & Performance:** PostgreSQL `pg_trgm` GIN indexes for fast fuzzy search across colleges, skills, listings, and projects.
- **Migrations:** Managed strictly via **Alembic** (`alembic/versions/`). Direct `create_all()` is prohibited outside ephemeral test fixtures.

---

## 2. Entity-Relationship Overview

```mermaid
erDiagram
    COLLEGES ||--o{ USERS : "hosts"
    USERS ||--o{ OAUTH_ACCOUNTS : "links"
    USERS ||--o{ REFRESH_TOKENS : "holds"
    USERS ||--o{ USER_SKILLS : "declares"
    SKILLS ||--o{ USER_SKILLS : "referenced_by"
    USERS ||--o{ SKILL_LISTINGS : "publishes"
    SKILLS ||--o{ SKILL_LISTINGS : "categorizes"
    SKILL_LISTINGS ||--o{ SKILL_SESSIONS : "booked_as"
    USERS ||--o{ SKILL_SESSIONS : "teaches_or_learns"
    SKILL_SESSIONS ||--o{ SESSION_REVIEWS : "receives"
    USERS ||--o{ PROJECTS : "owns"
    PROJECTS ||--o{ PROJECT_APPLICATIONS : "receives"
    USERS ||--o{ PROJECT_APPLICATIONS : "submits"
    CONVERSATIONS ||--o{ CONVERSATION_MEMBERS : "has"
    CONVERSATIONS ||--o{ MESSAGES : "contains"
    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ REPORTS : "files"
    USERS ||--o{ AUDIT_LOGS : "triggers"
```

---

## 3. Core Tables & Columns

### 3.1 Identity, Colleges & Auth
1. **`colleges`**
   - `id` (UUID PK), `name` (VARCHAR 255, indexed), `short_name` (VARCHAR 64), `aishe_code` (VARCHAR 32, UNIQUE NULL), `city` (VARCHAR 100), `state` (VARCHAR 100), `institution_type` (ENUM: `engineering | university | management | design | arts_science | medical | other`), `verified_domains` (TEXT[] e.g. `['iitm.ac.in', 'smail.iitm.ac.in']`), `is_verified` (BOOLEAN default true), `created_at`, `updated_at`.
2. **`users`**
   - `id` (UUID PK), `email` (CITEXT/VARCHAR 255, UNIQUE), `password_hash` (TEXT NULL — nullable for OAuth-only users), `full_name` (VARCHAR 120), `username` (VARCHAR 40, UNIQUE), `avatar_url` (TEXT NULL), `role` (ENUM: `student | campus_ambassador | moderator | admin`), `college_id` (UUID FK -> `colleges.id` NULL), `college_email` (VARCHAR 255 NULL), `college_verified` (BOOLEAN default false), `college_verified_at` (TIMESTAMPTZ NULL), `degree` (VARCHAR 80 NULL), `branch` (VARCHAR 100 NULL), `graduation_year` (SMALLINT NULL), `bio` (TEXT NULL), `github_url` (TEXT NULL), `linkedin_url` (TEXT NULL), `portfolio_url` (TEXT NULL), `is_active` (BOOLEAN default true), `email_verified` (BOOLEAN default false), `created_at`, `updated_at`, `deleted_at`.
3. **`oauth_accounts`**
   - `id` (UUID PK), `user_id` (UUID FK -> `users.id` ON DELETE CASCADE), `provider` (VARCHAR 32 e.g. `'google'`), `provider_user_id` (VARCHAR 255), `provider_email` (VARCHAR 255), `created_at`.
   - `UNIQUE (provider, provider_user_id)`.
4. **`refresh_tokens`**
   - `id` (UUID PK), `user_id` (UUID FK -> `users.id` ON DELETE CASCADE), `token_family_id` (UUID NOT NULL), `token_hash` (CHAR 64 UNIQUE — SHA-256 of opaque/JWT refresh token), `expires_at` (TIMESTAMPTZ NOT NULL), `revoked_at` (TIMESTAMPTZ NULL), `replaced_by_id` (UUID FK -> `refresh_tokens.id` NULL), `user_agent` (VARCHAR 255 NULL), `ip_address` (INET NULL), `created_at`.
5. **`college_verification_requests`**
   - `id` (UUID PK), `user_id` (UUID FK -> `users.id`), `college_id` (UUID FK -> `colleges.id`), `method` (ENUM: `domain_otp | manual_review`), `college_email` (VARCHAR 255 NULL), `otp_hash` (CHAR 64 NULL), `expires_at` (TIMESTAMPTZ NULL), `status` (ENUM: `pending | approved | rejected | expired`), `reviewed_by` (UUID FK -> `users.id` NULL), `created_at`, `updated_at`.

### 3.2 Skills, Listings & Peer Sessions
6. **`skills`**
   - `id` (UUID PK), `slug` (VARCHAR 80 UNIQUE), `name` (VARCHAR 100 UNIQUE), `category` (VARCHAR 64 — e.g., `software_engineering`, `data_ai`, `design_ux`, `product_business`, `core_engineering`), `is_active` (BOOLEAN default true), `created_at`.
7. **`user_skills`**
   - `id` (UUID PK), `user_id` (UUID FK -> `users.id` ON DELETE CASCADE), `skill_id` (UUID FK -> `skills.id`), `direction` (ENUM: `offered | wanted`), `proficiency` (ENUM: `beginner | intermediate | advanced | expert`), `proof_url` (TEXT NULL), `endorsement_count` (INT default 0), `created_at`, `updated_at`.
   - `UNIQUE (user_id, skill_id, direction)`.
8. **`skill_listings`**
   - `id` (UUID PK), `mentor_id` (UUID FK -> `users.id`), `skill_id` (UUID FK -> `skills.id`), `title` (VARCHAR 160), `description` (TEXT), `session_type` (ENUM: `one_on_one | group_workshop | code_review | mock_interview`), `delivery_mode` (ENUM: `online | on_campus | hybrid`), `duration_minutes` (SMALLINT CHECK `15 <= duration_minutes <= 180`), `max_participants` (SMALLINT default 1 CHECK `max_participants >= 1`), `campus_scope` (ENUM: `all_india | same_college`), `is_active` (BOOLEAN default true), `created_at`, `updated_at`, `deleted_at`.
9. **`skill_sessions`**
   - `id` (UUID PK), `listing_id` (UUID FK -> `skill_listings.id`), `mentor_id` (UUID FK -> `users.id`), `learner_id` (UUID FK -> `users.id`), `status` (ENUM: `requested | accepted | declined | cancelled | completed | no_show`), `scheduled_start` (TIMESTAMPTZ NULL), `scheduled_end` (TIMESTAMPTZ NULL), `learner_note` (TEXT NULL), `meeting_link` (TEXT NULL), `cancellation_reason` (TEXT NULL), `completed_at` (TIMESTAMPTZ NULL), `created_at`, `updated_at`.
   - `CHECK (mentor_id <> learner_id)`.
10. **`session_reviews`**
    - `id` (UUID PK), `session_id` (UUID FK -> `skill_sessions.id`), `reviewer_id` (UUID FK -> `users.id`), `reviewee_id` (UUID FK -> `users.id`), `rating` (SMALLINT CHECK `1 <= rating <= 5`), `comment` (TEXT NULL), `endorsed_skill_id` (UUID FK -> `skills.id` NULL), `created_at`.
    - `UNIQUE (session_id, reviewer_id)`.

### 3.3 Projects, Squads & Career Roadmaps
11. **`projects`**
    - `id` (UUID PK), `owner_id` (UUID FK -> `users.id`), `college_id` (UUID FK -> `colleges.id` NULL), `title` (VARCHAR 160), `summary` (TEXT), `category` (ENUM: `hackathon | open_source | capstone | startup | research`), `campus_scope` (ENUM: `all_india | same_college`), `max_team_size` (SMALLINT CHECK `2 <= max_team_size <= 20`), `status` (ENUM: `recruiting | in_progress | completed | archived`), `conversation_id` (UUID FK -> `conversations.id` NULL), `deadline_at` (TIMESTAMPTZ NULL), `created_at`, `updated_at`, `deleted_at`.
12. **`project_required_skills`**
    - `project_id` (UUID FK -> `projects.id` ON DELETE CASCADE), `skill_id` (UUID FK -> `skills.id`), `role_label` (VARCHAR 80), PRIMARY KEY (`project_id`, `skill_id`, `role_label`).
13. **`project_applications`**
    - `id` (UUID PK), `project_id` (UUID FK -> `projects.id` ON DELETE CASCADE), `applicant_id` (UUID FK -> `users.id`), `role_applied` (VARCHAR 80), `pitch` (TEXT), `portfolio_link` (TEXT NULL), `status` (ENUM: `applied | shortlisted | accepted | rejected | withdrawn`), `created_at`, `updated_at`.
    - `UNIQUE (project_id, applicant_id)`.
14. **`career_roadmaps`** & **`roadmap_milestones`** & **`user_milestone_progress`**
    - `career_roadmaps`: `id`, `slug` (UNIQUE), `title`, `description`, `target_role`, `is_published`, `created_at`, `updated_at`.
    - `roadmap_milestones`: `id`, `roadmap_id` (FK), `skill_id` (FK NULL), `title`, `description`, `order_index` (INT), `resource_url` (TEXT NULL).
    - `user_milestone_progress`: `user_id` (FK), `milestone_id` (FK), `status` (ENUM: `not_started | in_progress | completed`), `updated_at`, PRIMARY KEY (`user_id`, `milestone_id`).

### 3.4 Messaging, Notifications & Trust/Moderation
15. **`conversations`**, **`conversation_members`**, **`messages`**
    - `conversations`: `id`, `type` (`direct | project_squad | session`), `title` (VARCHAR 120 NULL), `created_at`, `updated_at`.
    - `conversation_members`: `conversation_id` (FK), `user_id` (FK), `role` (`owner | member`), `last_read_at` (TIMESTAMPTZ NULL), `joined_at`, PRIMARY KEY (`conversation_id`, `user_id`).
    - `messages`: `id`, `conversation_id` (FK), `sender_id` (FK), `body` (TEXT), `message_type` (`text | system`), `created_at`, `edited_at`, `deleted_at`.
    - Index: `(conversation_id, created_at DESC)`.
16. **`notifications`**
    - `id` (UUID PK), `user_id` (UUID FK -> `users.id` ON DELETE CASCADE), `event_type` (VARCHAR 64), `title` (VARCHAR 160), `body` (TEXT), `reference_type` (VARCHAR 40 NULL), `reference_id` (UUID NULL), `is_read` (BOOLEAN default false), `read_at` (TIMESTAMPTZ NULL), `created_at`.
    - Partial Index: `(user_id, created_at DESC) WHERE is_read = false`.
17. **`user_blocks`**, **`reports`**, **`audit_logs`**
    - `user_blocks`: `blocker_id` (FK), `blocked_id` (FK), `created_at`, PK (`blocker_id`, `blocked_id`), `CHECK (blocker_id <> blocked_id)`.
    - `reports`: `id`, `reporter_id` (FK), `target_type` (`user | listing | project | message`), `target_id` (UUID), `reason` (VARCHAR 64), `details` (TEXT), `status` (`open | investigating | resolved | dismissed`), `resolved_by` (FK NULL), `resolution_note` (TEXT NULL), `created_at`, `updated_at`.
    - `audit_logs`: `id`, `actor_id` (UUID NULL), `action` (VARCHAR 100), `entity_type` (VARCHAR 50), `entity_id` (UUID NULL), `metadata` (JSONB), `ip_address` (INET NULL), `created_at`.

---

## 4. Indexing Strategy Summary

- **B-Tree Indexes:** Foreign keys (`user_id`, `college_id`, `skill_id`, `mentor_id`, `learner_id`, `conversation_id`), status columns combined with timestamps (`(status, created_at DESC)`).
- **Trigram Indexes (`pg_trgm`):** `colleges.name`, `skills.name`, `skill_listings.title`, `projects.title` for responsive cross-campus search.
- **Partial Indexes:** Active users/listings (`WHERE deleted_at IS NULL`), unread notifications (`WHERE is_read = false`).
