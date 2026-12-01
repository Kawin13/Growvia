# Growvia — Information Architecture & Navigation Map

## 1. Application Shell Architecture

### Desktop Shell (Authenticated)
- **Left Collapsible Sidebar (`w-64` expanded / `w-16` collapsed)**:
  - Brand header (`Growvia · Connect. Learn. Evolve.`) + collapse toggle.
  - **Role-based primary navigation** grouped cleanly by domain.
- **Top Bar (`h-16`)**:
  - Current page title / breadcrumb context.
  - Quick search / contextual link where relevant.
  - **Notifications Bell** with live unread count badge (shown **only** when `unread_count > 0`) linking to `/notifications`.
  - **Profile & Settings Avatar Dropdown** in the top-right corner.

### Mobile Shell (Authenticated)
- **Top Header**: Brand logo, page title, Notifications Bell (with unread badge if > 0), and Profile Avatar menu button.
- **Fixed Bottom Navigation Bar** (`lg:hidden`):
  - **Student**: 5 primary areas (`Home`, `Discover`, `My Learning`, `Communication`, `My Growth`).
  - **Moderator**: `Dashboard`, `Reports`, `Disputes`, `Safety`, `Audit`.
  - **Admin**: `Dashboard`, `Students`, `Moderation`, `Ledger`, `More`.

### Public Shell (Unauthenticated)
- Clean marketing header (`Discover`, `Quick Help`, `Colleges`, `How It Works`, `About`, `Sign In`, `Join Growvia`) and footer.

---

## 2. Student Navigation Map (5 Primary Areas)

| Primary Area | Icon | Default Route | Subsections & Routes |
|---|---|---|---|
| **Home** | `Home` | `/dashboard` (alias `/home`) | Focused Overview: Welcome, Profile Completion, Suggested Peers, Incoming Requests, Upcoming Sessions, Recent Messages, Wallet Balance, Recent Notifications, Daily Activity |
| **Discover** | `Compass` | `/discover` | **Find Students** (`/discover`) · **Skill Matching** (`/discover?mode=matches`) · **Explore Skills** (`/skills`) · **Quick Help** (`/quick-help`) · **Colleges** (`/colleges`) |
| **My Learning** | `BookOpen` | `/learning` | **Overview** (`/learning`: My Teaching vs. My Learning) · **Learning Requests** (`/requests`) · **Sessions** (`/learning-sessions`) · **Learning History** (`/learning-sessions?tab=completed`) |
| **Communication** | `MessageSquare` | `/messages` | **Messages** (`/messages`) · **Notifications** (`/notifications`) — strictly separated |
| **My Growth** | `TrendingUp` | `/growth` | **Overview & Skills** (`/growth`) · **Skill Portfolio** (`/portfolio`) · **Growvia Wallet** (`/wallet`) · **Reviews & Reputation** (`/reviews`) · **Challenges & Achievements** (`/challenges`) |

---

## 3. Profile & Settings Menu (Top-Right Avatar Dropdown)

Separated from the 5 main learning navigation areas:
- **View My Profile** -> `/u/:username`
- **Edit Profile** -> `/profile/edit`
- **College & Education** -> `/profile/edit#college`
- **Account Settings** -> `/settings`
- **Privacy Settings** -> `/settings/privacy`
- **Security** -> `/sessions` (and `/security` alias)
- **Help & Support** -> `/how-it-works`
- **Terms & Privacy** -> `/terms` & `/privacy`
- **Logout** -> Signs out cleanly and redirects to `/`

---

## 4. Role-Based Navigation (Moderator & Admin)

### Moderator (`role === "moderator"`)
- **Moderation Dashboard** (`/mod`)
- **Reports** (`/mod/reports`)
- **Disputes** (`/mod/disputes`)
- **Reported Content** (`/mod/content`)
- **Student Safety** (`/mod/safety`)
- **Audit History** (`/mod/audit`)
- Plus Profile & Logout in top-right menu.

### Admin (`role === "admin"`)
- **Admin Dashboard** (`/admin`)
- **Student Management** (`/admin/students`)
- **College Management** (`/admin/colleges`)
- **Skills Catalogue** (`/admin/skills`)
- **Reports & Moderation** (`/admin/reports`)
- **Dispute Management** (`/admin/disputes`)
- **Credit Ledger Audit** (`/admin/ledger`)
- **Platform Analytics** (`/admin/analytics`)
- **System Settings** (`/admin/settings`)
- **Audit Logs** (`/admin/audit`)
- Plus Profile & Logout in top-right menu.

*Note: Backend endpoints in `/api/v1/admin/*` strictly enforce `require_roles("admin", "moderator")` and admin-only mutations on the server.*
