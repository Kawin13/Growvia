import type { LucideIcon } from "lucide-react";
import { Link, useLocation } from "react-router-dom";

import { cn } from "@/lib/utils";

export interface TabItem {
  id: string;
  label: string;
  count?: number;
  icon?: LucideIcon;
}

interface TabBarProps {
  tabs: TabItem[];
  activeTab: string;
  onChange: (id: string) => void;
  ariaLabel?: string;
}

export function TabBar({ tabs, activeTab, onChange, ariaLabel = "Section tabs" }: TabBarProps) {
  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className="flex flex-wrap items-center gap-2 border-b border-slate-200 pb-3"
    >
      {tabs.map((tab) => {
        const Icon = tab.icon;
        const isActive = tab.id === activeTab;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={isActive}
            onClick={() => onChange(tab.id)}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600",
              isActive
                ? "bg-emerald-600 text-white shadow-sm"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200/80"
            )}
          >
            {Icon && <Icon className="h-4 w-4" aria-hidden="true" />}
            <span>{tab.label}</span>
            {typeof tab.count === "number" && (
              <span
                className={cn(
                  "rounded-full px-1.5 py-0.5 text-[11px] font-semibold",
                  isActive ? "bg-white/20 text-white" : "bg-white text-slate-700"
                )}
              >
                {tab.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export interface SubnavLink {
  to: string;
  label: string;
  matchExact?: boolean;
}

export function SectionSubnav({
  items,
  ariaLabel,
}: {
  items: SubnavLink[];
  ariaLabel: string;
}) {
  const location = useLocation();

  return (
    <nav aria-label={ariaLabel} className="flex flex-wrap items-center gap-2 border-b border-slate-200 pb-3">
      {items.map((item) => {
        const [itemPath, itemSearch] = item.to.split("?");
        const pathMatches = item.matchExact
          ? location.pathname === itemPath
          : location.pathname === itemPath;
        const searchMatches = itemSearch
          ? location.search === `?${itemSearch}`
          : !item.matchExact || location.search === "";
        const isActive = pathMatches && searchMatches;

        return (
          <Link
            key={item.to}
            to={item.to}
            className={cn(
              "inline-flex items-center rounded-lg px-3 py-1.5 text-sm font-medium transition-colors",
              isActive
                ? "bg-navy-900 text-white shadow-sm"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            )}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
