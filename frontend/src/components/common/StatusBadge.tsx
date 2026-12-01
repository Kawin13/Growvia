import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

const STATUS_STYLES: Record<string, string> = {
  pending: "bg-amber-50 text-amber-800 border-amber-200",
  requested: "bg-amber-50 text-amber-800 border-amber-200",
  open: "bg-amber-50 text-amber-800 border-amber-200",
  accepted: "bg-sky-50 text-sky-800 border-sky-200",
  scheduled: "bg-indigo-50 text-indigo-800 border-indigo-200",
  confirmed: "bg-emerald-50 text-emerald-800 border-emerald-200",
  completed: "bg-emerald-50 text-emerald-800 border-emerald-200",
  resolved: "bg-emerald-50 text-emerald-800 border-emerald-200",
  verified: "bg-emerald-50 text-emerald-800 border-emerald-200",
  active: "bg-emerald-50 text-emerald-800 border-emerald-200",
  cancelled: "bg-slate-100 text-slate-600 border-slate-200",
  rejected: "bg-rose-50 text-rose-800 border-rose-200",
  disputed: "bg-rose-50 text-rose-800 border-rose-200",
  suspended: "bg-rose-50 text-rose-800 border-rose-200",
};

export function StatusBadge({ status, label }: { status: string; label?: string }) {
  const normalized = status.toLowerCase();
  return (
    <Badge
      variant="outline"
      className={cn(
        "capitalize font-semibold",
        STATUS_STYLES[normalized] ?? "bg-slate-100 text-slate-700 border-slate-200"
      )}
    >
      {label ?? status.replace(/_/g, " ")}
    </Badge>
  );
}
