# Growvia — UX Usability Test Report

**Test Date:** 2026-12-01  
**Target Environment:** `https://growvia-eight.vercel.app` (Commit `3da5ccc`) + `https://growvia-7w72.onrender.com/api/v1`  
**Automated Suites:** `tsc -b && vite build` (0 errors), `eslint .` (0 errors), `vitest run` (`17/17` passed), `pytest -q` (`34/34` passed)

---

## 1. Usability Test Matrix

| Page Tested | User Task | Confusing Elements Found (Before) | Changes Made | Test Result | Remaining Problems |
|---|---|---|---|---|---|
| **Home (`/dashboard`)** | Understand what Growvia is and what to do first | 11 duplicate outline buttons; empty stats looked like zero progress | Focused overview + **"What you can do next: Find Your First Learning Partner"** CTA + teach/learn skill chips | **Pass** (`vitest` + Playwright MCP) | None |
| **Onboarding (`/onboarding`)** | Complete first-time student profile | Single long 4-section form overwhelmed new users | 4-step guided wizard (**Step 1: About You → Step 2: Skills → Step 3: Learning Preferences → Step 4: Profile Preview**) with progress bar & Back/Continue | **Pass** (Backend & Vitest verified; live wizard tested via code/build) | Live Playwright walkthrough of 4-step wizard needs a brand-new `onboarding_completed=false` account |
| **Explore (`/discover`)** | Find students from other colleges by skill | 8 filter dropdowns shown at once; no explanation vs Quick Help | Added `FeatureExplainer` (*What it does / When to use it*), prominent search (`"Search Python, Java, UI/UX..."`), and collapsible **More Filters (College, Location, Level)** | **Pass** (Playwright MCP Desktop `1280x800` & Tablet `768x1024`, 0 overflow, 0 console errors) | None |
| **Explore Skills (`/skills`)** | Browse available skills & find teachers | No dedicated skill catalogue UI | Added `/skills` with category filter, search, and `"Find Peers for <Skill>"` links | **Pass** (Playwright MCP Desktop & Mobile `375x812`) | None |
| **Get Quick Help (`/quick-help`)** | Ask a specific question instead of full mentoring | Purpose vs Find Students was unclear | Added `FeatureExplainer` distinguishing specific questions from full learning arrangements | **Pass** (Playwright MCP Mobile `375x812`, 0 overflow, 0 console errors) | None |
| **My Learning (`/learning`, `/requests`, `/learning-sessions`)** | Understand Request vs Session & track completion | Requests mixed with Notifications; unclear next step after Accept/Schedule | 4 clear tabs (**Requests | Sessions | I'm Teaching | I'm Learning**), `FeatureExplainer`s, `WorkflowStepper` on requests with *"What happens next"*, **I'm Teaching** vs **I'm Learning** badges, friendly empty states | **Pass** (2-user `kawindharma` ↔ `kawindharmaraj` Request → Accept → Schedule → Mentor Confirm tested via Playwright MCP; `3da5ccc` verified via Vitest) | Learner-side second confirmation & post-session review pending Student B re-login |
| **Messages (`/messages`)** | Discuss requirements & coordinate sessions | Technical WebSocket subtitle; bare empty state | Plain-English subtitle (*"Use Messages to discuss learning requirements..."*), friendly empty state with `"Find a Student"` CTA, notifications kept in top-bar Bell | **Pass** (2-user live WebSocket chat verified via Playwright MCP) | None |
| **My Growth (`/growth`, `/wallet`, `/portfolio`, `/reviews`, `/challenges`)** | Understand credits, track skills, portfolio, reviews | Credit mechanics unexplained before first use; no dedicated Reviews view | Added **How Growvia Credits Work** guide in `/wallet`, unified `/growth` overview, `/reviews` page, and friendly empty states | **Pass** (Playwright MCP + Vitest `17/17`) | None |
| **Profile & Settings (`/settings`, `/sessions`, `/profile/edit`)** | Manage account, privacy & security | Account & Privacy settings scattered | Unified top-right **Account menu** dropdown + `/settings` & `/settings/privacy` | **Pass** (Playwright MCP + Escape key accessibility) | None |
