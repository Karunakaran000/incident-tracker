import type { Incident, Severity, Status } from "../types";

const dtf = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "—" : dtf.format(d);
}

export function timeAgo(iso: string | null | undefined): string {
  if (!iso) return "never";
  const secs = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
  if (secs < 60) return "just now";
  const mins = Math.round(secs / 60);
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.round(mins / 60);
  if (hours < 48) return `${hours}h ago`;
  return `${Math.round(hours / 24)}d ago`;
}

export function formatDuration(minutes: number | null): string {
  if (minutes === null) return "—";
  if (minutes < 60) return `${Math.round(minutes)}m`;
  const h = Math.floor(minutes / 60);
  const m = Math.round(minutes % 60);
  return m ? `${h}h ${m}m` : `${h}h`;
}

export type Tone = "ok" | "warn" | "bad" | "muted";

export function slaInfo(i: Incident): { label: string; tone: Tone } {
  if (i.resolved_at) return i.sla_breached ? { label: "Breached", tone: "bad" } : { label: "Met", tone: "ok" };
  if (i.status === "closed") return { label: "—", tone: "muted" };
  const mins = Math.round((new Date(i.sla_due_at).getTime() - Date.now()) / 60000);
  if (mins < 0) {
    const over = Math.abs(mins);
    return { label: `Overdue ${over >= 60 ? `${Math.floor(over / 60)}h ${over % 60}m` : `${over}m`}`, tone: "bad" };
  }
  const label = mins >= 60 ? `${Math.floor(mins / 60)}h ${mins % 60}m left` : `${mins}m left`;
  return { label, tone: mins <= 30 ? "warn" : "ok" };
}

export const STATUS_LABEL: Record<Status, string> = {
  open: "Open",
  acknowledged: "Acknowledged",
  in_progress: "In progress",
  resolved: "Resolved",
  closed: "Closed",
};

export const SEVERITY_LABEL: Record<Severity, string> = {
  P1: "P1 · Critical",
  P2: "P2 · High",
  P3: "P3 · Medium",
  P4: "P4 · Low",
};

export function randomPassword(length = 18): string {
  const alphabet = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789-_";
  const bytes = new Uint32Array(length);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => alphabet[b % alphabet.length]).join("");
}
