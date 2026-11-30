# Growvia — Product Requirements Document (PRD)

**Product:** Growvia  
**Tagline:** Connect. Learn. Evolve.  
**Scope:** India-wide, multi-college student skill-sharing and career growth platform.

---

## 1. Vision & Problem Statement

Across thousands of Indian colleges (engineering, design, commerce, sciences, and liberal arts), students face two persistent gaps:
1. **Siloed Peer Learning:** High-intent learners struggle to find trustworthy peers—inside their own campus or across campuses—for practical, hands-on skill exchange (e.g., React, DSA, UI/UX, ML, Finance modeling, CAD).
2. **Fragmented Career Proof:** College resumes rarely capture real peer-taught workshops, hackathon squad builds, or verified skill collaborations across institutions.

**Growvia** solves this by creating a college-verified peer skill marketplace, cross-campus project collaboration hub, and career progression platform where every metric is backed by real activity.

---

## 2. Target Users & Personas

| Persona | Description | Primary Needs |
|---|---|---|
| **Learner (Student)** | Undergraduate/postgraduate student seeking practical guidance or peers | Discover verified mentors/peers, book 1:1 or small-group skill sessions, join hackathon/project squads |
| **Peer Mentor / Sharer (Student)** | Student proficient in specific tools/domains wanting to teach & build credibility | Publish skill offers, manage session requests/schedules, earn verified endorsements and mentoring hours |
| **Project Builder / Team Lead** | Student forming teams for SIH, college hackathons, open-source, or startups | Post open project roles filtered by skills & availability, review applicants, chat in real time |
| **College Ambassador / Moderator** | Designated campus lead or platform moderator | Verify college email domains/student status, resolve abuse reports, curate campus communities |
| **Platform Admin** | Growvia operations/engineering team | Manage college registry, taxonomy, moderation escalations, and system health |

---

## 3. Core Functional Modules

### 3.1 Identity, Onboarding & Multi-College Verification
- Email/password registration (Argon2id hashed) and **Google OAuth 2.0** sign-in/linking.
- Multi-college directory supporting Indian institutions (AISHE code, college name, city, state, official domain patterns like `.ac.in` / `.edu.in`).
- Dual verification tiers:
  - `basic`: Authenticated account with self-declared college.
  - `college_verified`: Verified via OTP/magic link sent to an official college domain email (or moderator approval for colleges without student `.edu.in` emails).
- Student profile: bio, degree, branch, graduation year, current semester, career target roles, portfolio links (GitHub, LinkedIn, personal site).

### 3.2 Skill Graph & Peer Skill Listings
- Curated canonical skill taxonomy (`skills` table with categories like Engineering, Design, Data/AI, Product, Business) + controlled user-submitted aliases.
- Users declare:
  - **Skills Offered** (with proficiency `beginner | intermediate | advanced | expert` and proof links).
  - **Skills Wanted** (learning goals driving personalized discovery).
- **Skill Listings:** Structured offerings for 1:1 mentorship, code/portfolio reviews, mock interviews, or small-group study sessions (title, description, duration, mode: `online | in_person`, max participants, tags).

### 3.3 Session Booking & Mutual Feedback Loop
- State machine for skill-sharing sessions:
  - `requested` -> `accepted` | `declined` | `cancelled`
  - `accepted` -> `completed` | `cancelled` | `no_show`
- Real-time notifications on every state change.
- Post-completion **Verified Review & Endorsement**: Only participants of a `completed` session can submit a rating (1–5) and optional skill endorsement, preventing fake reputation inflation.

### 3.4 Cross-College Project & Hackathon Squads
- Create project collaboration posts (e.g., Smart India Hackathon team, SaaS MVP, research paper).
- Specify required skills, team size, remote vs. campus-only, target timeline.
- Application workflow (`applied -> shortlisted -> accepted | rejected | withdrawn`).
- Automatic creation of a squad chat channel when members are accepted.

### 3.5 Real-Time Messaging & Notifications
- 1:1 direct conversations (tied to skill sessions or connections) and group squad chats.
- Persistent PostgreSQL message history + real-time delivery over WebSockets backed by Redis Pub/Sub.
- In-app notifications center with unread counts, read/mark-all-read actions, and live WebSocket push.

### 3.6 Career Roadmaps & Real Analytics
- Goal-oriented career tracks (e.g., Backend Engineer, Product Designer, Data Analyst) composed of milestones linked to skills and community resources.
- Student progress tracking (`not_started | in_progress | completed`).
- **Strictly Computed Dashboards:** All dashboard metrics (sessions completed, hours learned/taught, active squad memberships, skill endorsements, college leaderboard participation) are dynamically queried from PostgreSQL and optionally cached in Redis—never hardcoded or mocked.

### 3.7 Trust, Safety & Moderation
- User blocking (prevents messaging, session requests, and listing visibility).
- Reporting mechanism for profiles, listings, projects, and messages.
- Moderator review queue with audit trail (`audit_logs`).

---

## 4. Non-Functional Requirements

- **Correctness & Data Integrity:** All state transitions enforced server-side inside database transactions; foreign keys and check constraints at DB level.
- **Performance:** Sub-150ms p95 API latency for standard paginated reads; cursor/keyset or indexed offset pagination on all list endpoints.
- **Security:** OWASP ASVS-aligned auth, Argon2id hashing, short-lived JWT + rotating HttpOnly refresh tokens, strict RBAC, input validation, rate limiting.
- **Observability:** Structured JSON logs with correlation/request IDs, `/health/live` and `/health/ready` probes checking Postgres and Redis connectivity.
- **Testability:** Automated Pytest suite covering auth, authorization, session state machine, endorsements, and WebSocket flows; Vitest/Testing Library for critical frontend flows.
