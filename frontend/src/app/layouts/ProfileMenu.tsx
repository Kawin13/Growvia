import { useEffect, useRef, useState } from "react";
import {
  ChevronDown,
  FileText,
  GraduationCap,
  HelpCircle,
  Lock,
  LogOut,
  Settings,
  Shield,
  User,
  UserPen,
} from "lucide-react";
import { Link } from "react-router-dom";

import type { UserPublic } from "@/types/api";

interface ProfileMenuProps {
  user: UserPublic;
  onSignOut: () => void;
}

export function ProfileMenu({ user, onSignOut }: ProfileMenuProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, []);

  const initials = (user.full_name || user.username || "G")
    .split(" ")
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  const menuLinks = [
    { to: `/u/${user.username}`, label: "View My Profile", icon: User },
    { to: "/profile/edit", label: "Edit Profile", icon: UserPen },
    { to: "/profile/edit#college", label: "College & Education", icon: GraduationCap },
    { to: "/settings", label: "Account Settings", icon: Settings },
    { to: "/settings/privacy", label: "Privacy Settings", icon: Lock },
    { to: "/sessions", label: "Security", icon: Shield },
    { to: "/how-it-works", label: "Help & Support", icon: HelpCircle },
    { to: "/terms", label: "Terms & Privacy", icon: FileText },
  ];

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        aria-label="Account menu"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((prev) => !prev)}
        className="flex items-center gap-2 rounded-full border border-slate-200 bg-white py-1 pl-1.5 pr-2.5 text-sm font-medium text-slate-700 shadow-xs transition-colors hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
      >
        {user.avatar_url ? (
          <img
            src={user.avatar_url}
            alt={user.full_name}
            className="h-7 w-7 rounded-full object-cover"
          />
        ) : (
          <span className="flex h-7 w-7 items-center justify-center rounded-full bg-emerald-600 text-xs font-bold text-white">
            {initials}
          </span>
        )}
        <span className="hidden sm:inline font-semibold text-navy-900">@{user.username}</span>
        <ChevronDown className="h-4 w-4 text-slate-500" aria-hidden="true" />
      </button>

      {open && (
        <div
          role="menu"
          aria-label="Profile and settings"
          className="absolute right-0 mt-2 w-64 rounded-2xl border border-slate-200 bg-white p-2 shadow-xl z-50"
        >
          <div className="border-b border-slate-100 px-3 py-2.5 mb-1">
            <p className="text-sm font-bold text-navy-900 truncate">{user.full_name}</p>
            <p className="text-xs text-slate-500 truncate">
              @{user.username} · <span className="capitalize">{user.role}</span>
            </p>
          </div>

          <div className="space-y-0.5">
            {menuLinks.map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  role="menuitem"
                  onClick={() => setOpen(false)}
                  className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-100 hover:text-navy-900"
                >
                  <Icon className="h-4 w-4 text-slate-500" aria-hidden="true" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </div>

          <div className="mt-1 border-t border-slate-100 pt-1">
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false);
                onSignOut();
              }}
              className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium text-rose-700 transition-colors hover:bg-rose-50"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              <span>Logout</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
