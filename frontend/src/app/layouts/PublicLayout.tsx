import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bell,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from "lucide-react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import {
  ADMIN_NAV_ITEMS,
  MODERATOR_NAV_ITEMS,
  STUDENT_NAV_ITEMS,
  getPageTitleForPath,
  isNavItemActive,
} from "@/app/layouts/navigation-config";
import { ProfileMenu } from "@/app/layouts/ProfileMenu";
import { BrandLogo } from "@/components/common/BrandLogo";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/auth-context";
import { apiClient } from "@/lib/api-client";
import { cn } from "@/lib/utils";
import type { NotificationListResponse } from "@/types/api";

const PUBLIC_NAV_LINKS = [
  { to: "/discover", label: "Discover" },
  { to: "/quick-help", label: "Quick Help" },
  { to: "/colleges", label: "Colleges" },
  { to: "/how-it-works", label: "How It Works" },
  { to: "/about", label: "About" },
  { to: "/privacy", label: "Privacy" },
  { to: "/terms", label: "Terms" },
];

export function PublicLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const { isAuthenticated, user, clearSession } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const unreadQuery = useQuery({
    queryKey: ["notifications", "unread-badge"],
    enabled: Boolean(isAuthenticated && user),
    staleTime: 30_000,
    queryFn: async () => {
      const res = await apiClient.get<NotificationListResponse>("/notifications?unread_only=true");
      return res.data;
    },
  });

  const handleSignOut = async () => {
    await clearSession();
    navigate("/", { replace: true });
  };

  const isOnboarding = location.pathname.startsWith("/onboarding");

  // Authenticated Application Shell (Left Sidebar + Top Bar + Mobile Bottom Nav)
  if (isAuthenticated && user && !isOnboarding) {
    const roleNavItems =
      user.role === "admin"
        ? ADMIN_NAV_ITEMS
        : user.role === "moderator"
          ? MODERATOR_NAV_ITEMS
          : STUDENT_NAV_ITEMS;

    const mobileBottomItems = roleNavItems.slice(0, 5);
    const unreadCount = unreadQuery.data?.unread_count ?? 0;
    const topBarTitle = getPageTitleForPath(location.pathname);

    return (
      <div className="min-h-screen flex bg-slate-50/60 text-foreground">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-md focus:bg-navy-900 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white"
        >
          Skip to main content
        </a>

        {/* Desktop Left Collapsible Sidebar */}
        <aside
          aria-label="Sidebar navigation"
          className={cn(
            "hidden lg:flex flex-col shrink-0 border-r border-slate-200 bg-white transition-all duration-200 sticky top-0 h-screen",
            sidebarCollapsed ? "w-20" : "w-64"
          )}
        >
          <div className="flex h-16 items-center justify-between border-b border-slate-200 px-4">
            {!sidebarCollapsed && <BrandLogo />}
            <button
              type="button"
              onClick={() => setSidebarCollapsed((prev) => !prev)}
              aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-navy-900"
            >
              {sidebarCollapsed ? (
                <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
              ) : (
                <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          </div>

          <div className="flex-1 overflow-y-auto px-3 py-4">
            {!sidebarCollapsed && (
              <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                {user.role === "admin"
                  ? "Administration"
                  : user.role === "moderator"
                    ? "Moderation"
                    : "Student Workspace"}
              </p>
            )}
            <nav aria-label="Primary navigation" className="space-y-1">
              {roleNavItems.map((item) => {
                const Icon = item.icon;
                const active = isNavItemActive(item, location.pathname);
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    title={sidebarCollapsed ? item.label : undefined}
                    className={cn(
                      "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors",
                      active
                        ? "bg-emerald-50 text-emerald-800 font-semibold border border-emerald-200/70"
                        : "text-slate-600 hover:bg-slate-100 hover:text-navy-900",
                      sidebarCollapsed && "justify-center px-2"
                    )}
                  >
                    <Icon className={cn("h-4 w-4 shrink-0", active ? "text-emerald-700" : "text-slate-500")} aria-hidden="true" />
                    {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
                  </NavLink>
                );
              })}
            </nav>
          </div>

          {!sidebarCollapsed && (
            <div className="border-t border-slate-200 p-4 text-xs text-slate-500">
              <p className="font-semibold text-navy-900">Growvia</p>
              <p>Connect. Learn. Evolve.</p>
            </div>
          )}
        </aside>

        {/* Main Content Column */}
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 sm:px-6 backdrop-blur-md">
            <div className="flex items-center gap-3 min-w-0">
              <div className="lg:hidden">
                <BrandLogo />
              </div>
              <span className="hidden lg:inline text-sm font-semibold text-navy-900 truncate">
                {topBarTitle}
              </span>
            </div>

            <div className="flex items-center gap-3 shrink-0">
              <Link
                to="/notifications"
                aria-label="Notifications"
                className="relative inline-flex h-9 w-9 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 hover:text-navy-900"
              >
                <Bell className="h-4 w-4" aria-hidden="true" />
                {unreadCount > 0 && (
                  <span
                    aria-label={`${unreadCount} unread notifications`}
                    className="absolute -top-1 -right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-emerald-600 px-1 text-[10px] font-bold text-white"
                  >
                    {unreadCount > 99 ? "99+" : unreadCount}
                  </span>
                )}
              </Link>

              <ProfileMenu user={user} onSignOut={() => void handleSignOut()} />
            </div>
          </header>

          <main id="main-content" className="flex-1 pb-20 lg:pb-8">
            <Outlet />
          </main>
        </div>

        {/* Mobile Bottom Navigation */}
        <nav
          aria-label="Mobile bottom navigation"
          className="fixed bottom-0 inset-x-0 z-40 grid grid-cols-5 border-t border-slate-200 bg-white/95 backdrop-blur-md lg:hidden"
        >
          {mobileBottomItems.map((item) => {
            const Icon = item.icon;
            const active = isNavItemActive(item, location.pathname);
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={cn(
                  "flex flex-col items-center justify-center gap-1 py-2 text-[11px] font-medium transition-colors",
                  active ? "text-emerald-700 font-semibold" : "text-slate-500 hover:text-navy-900"
                )}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                <span className="truncate max-w-full px-1">{item.shortLabel ?? item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>
    );
  }

  // Unauthenticated / Onboarding Public Layout
  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-md focus:bg-navy-900 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white"
      >
        Skip to main content
      </a>

      <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <BrandLogo />

          <nav aria-label="Primary navigation" className="hidden lg:flex items-center gap-5">
            {PUBLIC_NAV_LINKS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  cn(
                    "whitespace-nowrap text-sm font-medium transition-colors",
                    isActive
                      ? "text-emerald-700 font-semibold"
                      : "text-slate-600 hover:text-navy-900"
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="hidden lg:flex items-center gap-3 shrink-0">
            {isAuthenticated && user ? (
              <>
                <span className="text-sm font-medium text-slate-700">
                  <strong className="text-navy-900">@{user.username}</strong>
                </span>
                <Button variant="outline" size="sm" onClick={() => void handleSignOut()}>
                  Sign Out
                </Button>
              </>
            ) : (
              <>
                <Button variant="ghost" asChild>
                  <Link to="/sign-in">Sign In</Link>
                </Button>
                <Button asChild>
                  <Link to="/register">Join Growvia</Link>
                </Button>
              </>
            )}
          </div>

          <button
            type="button"
            className="inline-flex lg:hidden items-center justify-center rounded-lg p-2 text-slate-700 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
            aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
            aria-expanded={mobileOpen}
            onClick={() => setMobileOpen((prev) => !prev)}
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {mobileOpen && (
          <div className="border-t border-slate-200 bg-white px-4 py-4 lg:hidden">
            <nav aria-label="Mobile navigation" className="flex flex-col space-y-2">
              {PUBLIC_NAV_LINKS.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    cn(
                      "rounded-lg px-3 py-2 text-sm font-medium",
                      isActive
                        ? "bg-emerald-50 text-emerald-700 font-semibold"
                        : "text-slate-700 hover:bg-slate-50"
                    )
                  }
                >
                  {item.label}
                </NavLink>
              ))}
              <div className="pt-2 flex flex-col gap-2 border-t border-slate-100">
                <Button variant="outline" asChild onClick={() => setMobileOpen(false)}>
                  <Link to="/sign-in">Sign In</Link>
                </Button>
                <Button asChild onClick={() => setMobileOpen(false)}>
                  <Link to="/register">Join Growvia</Link>
                </Button>
              </div>
            </nav>
          </div>
        )}
      </header>

      <main id="main-content" className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
          <div className="grid gap-8 md:grid-cols-3">
            <div className="space-y-3">
              <BrandLogo showTagline />
              <p className="text-sm text-slate-600 max-w-xs">
                An India-wide, multi-college student network built for structured peer skill
                exchange, hackathon squad building, and verifiable career growth.
              </p>
            </div>

            <div>
              <h2 className="text-sm font-semibold text-navy-900">Platform</h2>
              <ul className="mt-3 space-y-2 text-sm text-slate-600">
                <li>
                  <Link to="/how-it-works" className="hover:text-emerald-700">
                    How It Works
                  </Link>
                </li>
                <li>
                  <Link to="/about" className="hover:text-emerald-700">
                    About Growvia
                  </Link>
                </li>
                <li>
                  <Link to="/register" className="hover:text-emerald-700">
                    Create Student Account
                  </Link>
                </li>
                <li>
                  <Link to="/sign-in" className="hover:text-emerald-700">
                    Sign In
                  </Link>
                </li>
              </ul>
            </div>

            <div>
              <h2 className="text-sm font-semibold text-navy-900">Trust & Legal</h2>
              <ul className="mt-3 space-y-2 text-sm text-slate-600">
                <li>
                  <Link to="/privacy" className="hover:text-emerald-700">
                    Privacy Policy
                  </Link>
                </li>
                <li>
                  <Link to="/terms" className="hover:text-emerald-700">
                    Terms & Conditions
                  </Link>
                </li>
              </ul>
            </div>
          </div>

          <div className="mt-8 border-t border-slate-200 pt-6 flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-slate-500">
            <p>© {new Date().getFullYear()} Growvia. Connect. Learn. Evolve.</p>
            <p>Built for students across Indian colleges and universities.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
