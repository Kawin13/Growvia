import { useState, type ReactNode } from "react";
import { CheckCircle2, Circle, HelpCircle, Info } from "lucide-react";

import { cn } from "@/lib/utils";

interface FeatureExplainerProps {
  title: string;
  whatItDoes: string;
  whenToUse: string;
  action?: ReactNode;
}

export function FeatureExplainer({
  title,
  whatItDoes,
  whenToUse,
  action,
}: FeatureExplainerProps) {
  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-emerald-200/80 bg-emerald-50/50 p-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="space-y-1 text-sm">
        <p className="font-bold text-navy-900 flex items-center gap-1.5">
          <Info className="h-4 w-4 text-emerald-700 shrink-0" aria-hidden="true" />
          {title}
        </p>
        <p className="text-slate-700">
          <span className="font-semibold text-navy-900">What it does:</span> {whatItDoes}
        </p>
        <p className="text-slate-600">
          <span className="font-semibold text-navy-900">When to use it:</span> {whenToUse}
        </p>
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

const WORKFLOW_STEPS = [
  { key: "pending", label: "Send Request" },
  { key: "accepted", label: "Request Accepted" },
  { key: "scheduled", label: "Schedule Session" },
  { key: "confirming", label: "Confirm Completion" },
  { key: "completed", label: "Credits & Feedback" },
] as const;

function getStepIndex(status: string, bothConfirmed = false): number {
  if (status === "completed" || bothConfirmed) return 4;
  if (status === "scheduled" || status === "confirmed") return 2;
  if (status === "accepted") return 1;
  return 0;
}

export function WorkflowStepper({
  status,
  nextHint,
  bothConfirmed = false,
}: {
  status: string;
  nextHint: string;
  bothConfirmed?: boolean;
}) {
  if (status === "cancelled" || status === "rejected" || status === "disputed") {
    return (
      <div className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-700">
        <span className="font-semibold text-navy-900">Status update:</span> {nextHint}
      </div>
    );
  }

  const activeIdx = getStepIndex(status, bothConfirmed);

  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        {WORKFLOW_STEPS.map((step, idx) => {
          const isDone = idx < activeIdx || (idx === 4 && status === "completed");
          const isCurrent = idx === activeIdx && status !== "completed";
          return (
            <div key={step.key} className="flex items-center gap-1.5 text-xs">
              {isDone ? (
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" aria-hidden="true" />
              ) : (
                <Circle
                  className={cn(
                    "h-3.5 w-3.5 shrink-0",
                    isCurrent ? "text-navy-900 fill-navy-900/15" : "text-slate-300"
                  )}
                  aria-hidden="true"
                />
              )}
              <span
                className={cn(
                  isDone
                    ? "font-semibold text-emerald-700"
                    : isCurrent
                      ? "font-bold text-navy-900"
                      : "text-slate-500"
                )}
              >
                {step.label}
              </span>
              {idx < WORKFLOW_STEPS.length - 1 && (
                <span className="text-slate-300 mx-0.5" aria-hidden="true">
                  →
                </span>
              )}
            </div>
          );
        })}
      </div>
      <p className="text-xs text-slate-600">
        <span className="font-semibold text-navy-900">What happens next:</span> {nextHint}
      </p>
    </div>
  );
}

export function InfoHint({ label, text }: { label: string; text: string }) {
  const [open, setOpen] = useState(false);

  return (
    <span className="relative inline-flex items-center">
      <button
        type="button"
        aria-label={label}
        aria-expanded={open}
        onClick={() => setOpen((prev) => !prev)}
        className="inline-flex h-5 w-5 items-center justify-center rounded-full text-slate-400 hover:bg-slate-100 hover:text-navy-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
      >
        <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
      {open && (
        <span
          role="note"
          className="absolute left-0 top-6 z-30 w-64 rounded-xl border border-slate-200 bg-white p-2.5 text-xs font-normal text-slate-700 shadow-lg"
        >
          {text}
        </span>
      )}
    </span>
  );
}
