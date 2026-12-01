# Growvia — Complete Feature & Information Architecture Audit

**Audit Date:** 2026-12-01  
**Scope:** Complete frontend (`frontend/src/`) and backend (`backend/app/api/v1/`) inspection prior to structural reorganization.

---

## 1. Structural & UX Problems Identified

1. **Flat, Overloaded Top Navigation (`PublicLayout.tsx`)**:
   - Authenticated users see **10–11 flat horizontal links** (`Discover`, `Quick Help`, `Requests`, `Sessions`, `Messages`, `Wallet`, `Portfolio`, `Challenges`, `Alerts`, `Dashboard`, plus `Admin`) in a single top bar.
   - There is no grouping by user intent (Discover vs. My Learning vs. Communication vs. My Growth).
   - No collapsible desktop sidebar or mobile bottom navigation for primary areas.

2. **Dashboard Acting as a Link Dump (`DashboardPage.tsx`)**:
   - The top of `DashboardPage` contains **11 outline buttons** duplicating the top navbar (`Quick Help`, `Requests`, `Learning Sessions`, `Messages`, `Credit Wallet`, `Portfolio & Badges`, `Skill Challenges`, `Notifications`) alongside account links (`Public Profile`, `Edit Profile & Skills`, `Security & Sessions`).
   - Account/Profile/Settings links are mixed into Dashboard instead of living in a dedicated top-right Profile & Settings avatar menu.

3. **Duplicate / Overlapping Features**:
   - **Notifications appear in 3 places**: `/notifications` (`NotificationsPage`), a `"Notifications"` tab inside `/requests` (`RequestsPage`), and a summary card on `/dashboard`.
   - **Session Scheduling & Requests overlap**: `/requests` handles `PENDING -> ACCEPTED -> SCHEDULED -> COMPLETED` (`learning-requests`), while `/learning-sessions` handles direct `learning-sessions` scheduling, rescheduling, completion confirmation, disputes, and reviews.
   - **Two "Sessions" concepts with confusing names**: `/learning-sessions` (peer learning sessions) vs. `/sessions` (`SessionsPage` — active login device/JWT security sessions!). Users easily confuse "Sessions" with "Security & Sessions".
   - **Public Profile vs. Portfolio**: `/u/:username` (`PublicProfilePage`) and `/portfolio/:username` (`PortfolioPage`) both display bio, skills, stats, and achievements, while `/portfolio` has no clear sub-navigation from a unified "My Growth" area.

4. **Missing / Hard-to-Discover Features & Routes**:
   - **No top-right Profile & Settings menu**: `Edit Profile` (`/profile/edit`), `Public Profile` (`/u/:username`), and `Security & Sessions` (`/sessions`) are missing from the main header and only reachable from Dashboard buttons.
   - **No dedicated Account Settings or Privacy Settings pages**: Profile visibility and notification preferences are scattered across `/profile/edit`, `/onboarding`, and `/notifications`.
   - **No separate Moderator Workspace**: `moderator` and `admin` roles both share one monolithic `1,665-line` `/admin` page (`AdminPage.tsx`), with no role-tailored navigation for Moderators vs. Admins.
   - **Explore Skills / Skill Catalogue**: Backend `/skills` and `/skills/categories` exist, and `/colleges` exists, but there is no dedicated "Explore Skills" subsection inside Discover.
   - **Reviews & Reputation**: Reviews are embedded inside `/learning-sessions` (submit) and `/portfolio/:username` (display), with no dedicated Reviews & Reputation view in My Growth.

5. **Inconsistent Page Structure & Missing Shared UI Primitives**:
   - Pages use inconsistent ad-hoc headers, filter bars, loading text (`"Loading..."`), and empty states instead of shared `PageHeader`, `TabBar`, `FilterBar`, `EmptyState`, `LoadingSkeleton`, `StatusBadge`, and `ConfirmDialog` components.

---

## 2. Feature Classification Matrix

### Authentication & Account Security
| Feature | Location | Classification | Notes |
|---|---|---|---|
| Email/Password Sign In & Sign Up | `/sign-in`, `/register`, `/api/v1/auth/*` | Implemented and working | Argon2id + Supabase Auth |
| Google OAuth Sign-In | `/sign-in`, `/auth/google/callback` | Implemented and working | Verified live via Playwright MCP |
| Email Verification & Resend | `/verify-email`, `/dashboard` | Implemented and working | Supabase & backend endpoints |
| Forgot & Reset Password | `/forgot-password`, `/reset-password` | Implemented and working | Clean form & token flow |
| Active Device Sessions & Revoke | `/sessions`, `/api/v1/auth/sessions` | Implemented but needs improvement | Confusing route name (`/sessions`); needs to live under Profile -> Security |
| Student Onboarding | `/onboarding` | Implemented and working | Verified end-to-end in Playwright MCP |

