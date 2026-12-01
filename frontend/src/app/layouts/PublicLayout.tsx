import { useState } from "react";
import { Menu, X } from "lucide-react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";

import { BrandLogo } from "@/components/common/BrandLogo";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/auth-context";
import { cn } from "@/lib/utils";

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
  const { isAuthenticated, user, clearSession } = useAuth();
  const navigate = useNavigate();

  const handleSignOut = async () => {
    await clearSession();
    navigate("/", { replace: true });
  };

  const navLinks = isAuthenticated
    ? [
        { to: "/discover", label: "Discover" },
        { to: "/quick-help", label: "Quick Help" },
        { to: "/requests", label: "Requests" },
        { to: "/learning-sessions", label: "Sessions" },
        { to: "/messages", label: "Messages" },
        { to: "/wallet", label: "Wallet" },
        { to: "/portfolio", label: "Portfolio" },
        { to: "/challenges", label: "Challenges" },
        { to: "/notifications", label: "Alerts" },
        { to: "/dashboard", label: "Dashboard" },
        ...(user && (user.role === "admin" || user.role === "moderator")
          ? [{ to: "/admin", label: "Admin" }]
          : []),
      ]
    : PUBLIC_NAV_LINKS;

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
            {navLinks.map((item) => (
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
              {navLinks.map((item) => (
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
                {isAuthenticated && user ? (
                  <Button
                    variant="outline"
                    onClick={() => {
                      setMobileOpen(false);
                      void handleSignOut();
                    }}
                  >
                    Sign Out (@{user.username})
                  </Button>
                ) : (
                  <>
                    <Button variant="outline" asChild onClick={() => setMobileOpen(false)}>
                      <Link to="/sign-in">Sign In</Link>
                    </Button>
                    <Button asChild onClick={() => setMobileOpen(false)}>
                      <Link to="/register">Join Growvia</Link>
                    </Button>
                  </>
                )}
              </div>
            </nav>
          </div>
        )}
      </header>

      <main id="main-content" className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-navy-950 text-slate-300">
        <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:px-8">
          <div className="grid gap-10 md:grid-cols-4">
            <div className="md:col-span-2 space-y-3">
              <BrandLogo inverted showTagline />
              <p className="max-w-md text-sm leading-relaxed text-slate-400">
                An India-wide, multi-college student network built for structured peer skill
                exchange, hackathon squad building, and verifiable career growth.
              </p>
            </div>

            <div>
              <h2 className="font-display text-sm font-semibold uppercase tracking-wider text-white">
                Platform
              </h2>
              <ul className="mt-4 space-y-2.5 text-sm">
                <li>
                  <Link to="/how-it-works" className="hover:text-emerald-400 transition-colors">
                    How It Works
                  </Link>
                </li>
                <li>
                  <Link to="/about" className="hover:text-emerald-400 transition-colors">
                    About Growvia
                  </Link>
                </li>
                <li>
                  <Link to="/register" className="hover:text-emerald-400 transition-colors">
                    Create Student Account
                  </Link>
                </li>
                <li>
                  <Link to="/sign-in" className="hover:text-emerald-400 transition-colors">
                    Sign In
                  </Link>
                </li>
              </ul>
            </div>

            <div>
              <h2 className="font-display text-sm font-semibold uppercase tracking-wider text-white">
                Trust & Legal
              </h2>
              <ul className="mt-4 space-y-2.5 text-sm">
                <li>
                  <Link to="/privacy" className="hover:text-emerald-400 transition-colors">
                    Privacy Policy
                  </Link>
                </li>
                <li>
                  <Link to="/terms" className="hover:text-emerald-400 transition-colors">
                    Terms & Conditions
                  </Link>
                </li>
              </ul>
            </div>
          </div>

          <div className="mt-10 flex flex-col items-start justify-between gap-4 border-t border-slate-800 pt-6 text-xs text-slate-400 sm:flex-row sm:items-center">
            <p>© {new Date().getFullYear()} Growvia. Connect. Learn. Evolve.</p>
            <p>Built for students across Indian colleges and universities.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
