# Growvia — Playwright MCP & Automated QA Report

**Date:** 2026-12-01  
**Target Environments:**
- Frontend: `https://growvia-eight.vercel.app` (Vercel, commit `6c5c78d`)
- Backend: `https://growvia-7w72.onrender.com/api/v1` (Render)
- Database: Supabase Postgres (`gcccwesojsqxwtpateig`)

---

## 1. Automated Test & Build Results
- **Backend (`pytest -q`)**: `34 passed` in `45.53s`
- **Frontend Production Build (`tsc -b && vite build`)**: Passed (`0` TypeScript errors)
- **Frontend Linter (`eslint .`)**: Passed (`0` errors)
- **Frontend Unit/Integration (`vitest run`)**: `17 passed (17)`
- **Playwright Script Added**: `frontend/e2e/navigation-and-routes.spec.ts`

---

## 2. Live Playwright MCP Validation Summary

### Accounts Used
- **Student A (Provider/Mentor):** `kawindharma@gmail.com` (`@kawindharma`)
- **Student B (Learner):** `kawindharmaraj@gmail.com` (`@kawindharmaraj`)

### Verified Workflows
1. **Authentication & Onboarding**:
   - Student A Google OAuth sign-in -> automatic redirect to `/onboarding` -> selected `Indian Institute of Technology Madras`, added `Python` (`teach`, `advanced`), `FastAPI` (`teach`, `intermediate`), `UI/UX Design` (`learn`, `beginner`) -> `PUT /users/me/skills => [200]`, `PATCH /users/me => [200]` -> persisted in Supabase `public.profiles` & `public.user_skills`.
   - Student B Google OAuth sign-in -> `/profile/edit` -> added `UI/UX Design` (`teach`, `intermediate`) and `Python` (`learn`, `beginner`) -> `200 OK`.
   - Protected route guards & RBAC: unauthenticated `/dashboard` & `/learning` redirect to `/sign-in`; student visiting `/admin` redirects to `/unauthorized` (`Access Denied`).
   - Logout redirects cleanly to `/sign-in`.

2. **Reorganized Shell, Navigation & Responsive Design**:
   - **Desktop (`1280x800`)**: Left collapsible sidebar (`Home`, `Discover`, `My Learning`, `Communication`, `My Growth`), top bar with dynamic page title, live unread Notifications Bell (`2 unread notifications`), and top-right `Account menu` dropdown (`View My Profile`, `Edit Profile`, `College & Education`, `Account Settings`, `Privacy Settings`, `Security`, `Help & Support`, `Terms & Privacy`, `Logout`) with `Escape` key dismissal.
   - **Mobile (`375x812`)**: Fixed 5-item bottom navigation (`Home`, `Discover`, `Learning`, `Chat`, `Growth`) verified visible on `/growth`; `scrollWidth === clientWidth === 360` (**zero horizontal overflow**) on both `/discover` and `/growth`.

3. **Two-User Cross-Account Workflow (Student B ↔ Student A)**:
   - **Discovery & Matching (`/discover`)**: Student B (`@kawindharmaraj`) viewed **Best Matches** showing `@kawindharma` (`78% Match`, mutual skill swap + proficiency match).
   - **Learning Request Lifecycle (`/u/kawindharma` → `/requests`)**:
     - Student B sent `"Python Async & FastAPI Basics"` (`POST /api/v1/learning-requests => [201]`).
     - Student A saw request in `/learning` (`My Teaching`) and `/requests`, clicked **Accept** (`POST .../accept => [200]`), scheduled `2026-12-03T18:00` (`POST .../schedule => [200]`), and clicked **Confirm Completed**.
   - **Real-Time Messaging (`/messages`)**:
     - Student B connected via WebSocket (`Live WebSocket Connected`) and sent a message to Student A.
     - Student A received the unread indicator (`1`), opened the thread, and sent a reply.

---

## 3. Production Bugs Found & Fixed During Testing
1. **API Base URL missing `/api/v1` (`d1e8167`)**: Normalized `VITE_API_BASE_URL` in `api-client.ts` and `MessagesPage.tsx` so `/colleges` and WebSocket URLs resolve `/api/v1` reliably.
2. **Discover Colleges `422` (`b2212c1`)**: Updated `DiscoverPage.tsx` `collegesQuery` from `page_size: 100` to `page_size: 50` to match backend validation (`le=50`).
3. **Production DB `skill_sessions_status_check` `500` on Schedule**: Live Playwright MCP testing of `POST /api/v1/learning-requests/{id}/schedule` exposed an unhandled `500` because Supabase's `skill_sessions_status_check` constraint lacked `'scheduled'`, `'confirmed'`, and `'disputed'`. Applied Supabase migration `fix_skill_sessions_status_check` and re-verified `POST .../schedule => [200]`.

---

## 4. Remaining Unresolved / Deferred Items
- **Learner-side second confirmation & post-session review**: Student A (Mentor) confirmed completion; Student B (Learner) still needs to sign back in to confirm completion, trigger final credit release (`10 credits`), and submit a session review.
- **Live Moderator/Admin UI walkthrough**: Both `/mod/*` and `/admin/*` are RBAC-protected and verified blocked for `student` accounts; a live browser walkthrough with an actual `moderator` and `admin` account was not run because both provided accounts have `role = 'student'`.