### Home & Overview
| Feature | Location | Classification | Notes |
|---|---|---|---|
| Student Dashboard (`/dashboard`) | `/dashboard`, `/api/v1/dashboard/daily` | Implemented but needs improvement | Currently overloaded with 11 nav buttons; needs focused overview + quick cards |

### Discover
| Feature | Location | Classification | Notes |
|---|---|---|---|
| Find Students & Smart Matching | `/discover`, `/api/v1/discover/students` | Implemented and working | Needs clean subsection tabs (`Find Students`, `Skill Matching`, `Explore Skills`, `Quick Help`, `Colleges`) |
| Quick Help Board | `/quick-help`, `/api/v1/quick-help` | Implemented and working | Works well; should be a Discover subsection |
| Verified Colleges Directory | `/colleges`, `/api/v1/colleges` | Implemented and working | Works well; reachable under Discover |
| Explore Skills Catalogue | `/skills`, `/skills/categories` (API only) | Partially implemented | Backend API exists; no dedicated Discover subsection UI yet |

### My Learning
| Feature | Location | Classification | Notes |
|---|---|---|---|
| Learning Requests (Incoming/Outgoing) | `/requests`, `/api/v1/learning-requests` | Implemented but needs improvement | Mixes a duplicate `Notifications` tab; lacks status filter pills (`Pending`, `Accepted`, `Rejected`, `Cancelled`) |
| Learning Sessions (Schedule/Complete/Dispute) | `/learning-sessions`, `/api/v1/learning-sessions` | Implemented but needs improvement | Needs clear `Upcoming | Pending Confirmation | Completed | Cancelled` tabs + Teaching vs. Learning role badges |
| Learning History | `/learning-sessions` (filtered) | Partially implemented | No dedicated Learning History view/tab |

### Communication
| Feature | Location | Classification | Notes |
|---|---|---|---|
| Real-Time WebSocket Messaging | `/messages`, `/api/v1/messages` | Implemented and working | Verified live WebSocket connection & message send in Playwright MCP |
| Notification Centre | `/notifications`, `/api/v1/notifications` | Implemented but needs improvement | Duplicated inside `/requests`; unread badge missing from top bar |

### My Growth
| Feature | Location | Classification | Notes |
|---|---|---|---|
| My Skills Management | `/profile/edit`, `/api/v1/users/me/skills` | Implemented and working | Buried in `/profile/edit`; should also be accessible from My Growth |
| Skill Portfolio & Badges + PDF Export | `/portfolio`, `/portfolio/:username`, `/api/v1/portfolio/*` | Implemented and working | Needs clear placement under My Growth |
| Credit Wallet & Ledger | `/wallet`, `/api/v1/wallet/*` | Implemented and working | Should show Available, Held, Earned, Spent + transaction history cleanly |
| Reviews & Reputation | `/learning-sessions`, `/portfolio/:username`, `/api/v1/reputation/*` | Partially implemented | Split across pages; needs unified Reviews & Reputation view under My Growth |
| Skill Challenges | `/challenges`, `/api/v1/challenges` | Implemented and working | Needs placement under My Growth |

### Profile, Settings & Legal
| Feature | Location | Classification | Notes |
|---|---|---|---|
| Public Student Profile | `/u/:username`, `/api/v1/profiles/:username` | Implemented and working | Needs entry in top-right Profile menu |
| Edit Profile & College/Education | `/profile/edit` | Implemented and working | Needs entry in top-right Profile menu |
| Account & Privacy Settings | Scattered (`/profile/edit`, `/notifications`) | Partially implemented | Needs dedicated `/settings` & `/settings/privacy` routes under Profile menu |
| Help & Support, Terms, Privacy | `/how-it-works`, `/about`, `/terms`, `/privacy` | Implemented and working | Should be linked cleanly in Profile menu & footer |

### Moderation & Administration
| Feature | Location | Classification | Notes |
|---|---|---|---|
| Admin & Moderator Console | `/admin`, `/api/v1/admin/*` | Implemented but needs improvement | Single 1,665-line page mixing Moderator (Reports, Disputes, Safety, Audit) and Admin (Students, Colleges, Skills, Ledger, Analytics, Challenges) |
| Dedicated Moderator Workspace | None (shares `/admin`) | Not implemented (UI split) | Backend RBAC exists; frontend needs distinct Moderator vs. Admin navigation & views |
