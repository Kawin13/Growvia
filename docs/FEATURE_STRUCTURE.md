# Growvia — Feature Completeness Matrix

**Last Updated:** 2026-12-01  
**Legend:**
- `Pending Reorg & E2E` — Audited; awaiting reorganized UI + Playwright MCP verification.
- `Verified (Playwright MCP)` — End-to-end verified in live browser against hosted Vercel/Render/Supabase.
- `Partial / Needs Improvement` — Backend/partial UI exists; needs structural completion.

| Navigation | Subsection | Feature | Required Role | Current Status |
|---|---|---|---|---|
| Home | Overview | Student dashboard | Student | Pending Reorg & E2E |
| Discover | Students | Student discovery | Student / Public | Verified (Playwright MCP) — re-verify in new shell |
| Discover | Skill Matching | Rule-based peer matching | Student | Verified (Playwright MCP) — re-verify in new shell |
| Discover | Skills | Skill catalogue | Student / Public | Partial / Needs Improvement (adding `/skills` page) |
| Discover | Quick Help | Quick Help requests | Student / Public | Pending Reorg & E2E |
| Discover | Colleges | Verified Indian colleges directory | Student / Public | Verified (Playwright MCP) |
| My Learning | Overview | Teaching vs. Learning summary | Student | Partial / Needs Improvement (adding `/learning` hub) |
| My Learning | Requests | Learning requests (Received/Sent + filters) | Student | Verified create/list; pending Accept/Complete E2E |
| My Learning | Sessions | Session management (Upcoming/Pending/Completed/Cancelled) | Student | Pending Reorg & E2E |
| Communication | Messages | Real-time WebSocket chat | Student | Verified connect & send; pending 2-user reply E2E |
| Communication | Notifications | Activity notifications & preferences | Student | Pending Reorg & E2E |
| My Growth | Skills | My Skills (Teach / Learn) | Student | Verified (Playwright MCP) |
| My Growth | Wallet | Credit wallet & double-entry ledger | Student | Verified render; pending session credit transfer E2E |
| My Growth | Portfolio | Student portfolio, badges & PDF export | Student / Public | Pending Reorg & E2E |
| My Growth | Reputation | Reviews and ratings | Student | Partial / Needs Improvement (adding `/reviews` view) |
| My Growth | Challenges | Skill challenges & submissions | Student | Pending Reorg & E2E |
| Profile & Settings | Account | View/Edit Profile, College, Account, Privacy, Security | Student / All | Partial / Needs Improvement (adding `/settings` & `/settings/privacy`) |
| Moderation | Moderation | Moderator Dashboard, Reports, Disputes, Safety, Audit | Moderator | Partial / Needs Improvement (adding `/mod/*` views) |
| Administration | Management | Admin Dashboard, Students, Colleges, Skills, Ledger, Analytics, Settings, Audit | Admin | Pending Reorg & E2E |
