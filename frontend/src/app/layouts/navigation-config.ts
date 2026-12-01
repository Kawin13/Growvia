import type { LucideIcon } from "lucide-react";
import {
  BarChart3,
  BookOpen,
  Building2,
  Coins,
  Compass,
  FileWarning,
  Flag,
  FolderKanban,
  Gavel,
  History,
  Home,
  LayoutDashboard,
  MessageSquare,
  Settings,
  ShieldAlert,
  ShieldCheck,
  TrendingUp,
  Users,
} from "lucide-react";

import type { SubnavLink } from "@/components/common/TabBar";

export interface NavItem {
  to: string;
  label: string;
  shortLabel?: string;
  icon: LucideIcon;
  matchPrefixes?: string[];
}

export const STUDENT_NAV_ITEMS: NavItem[] = [
  {
    to: "/dashboard",
    label: "Home",
    shortLabel: "Home",
    icon: Home,
    matchPrefixes: ["/dashboard", "/home"],
  },
  {
    to: "/discover",
    label: "Explore",
    shortLabel: "Explore",
    icon: Compass,
    matchPrefixes: ["/discover", "/skills", "/quick-help", "/colleges"],
  },
  {
    to: "/learning",
    label: "My Learning",
    shortLabel: "Learning",
    icon: BookOpen,
    matchPrefixes: ["/learning", "/requests", "/learning-sessions"],
  },
  {
    to: "/messages",
    label: "Messages",
    shortLabel: "Messages",
    icon: MessageSquare,
    matchPrefixes: ["/messages", "/notifications"],
  },
  {
    to: "/growth",
    label: "My Growth",
    shortLabel: "Growth",
    icon: TrendingUp,
    matchPrefixes: ["/growth", "/portfolio", "/wallet", "/reviews", "/challenges"],
  },
];

export const MODERATOR_NAV_ITEMS: NavItem[] = [
  { to: "/mod", label: "Moderation Dashboard", shortLabel: "Dashboard", icon: LayoutDashboard, matchPrefixes: ["/mod"] },
  { to: "/mod/reports", label: "Reports", shortLabel: "Reports", icon: Flag },
  { to: "/mod/disputes", label: "Disputes", shortLabel: "Disputes", icon: Gavel },
  { to: "/mod/content", label: "Reported Content", shortLabel: "Content", icon: FileWarning },
  { to: "/mod/safety", label: "Student Safety", shortLabel: "Safety", icon: ShieldAlert },
  { to: "/mod/audit", label: "Audit History", shortLabel: "Audit", icon: History },
];

export const ADMIN_NAV_ITEMS: NavItem[] = [
  { to: "/admin", label: "Admin Dashboard", shortLabel: "Dashboard", icon: LayoutDashboard },
  { to: "/admin/students", label: "Student Management", shortLabel: "Students", icon: Users },
  { to: "/admin/colleges", label: "College Management", shortLabel: "Colleges", icon: Building2 },
  { to: "/admin/skills", label: "Skills Catalogue", shortLabel: "Skills", icon: FolderKanban },
  { to: "/admin/reports", label: "Reports & Moderation", shortLabel: "Reports", icon: Flag },
  { to: "/admin/disputes", label: "Dispute Management", shortLabel: "Disputes", icon: Gavel },
  { to: "/admin/ledger", label: "Credit Ledger Audit", shortLabel: "Ledger", icon: Coins },
  { to: "/admin/analytics", label: "Platform Analytics", shortLabel: "Analytics", icon: BarChart3 },
  { to: "/admin/settings", label: "System Settings", shortLabel: "Settings", icon: Settings },
  { to: "/admin/audit", label: "Audit Logs", shortLabel: "Audit", icon: ShieldCheck },
];

export const DISCOVER_SUBNAV: SubnavLink[] = [
  { to: "/discover", label: "Find Students", matchExact: true },
  { to: "/skills", label: "Explore Skills", matchExact: true },
  { to: "/quick-help", label: "Get Quick Help", matchExact: true },
  { to: "/colleges", label: "Colleges", matchExact: true },
];

export const LEARNING_SUBNAV: SubnavLink[] = [
  { to: "/requests", label: "Requests", matchExact: true },
  { to: "/learning-sessions", label: "Sessions", matchExact: true },
  { to: "/learning?tab=teaching", label: "I'm Teaching", matchExact: true },
  { to: "/learning?tab=learning", label: "I'm Learning", matchExact: true },
];

export const COMMUNICATION_SUBNAV: SubnavLink[] = [
  { to: "/messages", label: "Messages", matchExact: true },
  { to: "/notifications", label: "Notifications", matchExact: true },
];

export const GROWTH_SUBNAV: SubnavLink[] = [
  { to: "/growth", label: "My Skills", matchExact: true },
  { to: "/portfolio", label: "My Portfolio", matchExact: true },
  { to: "/wallet", label: "My Wallet", matchExact: true },
  { to: "/reviews", label: "My Reputation", matchExact: true },
  { to: "/challenges", label: "Challenges", matchExact: true },
];

export function isNavItemActive(item: NavItem, pathname: string): boolean {
  if (item.to === "/mod" || item.to === "/admin") {
    return pathname === item.to;
  }
  if (item.matchPrefixes && item.matchPrefixes.length > 0) {
    return item.matchPrefixes.some(
      (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
    );
  }
  return pathname === item.to || pathname.startsWith(`${item.to}/`);
}

export function getPageTitleForPath(pathname: string): string {
  if (pathname === "/dashboard" || pathname === "/home") return "Home";
  if (pathname.startsWith("/discover")) return "Explore";
  if (pathname.startsWith("/skills")) return "Explore Skills";
  if (pathname.startsWith("/quick-help")) return "Get Quick Help";
  if (pathname.startsWith("/colleges")) return "Colleges";
  if (pathname.startsWith("/learning-sessions")) return "Sessions & History";
  if (pathname.startsWith("/learning")) return "My Learning";
  if (pathname.startsWith("/requests")) return "Learning Requests";
  if (pathname.startsWith("/messages")) return "Messages";
  if (pathname.startsWith("/notifications")) return "Notifications";
  if (pathname.startsWith("/growth")) return "My Growth";
  if (pathname.startsWith("/portfolio")) return "Skill Portfolio";
  if (pathname.startsWith("/wallet")) return "Growvia Wallet";
  if (pathname.startsWith("/reviews")) return "Reviews & Reputation";
  if (pathname.startsWith("/challenges")) return "Challenges & Achievements";
  if (pathname.startsWith("/profile/edit")) return "Edit Profile";
  if (pathname.startsWith("/settings/privacy")) return "Privacy Settings";
  if (pathname.startsWith("/settings")) return "Account Settings";
  if (pathname.startsWith("/sessions")) return "Security & Devices";
  if (pathname.startsWith("/u/")) return "Student Profile";
  if (pathname.startsWith("/mod")) return "Moderation Workspace";
  if (pathname.startsWith("/admin")) return "Admin Console";
  return "Growvia";
}
