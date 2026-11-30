import { Sprout } from "lucide-react";
import { Link } from "react-router-dom";

import { cn } from "@/lib/utils";

interface BrandLogoProps {
  className?: string;
  inverted?: boolean;
  showTagline?: boolean;
}

export function BrandLogo({
  className,
  inverted = false,
  showTagline = false,
}: BrandLogoProps) {
  return (
    <Link
      to="/"
      className={cn("inline-flex items-center gap-2.5 group focus-visible:outline-none", className)}
    >
      <span
        className={cn(
          "flex h-9 w-9 items-center justify-center rounded-xl transition-transform duration-150 group-hover:scale-105",
          inverted ? "bg-emerald-500 text-navy-950" : "bg-navy-900 text-emerald-400"
        )}
      >
        <Sprout className="h-5 w-5" aria-hidden="true" />
      </span>
      <span className="flex flex-col leading-none">
        <span
          className={cn(
            "font-display text-lg font-extrabold tracking-tight",
            inverted ? "text-white" : "text-navy-900"
          )}
        >
          Growvia
        </span>
        {showTagline && (
          <span
            className={cn(
              "mt-0.5 text-[11px] font-medium tracking-wide",
              inverted ? "text-slate-300" : "text-slate-500"
            )}
          >
            Connect. Learn. Evolve.
          </span>
        )}
      </span>
    </Link>
  );
}
