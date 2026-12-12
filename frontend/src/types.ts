export type Role = "admin" | "engineer" | "viewer";
export type Severity = "P1" | "P2" | "P3" | "P4";
export type Status = "open" | "acknowledged" | "in_progress" | "resolved" | "closed";
export type Permission = "incident:read" | "incident:write" | "dashboard:read" | "user:manage";

export interface Me {
  id: number;
  name: string;
  email: string;
  role: Role;
  must_change_password: boolean;
  permissions: Permission[];
}
export interface AuthPayload {
  user: Me;
  csrf_token: string;
}
export interface PublicUser {
  id: number;
  name: string;
}
export interface Incident {
  id: number;
  title: string;
  description: string;
  severity: Severity;
  status: Status;
  assignee: PublicUser | null;
  created_by: PublicUser | null;
  created_at: string;
  sla_due_at: string;
  resolved_at: string | null;
  sla_breached: boolean;
}
export interface IncidentPage {
  items: Incident[];
  total: number;
  limit: number;
  offset: number;
}
export interface IncidentEvent {
  kind: string;
  detail: string;
  created_at: string;
  actor: PublicUser | null;
}
export interface AdminUser {
  id: number;
  name: string;
  email: string;
  role: Role;
  is_active: boolean;
  must_change_password: boolean;
  has_password: boolean;
  last_login_at: string | null;
  created_at: string | null;
  locked: boolean;
}
export interface Dashboard {
  by_status: Partial<Record<Status, number>>;
  by_severity: Partial<Record<Severity, number>>;
  open_total: number;
  sla_breached_open: number;
  unassigned_open: number;
  mttr_minutes: number | null;
  created_last_7_days: { date: string; count: number }[];
}

// UI hint only. The server enforces the real workflow and answers 409 on illegal moves.
export const NEXT_STATUS: Record<Status, Status[]> = {
  open: ["acknowledged", "in_progress"],
  acknowledged: ["in_progress", "resolved"],
  in_progress: ["resolved"],
  resolved: ["closed", "in_progress"],
  closed: [],
};
