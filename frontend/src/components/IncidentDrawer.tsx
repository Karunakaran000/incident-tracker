import { FormEvent, useEffect, useState } from "react";
import { api, errorMessage } from "../lib/api";
import { STATUS_LABEL, SEVERITY_LABEL, formatDateTime, slaInfo } from "../lib/format";
import { NEXT_STATUS } from "../types";
import type { Incident, IncidentEvent, PublicUser, Status } from "../types";
import { SeverityBadge, StatusBadge, ToneBadge } from "./badges";
import { Alert, Button, Drawer, Field, Spinner, inputCls } from "./ui";
import { useToast } from "./toast";

interface Props {
  incident: Incident;
  canWrite: boolean;
  assignable: PublicUser[];
  onClose: () => void;
  onUpdated: (incident: Incident) => void;
}

function describe(e: IncidentEvent): string {
  switch (e.kind) {
    case "created":
      return `Created (${e.detail})`;
    case "status":
      return `Status ${e.detail.replace("->", "→")}`;
    case "assigned":
      return `Assignee ${e.detail.replace("->", "→")}`;
    case "edited":
      return `Edited ${e.detail}`;
    default:
      return e.detail || e.kind;
  }
}

export default function IncidentDrawer({ incident, canWrite, assignable, onClose, onUpdated }: Props) {
  const toast = useToast();
  const [events, setEvents] = useState<IncidentEvent[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState(incident.title);
  const [description, setDescription] = useState(incident.description);

  useEffect(() => {
    const ctl = new AbortController();
    api<IncidentEvent[]>(`/incidents/${incident.id}/events`, { signal: ctl.signal })
      .then(setEvents)
      .catch((err) => {
        if (!(err instanceof DOMException)) setError(errorMessage(err));
      });
    return () => ctl.abort();
  }, [incident.id, incident.status, incident.assignee?.id, incident.title]);

  const closed = incident.status === "closed";
  const sla = slaInfo(incident);

  async function mutate(key: string, fn: () => Promise<Incident>, success: string) {
    setBusy(key);
    setError(null);
    try {
      onUpdated(await fn());
      toast.success(success);
      return true;
    } catch (err) {
      setError(errorMessage(err));
      return false;
    } finally {
      setBusy(null);
    }
  }

  const move = (to: Status) =>
    mutate(`to:${to}`, () => api<Incident>(`/incidents/${incident.id}/transition`, { method: "POST", body: { to } }), `Moved to ${STATUS_LABEL[to]}`);

  const assign = (value: string) =>
    mutate("assign", () => api<Incident>(`/incidents/${incident.id}`, { method: "PATCH", body: { assignee_id: value ? Number(value) : null } }), "Assignee updated");

  async function saveEdit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const ok = await mutate("edit", () => api<Incident>(`/incidents/${incident.id}`, { method: "PATCH", body: { title, description } }), "Incident updated");
    if (ok) setEditing(false);
  }

  // Keep the current assignee selectable even if they are no longer assignable (e.g. deactivated).
  const options = incident.assignee && !assignable.some((u) => u.id === incident.assignee!.id) ? [incident.assignee, ...assignable] : assignable;

  return (
    <Drawer title={`Incident #${incident.id}`} onClose={onClose}>
      <div className="space-y-6">
        {error && <Alert>{error}</Alert>}

        {editing ? (
          <form onSubmit={saveEdit} className="space-y-4">
            <Field label="Title" htmlFor="edit-title">
              <input id="edit-title" className={inputCls} value={title} onChange={(e) => setTitle(e.target.value)} minLength={3} maxLength={200} required />
            </Field>
            <Field label="Description" htmlFor="edit-desc">
              <textarea id="edit-desc" className={inputCls} rows={5} maxLength={5000} value={description} onChange={(e) => setDescription(e.target.value)} />
            </Field>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => { setEditing(false); setTitle(incident.title); setDescription(incident.description); }}>
                Cancel
              </Button>
              <Button type="submit" loading={busy === "edit"}>
                Save
              </Button>
            </div>
          </form>
        ) : (
          <div>
            <div className="flex items-start justify-between gap-3">
              <h3 className="text-lg font-semibold text-slate-900">{incident.title}</h3>
              {canWrite && !closed && (
                <Button variant="secondary" size="sm" onClick={() => setEditing(true)}>
                  Edit
                </Button>
              )}
            </div>
            <p className="mt-2 whitespace-pre-wrap text-sm text-slate-600">{incident.description || "No description provided."}</p>
          </div>
        )}

        <dl className="grid grid-cols-2 gap-x-4 gap-y-4 rounded-xl bg-slate-50 p-4 text-sm">
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Severity</dt>
            <dd className="mt-1 flex items-center gap-2">
              <SeverityBadge severity={incident.severity} />
              <span className="text-slate-600">{SEVERITY_LABEL[incident.severity].split(" · ")[1]}</span>
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Status</dt>
            <dd className="mt-1">
              <StatusBadge status={incident.status} />
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">SLA</dt>
            <dd className="mt-1">
              <ToneBadge tone={sla.tone}>{sla.label}</ToneBadge>
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Deadline</dt>
            <dd className="mt-1 text-slate-700">{formatDateTime(incident.sla_due_at)}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Created</dt>
            <dd className="mt-1 text-slate-700">
              {formatDateTime(incident.created_at)}
              {incident.created_by && <span className="block text-xs text-slate-500">by {incident.created_by.name}</span>}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Resolved</dt>
            <dd className="mt-1 text-slate-700">{formatDateTime(incident.resolved_at)}</dd>
          </div>
        </dl>

        <Field label="Assignee" htmlFor="assignee">
          <select
            id="assignee"
            className={inputCls}
            value={incident.assignee?.id ?? ""}
            disabled={!canWrite || closed || busy === "assign"}
            onChange={(e) => void assign(e.target.value)}
          >
            <option value="">Unassigned</option>
            {options.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </select>
        </Field>

        {canWrite && NEXT_STATUS[incident.status].length > 0 && (
          <div>
            <p className="mb-2 text-sm font-medium text-slate-700">Move to</p>
            <div className="flex flex-wrap gap-2">
              {NEXT_STATUS[incident.status].map((s) => (
                <Button key={s} variant={s === "resolved" ? "primary" : "secondary"} size="sm" loading={busy === `to:${s}`} disabled={busy !== null} onClick={() => void move(s)}>
                  {incident.status === "resolved" && s === "in_progress" ? "Reopen" : STATUS_LABEL[s]}
                </Button>
              ))}
            </div>
          </div>
        )}
        {!canWrite && <Alert tone="info">You have read-only access. Ask an engineer or administrator to update this incident.</Alert>}

        <div>
          <h4 className="mb-3 text-sm font-semibold text-slate-900">Activity</h4>
          {events === null && !error && (
            <div className="flex justify-center py-4 text-slate-400">
              <Spinner />
            </div>
          )}
          <ol className="relative space-y-4 border-l border-slate-200 pl-5">
            {events?.map((e, idx) => (
              <li key={idx} className="relative">
                <span className="absolute -left-[1.6rem] top-1.5 h-2 w-2 rounded-full bg-indigo-400 ring-4 ring-white" />
                <p className="text-sm text-slate-800">{describe(e)}</p>
                <p className="text-xs text-slate-500">
                  {e.actor ? e.actor.name : "System"} · {formatDateTime(e.created_at)}
                </p>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </Drawer>
  );
}
