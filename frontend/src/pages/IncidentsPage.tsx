import { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import CreateIncidentModal from "../components/CreateIncidentModal";
import IncidentDrawer from "../components/IncidentDrawer";
import { SeverityBadge, StatusBadge } from "../components/badges";
import { IconChevronLeft, IconChevronRight, IconPlus, IconSearch } from "../components/icons";
import { Alert, Button, Card, EmptyState, Spinner, cn, inputCls } from "../components/ui";
import { useToast } from "../components/toast";
import { api, errorMessage } from "../lib/api";
import { STATUS_LABEL, formatDateTime, slaInfo } from "../lib/format";
import type { Incident, IncidentPage, PublicUser, Severity, Status } from "../types";

const PAGE_SIZE = 20;
const STATUSES: Status[] = ["open", "acknowledged", "in_progress", "resolved", "closed"];
const SEVERITIES: Severity[] = ["P1", "P2", "P3", "P4"];

interface Filters {
  q: string;
  status: "" | Status;
  severity: "" | Severity;
  assignee: string; // "" | "unassigned" | user id
  active: boolean;
  breached: boolean;
  sort: "newest" | "oldest" | "sla";
}

function initialFilters(search: string): Filters {
  const p = new URLSearchParams(search);
  const status = p.get("status") as Status | null;
  const severity = p.get("severity") as Severity | null;
  return {
    q: "",
    status: status && STATUSES.includes(status) ? status : "",
    severity: severity && SEVERITIES.includes(severity) ? severity : "",
    assignee: p.get("unassigned") === "1" ? "unassigned" : "",
    active: p.get("active") === "1",
    breached: p.get("breached") === "1",
    sort: p.get("breached") === "1" ? "sla" : "newest",
  };
}

export default function IncidentsPage() {
  const { can } = useAuth();
  const toast = useToast();
  const canWrite = can("incident:write");

  const [filters, setFilters] = useState<Filters>(() => initialFilters(window.location.search));
  const [debouncedQ, setDebouncedQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<IncidentPage | null>(null);
  const [assignable, setAssignable] = useState<PublicUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedQ(filters.q), 300);
    return () => window.clearTimeout(t);
  }, [filters.q]);

  useEffect(() => {
    api<PublicUser[]>("/users/assignable").then(setAssignable).catch(() => setAssignable([]));
  }, []);

  const query = useMemo(() => {
    const p = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(offset), sort: filters.sort });
    if (debouncedQ.trim()) p.set("q", debouncedQ.trim());
    if (filters.status) p.set("status", filters.status);
    if (filters.severity) p.set("severity", filters.severity);
    if (filters.assignee === "unassigned") p.set("unassigned", "true");
    else if (filters.assignee) p.set("assignee_id", filters.assignee);
    if (filters.active) p.set("active", "true");
    if (filters.breached) p.set("breached", "true");
    return p.toString();
  }, [debouncedQ, filters, offset]);

  useEffect(() => {
    const ctl = new AbortController();
    setLoading(true);
    api<IncidentPage>(`/incidents?${query}`, { signal: ctl.signal })
      .then((p) => {
        setPage(p);
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (err instanceof DOMException) return;
        setError(errorMessage(err));
        setLoading(false);
      });
    return () => ctl.abort();
  }, [query, reloadKey]);

  const update = <K extends keyof Filters>(key: K, value: Filters[K]) => {
    setFilters((f) => ({ ...f, [key]: value }));
    setOffset(0);
  };

  const onUpdated = useCallback((incident: Incident) => {
    setPage((p) => (p ? { ...p, items: p.items.map((i) => (i.id === incident.id ? incident : i)) } : p));
  }, []);

  const selected = page?.items.find((i) => i.id === selectedId) ?? null;
  const total = page?.total ?? 0;
  const from = total === 0 ? 0 : offset + 1;
  const to = Math.min(offset + PAGE_SIZE, total);
  const hasFilters = Boolean(filters.q || filters.status || filters.severity || filters.assignee || filters.active || filters.breached);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Incidents</h1>
          <p className="text-sm text-slate-500">Track, assign and resolve incidents against their SLA.</p>
        </div>
        {canWrite && (
          <Button onClick={() => setCreating(true)}>
            <IconPlus className="h-4 w-4" /> New incident
          </Button>
        )}
      </div>

      <Card className="p-4">
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-[1.5fr_repeat(4,1fr)]">
          <div className="relative">
            <IconSearch className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input aria-label="Search incidents" className={cn(inputCls, "pl-9")} placeholder="Search titles…" value={filters.q} onChange={(e) => update("q", e.target.value)} maxLength={100} />
          </div>
          <select aria-label="Status" className={inputCls} value={filters.status} onChange={(e) => update("status", e.target.value as Filters["status"])}>
            <option value="">All statuses</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {STATUS_LABEL[s]}
              </option>
            ))}
          </select>
          <select aria-label="Severity" className={inputCls} value={filters.severity} onChange={(e) => update("severity", e.target.value as Filters["severity"])}>
            <option value="">All severities</option>
            {SEVERITIES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          <select aria-label="Assignee" className={inputCls} value={filters.assignee} onChange={(e) => update("assignee", e.target.value)}>
            <option value="">Any assignee</option>
            <option value="unassigned">Unassigned</option>
            {assignable.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </select>
          <select aria-label="Sort" className={inputCls} value={filters.sort} onChange={(e) => update("sort", e.target.value as Filters["sort"])}>
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="sla">SLA deadline</option>
          </select>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-4 text-sm text-slate-600">
          <label className="inline-flex items-center gap-2">
            <input type="checkbox" className="h-4 w-4 rounded border-slate-300 text-indigo-600" checked={filters.active} onChange={(e) => update("active", e.target.checked)} />
            Active only
          </label>
          <label className="inline-flex items-center gap-2">
            <input type="checkbox" className="h-4 w-4 rounded border-slate-300 text-indigo-600" checked={filters.breached} onChange={(e) => update("breached", e.target.checked)} />
            SLA breached
          </label>
          {hasFilters && (
            <button
              className="font-medium text-indigo-600 hover:text-indigo-700"
              onClick={() => {
                setFilters({ q: "", status: "", severity: "", assignee: "", active: false, breached: false, sort: "newest" });
                setOffset(0);
              }}
            >
              Clear filters
            </button>
          )}
        </div>
      </Card>

      {error && <Alert>{error}</Alert>}

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">ID</th>
                <th className="px-4 py-3">Title</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Assignee</th>
                <th className="px-4 py-3">SLA</th>
                <th className="px-4 py-3">Created</th>
              </tr>
            </thead>
            <tbody className={cn("divide-y divide-slate-100", loading && "opacity-60")}>
              {page?.items.map((i) => {
                const sla = slaInfo(i);
                return (
                  <tr
                    key={i.id}
                    tabIndex={0}
                    onClick={() => setSelectedId(i.id)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") setSelectedId(i.id);
                    }}
                    className="cursor-pointer hover:bg-slate-50"
                  >
                    <td className="whitespace-nowrap px-4 py-3 font-medium text-slate-500">#{i.id}</td>
                    <td className="max-w-md px-4 py-3 font-medium text-slate-900">
                      <span className="line-clamp-1">{i.title}</span>
                    </td>
                    <td className="px-4 py-3">
                      <SeverityBadge severity={i.severity} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={i.status} />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-600">{i.assignee?.name ?? <span className="text-slate-400">Unassigned</span>}</td>
                    <td className={cn("whitespace-nowrap px-4 py-3 text-xs font-medium", sla.tone === "bad" ? "text-red-600" : sla.tone === "warn" ? "text-amber-600" : "text-slate-500")}>
                      {sla.label}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-500">{formatDateTime(i.created_at)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {loading && !page && (
          <div className="flex justify-center py-16 text-slate-400">
            <Spinner className="h-6 w-6" />
          </div>
        )}
        {page && page.items.length === 0 && (
          <EmptyState title={hasFilters ? "No incidents match your filters" : "No incidents yet"} hint={hasFilters ? "Try clearing some filters." : canWrite ? "Create the first incident to get started." : undefined} />
        )}
        <div className="flex items-center justify-between border-t border-slate-200 bg-white px-4 py-3 text-sm text-slate-600">
          <span>{total === 0 ? "0 results" : `${from}–${to} of ${total}`}</span>
          <div className="flex gap-2">
            <Button variant="secondary" size="sm" disabled={offset === 0 || loading} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))} aria-label="Previous page">
              <IconChevronLeft className="h-4 w-4" />
            </Button>
            <Button variant="secondary" size="sm" disabled={offset + PAGE_SIZE >= total || loading} onClick={() => setOffset(offset + PAGE_SIZE)} aria-label="Next page">
              <IconChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </Card>

      {selected && <IncidentDrawer incident={selected} canWrite={canWrite} assignable={assignable} onClose={() => setSelectedId(null)} onUpdated={onUpdated} />}
      {creating && (
        <CreateIncidentModal
          assignable={assignable}
          onClose={() => setCreating(false)}
          onCreated={(i) => {
            setCreating(false);
            toast.success(`Incident #${i.id} created`);
            setReloadKey((k) => k + 1);
            setSelectedId(i.id);
          }}
        />
      )}
    </div>
  );
}
