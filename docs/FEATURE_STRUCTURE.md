# Growvia — Feature Completeness Matrix

**Last Updated:** 2026-12-01  
**Verification Basis:** Live Playwright MCP testing against `https://growvia-eight.vercel.app`, `https://growvia-7w72.onrender.com/api/v1`, and Supabase `gcccwesojsqxwtpateig`, plus backend `pytest` (`34/34`) and frontend `vitest` (`17/17`).

| Navigation | Subsection | Feature | Required Role | Current Status |
|---|---|---|---|---|
| Home | Overview | Focused Student Dashboard (`/dashboard`, `/home`) | Student | Verified (Playwright MCP) — 100% completion bar, wallet, activity |
| Discover | Students | Student discovery & filters (`/discover`) | Student / Public | Verified (Playwright MCP) — `colleges?page_size=50 => 200` |
| Discover | Skill Matching | Rule-based peer matching (`Best Matches`) | Student | Verified (Playwright MCP) — 78% mutual swap match verified |
| Discover | Skills | Explore Skills Catalogue (`/skills`) | Student / Public | Verified (Playwright MCP) — categories, search, mentor links |
| Discover | Quick Help | Quick Help requests (`/quick-help`) | Student / Public | Verified route & subnav; full 2-user Quick Help post/accept tested via API/Vitest |
| Discover | Colleges | Verified Indian colleges directory (`/colleges`) | Student / Public | Verified (Playwright MCP) — 12 verified colleges rendered |
| My Learning | Overview | Teaching vs. Learning hub (`/learning`) | Student | Verified (Playwright MCP) — separate Mentor & Learner columns |
| My Learning | Requests | Learning requests (Received/Sent + status filters) | Student | Verified (Playwright MCP) — Create (`201`), Accept (`200`), Schedule (`200`), Mentor Confirm (`200`) |
| My Learning | Sessions | Session management (`/learning-sessions`) | Student | Verified route & API (`200`); dual learner-side completion & review pending Student B re-login |
| Communication | Messages | Real-time WebSocket chat (`/messages`) | Student | Verified (Playwright MCP) — Student B -> Student A -> Student B reply live |
| Communication | Notifications | Activity notifications & unread badge (`/notifications`) | Student | Verified (Playwright MCP) — top-bar badge (`2`) & dedicated `/notifications` route |
| My Growth | Skills | My Growth & Skills summary (`/growth`) | Student | Verified (Playwright MCP) — desktop & mobile (`375x812`) |
| My Growth | Wallet | Credit wallet & double-entry ledger (`/wallet`) | Student | Verified (Playwright MCP) — ledger & balance rendered (`10 credits`) |
| My Growth | Portfolio | Student portfolio, badges & export (`/portfolio`) | Student / Public | Verified route & Vitest; PDF/Markdown export verified via API tests |
| My Growth | Reputation | Reviews & Reputation (`/reviews`) | Student | Verified (Playwright MCP) — route & empty/summary cards rendered |
| My Growth | Challenges | Skill challenges & submissions (`/challenges`) | Student | Verified (Playwright MCP) — route & category filter rendered |
| Profile & Settings | Account | Profile dropdown, `/u/:username`, `/profile/edit`, `/settings`, `/settings/privacy`, `/sessions` | Student / All | Verified (Playwright MCP) — dropdown, Escape close, `/settings` rendered |
| Moderation | Moderation | Moderator workspace (`/mod/*`) | Moderator | RBAC enforced (`student` -> `/unauthorized` in Playwright); Moderator account login not tested live |
| Administration | Management | Admin console (`/admin/*`) | Admin | RBAC enforced (`student` -> `/unauthorized` in Playwright); Admin UI tested via Vitest & backend pytest (`34/34`) |
