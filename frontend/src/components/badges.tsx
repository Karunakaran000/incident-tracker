import type { Role, Severity, Status } from "../types";
import { SEVERITY_LABEL, STATUS_LABEL, Tone } from "../lib/format";
import { cn } from "./ui";

const base = "inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset whitespace-nowrap";

const SEV: Record<Severity, string> = {
  P1: "bg-red-50 text-red-700 ring-red-600/20",
  P2: "bg-orange-50 text-orange-700 ring-orange-600/20",
  P3: "bg-amber-50 text-amber-700 ring-amber-600/20",
  P4: "bg-slate-100 text-slate-600 ring-slate-500/20",
};
const STAT: Record<Status, string> = {
  open: "bg-sky-50 text-sky-700 ring-sky-600/20",
  acknowledged: "bg-violet-50 text-violet-700 ring-violet-600/20",
  in_progress: "bg-indigo-50 text-indigo-700 ring-indigo-600/20",
  resolved: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  closed: "bg-slate-100 text-slate-600 ring-slate-500/20",
};
const ROLE: Record<Role, string> = {
  admin: "bg-fuchsia-50 text-fuchsia-700 ring-fuchsia-600/20",
  engineer: "bg-indigo-50 text-indigo-700 ring-indigo-600/20",
  viewer: "bg-slate-100 text-slate-600 ring-slate-500/20",
};
const TONE: Record<Tone | "info", string> = {
  ok: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  warn: "bg-amber-50 text-amber-700 ring-amber-600/20",
  bad: "bg-red-50 text-red-700 ring-red-600/20",
  muted: "bg-slate-100 text-slate-500 ring-slate-500/20",
  info: "bg-sky-50 text-sky-700 ring-sky-600/20",
};

export const SeverityBadge = ({ severity }: { severity: Severity }) => (
  <span className={cn(base, SEV[severity])} title={SEVERITY_LABEL[severity]}>
    {severity}
  </span>
);
export const StatusBadge = ({ status }: { status: Status }) => <span className={cn(base, STAT[status])}>{STATUS_LABEL[status]}</span>;
export const RoleBadge = ({ role }: { role: Role }) => <span className={cn(base, ROLE[role], "capitalize")}>{role}</span>;
export const ToneBadge = ({ tone, children }: { tone: Tone | "info"; children: string }) => (
  <span className={cn(base, TONE[tone])}>{children}</span>
);
