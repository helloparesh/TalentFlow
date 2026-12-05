import { CheckCircle2, Clock, FileCheck2, Lock, Send, XCircle } from "lucide-react";

const BADGE_MAP: Record<string, { classes: string; icon: typeof Clock }> = {
  OPEN: { classes: "bg-emerald-50 text-emerald-800 border-emerald-200", icon: CheckCircle2 },
  APPLIED: { classes: "bg-sky-50 text-sky-800 border-sky-200", icon: Clock },
  SCREENING: { classes: "bg-indigo-50 text-indigo-800 border-indigo-200", icon: FileCheck2 },
  INTERVIEW: { classes: "bg-amber-50 text-amber-800 border-amber-200", icon: Clock },
  OFFER: { classes: "bg-purple-50 text-purple-800 border-purple-200", icon: Send },
  HIRED: { classes: "bg-emerald-50 text-emerald-800 border-emerald-200", icon: CheckCircle2 },
  REJECTED: { classes: "bg-rose-50 text-rose-800 border-rose-200", icon: XCircle },
  SCHEDULED: { classes: "bg-amber-50 text-amber-800 border-amber-200", icon: Clock },
  COMPLETED: { classes: "bg-emerald-50 text-emerald-800 border-emerald-200", icon: CheckCircle2 },
  CANCELLED: { classes: "bg-rose-50 text-rose-800 border-rose-200", icon: XCircle },
  SENT: { classes: "bg-indigo-50 text-indigo-800 border-indigo-200", icon: Send },
  ACCEPTED: { classes: "bg-emerald-50 text-emerald-800 border-emerald-200", icon: CheckCircle2 },
  DECLINED: { classes: "bg-rose-50 text-rose-800 border-rose-200", icon: XCircle },
  LOCKED: { classes: "bg-slate-100 text-slate-600 border-slate-200", icon: Lock },
  PENDING: { classes: "bg-amber-50 text-amber-800 border-amber-200", icon: Clock },
  SUBMITTED: { classes: "bg-sky-50 text-sky-800 border-sky-200", icon: FileCheck2 },
  VERIFIED: { classes: "bg-emerald-50 text-emerald-800 border-emerald-200", icon: CheckCircle2 },
  READY_FOR_DAY_1: { classes: "bg-emerald-50 text-emerald-800 border-emerald-200", icon: CheckCircle2 },
  IN_PROGRESS: { classes: "bg-sky-50 text-sky-800 border-sky-200", icon: Clock },
  NOT_STARTED: { classes: "bg-slate-100 text-slate-700 border-slate-200", icon: Clock },
};

export function StatusBadge({ status }: { status: string }) {
  const entry = BADGE_MAP[status] || {
    classes: "bg-slate-100 text-slate-700 border-slate-200",
    icon: Clock,
  };
  const Icon = entry.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${entry.classes}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{status.replaceAll("_", " ")}</span>
    </span>
  );
}
