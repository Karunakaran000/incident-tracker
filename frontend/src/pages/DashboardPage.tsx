import { ReactNode, useCallback, useEffect, useState } from "react";
import { SeverityBadge, StatusBadge } from "../components/badges";
import { IconAlert, IconClock, IconRefresh, IconUsers } from "../components/icons";
import { Alert, Button, Card, EmptyState, Spinner, cn } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { STATUS_LABEL, formatDuration, slaInfo } from "../lib/format";
import { Link } from "../lib/router";
import type { Dashboard, IncidentPage, Severity, Status } from "../types";

const SEVERITIES: Severity[] = ["P1", "P2", "P3", "P4"];
const STATUSES: Status[] = ["open", "acknowledged", "in_progress", "resolved", "closed"];
const SEV_BAR: Record<Severity, string> = { P1: "bg-red-500", P2: "bg-orange-500", P3: "bg-amber-400", P4: "bg-slate-400" };
const STATUS_BAR: Record<Status, string> = {
  open: "bg-sky-500",
  acknowledged: "bg-violet-500",
  in_progress: "bg-indigo-500",
  resolved: "bg-emerald-500",
  closed: "bg-slate-400",
};

function Kpi({ label, value, hint, to, tone, icon }: { label: string; value: string | number; hint?: string; to?: string; tone?: "bad"; icon: ReactNode }) {
  const body = (
    <Card className={cn("p-5 transition-shadow", to && "hover:shadow-md")}>
      <div className="flex items-start justify-between">
        <p className="text-sm font-medium text-slate-500">{label}</p>
        <span className={cn("rounded-lg p-2", tone === "bad" ? "bg-red-50 text-red-600" : "bg-indigo-50 text-indigo-600")}>{icon}</span>
      </div>
      <p className={cn("mt-3 text-3xl font-semibold tracking-tight", tone === "bad" ? "text-red-600" : "text-slate-900")}>{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </Card>
  );
  return to ? (
    <Link to={to} className="block rounded-xl">
      {body}
    </Link>
  ) : (
    body
  );
}

function BarRow({ label, count, max, color }: { label: string; count: number; max: number; color: string }) {
  const pct = max > 0 ? Math.max(count > 0 ? 3 : 0, Math.round((count / max) * 100)) : 0;
  return (
    <div className="grid grid-cols-[7.5rem_1fr_2rem] items-center gap-3 text-sm">
      <span className="truncate text-slate-600">{label}</span>
      <div className="h-2.5 overflow-hidden rounded-full bg-slate-100">
        <div className={cn("h-full rounded-full", color)} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-right font-medium tabular-nums text-slate-900">{count}</span>
    </div>
  );
}

function Trend({ points }: { points: { date: string; count: number }[] }) {
  const max = Math.max(1, ...points.map((p) => p.count));
  const w = 280;
  const h = 110;
  const slot = w / points.length;
  return (
    <svg viewBox={`0 0 ${w} ${h + 22}`} role="img" aria-label="Incidents opened per day, last 7 days" className="w-full">
      {points.map((p, i) => {
        const bh = Math.round((p.count / max) * h);
        const x = i * slot + slot * 0.15;
        return (
          <g key={p.date}>
            <rect x={x} y={h - bh} width={slot * 0.7} height={Math.max(bh, p.count ? 2 : 0)} rx="3" className="fill-indigo-500" />
            {p.count > 0 && (
              <text x={x + slot * 0.35} y={h - bh - 4} textAnchor="middle" className="fill-slate-600 text-[10px]">
                {p.count}
              </text>
            )}
            <text x={x + slot * 0.35} y={h + 14} textAnchor="middle" className="fill-slate-400 text-[10px]">
              {new Date(p.date + "T00:00:00").toLocaleDateString(undefined, { weekday: "short" })}
            </text>
          </g>
        );
      })}
      <line x1="0" x2={w} y1={h} y2={h} className="stroke-slate-200" />
    </svg>
  );
}

export default function DashboardPage() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [attention, setAttention] = useState<IncidentPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    try {
      const [d, a] = await Promise.all([
        api<Dashboard>("/dashboard", { signal }),
        api<IncidentPage>("/incidents?active=true&sort=sla&limit=6", { signal }),
      ]);
      setData(d);
      setAttention(a);
      setError(null);
    } catch (err) {
      if (!(err instanceof DOMException)) setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const ctl = new AbortController();
    void load(ctl.signal);
    const timer = window.setInterval(() => void load(), 30_000);
    return () => {
      ctl.abort();
      window.clearInterval(timer);
    };
  }, [load]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Dashboard</h1>
          <p className="text-sm text-slate-500">Live overview of incident load and SLA health.</p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => void load()} disabled={loading}>
          {loading ? <Spinner className="h-3.5 w-3.5" /> : <IconRefresh className="h-4 w-4" />} Refresh
        </Button>
      </div>

      {error && <Alert>{error}</Alert>}
      {!data && !error && (
        <div className="flex justify-center py-20 text-slate-400">
          <Spinner className="h-6 w-6" />
        </div>
      )}

      {data && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Kpi label="Open incidents" value={data.open_total} hint="Open, acknowledged or in progress" to="/incidents?active=1" icon={<IconAlert className="h-5 w-5" />} />
            <Kpi
              label="SLA breached"
              value={data.sla_breached_open}
              hint="Open incidents past their deadline"
              to="/incidents?active=1&breached=1"
              tone={data.sla_breached_open > 0 ? "bad" : undefined}
              icon={<IconClock className="h-5 w-5" />}
            />
            <Kpi label="Unassigned" value={data.unassigned_open} hint="Open with no owner" to="/incidents?active=1&unassigned=1" icon={<IconUsers className="h-5 w-5" />} />
            <Kpi label="Mean time to resolve" value={formatDuration(data.mttr_minutes)} hint="Across resolved incidents" icon={<IconClock className="h-5 w-5" />} />
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="p-5">
              <h2 className="mb-4 text-sm font-semibold text-slate-900">By severity</h2>
              <div className="space-y-3">
                {SEVERITIES.map((s) => (
                  <BarRow key={s} label={s} count={data.by_severity[s] ?? 0} max={Math.max(1, ...SEVERITIES.map((x) => data.by_severity[x] ?? 0))} color={SEV_BAR[s]} />
                ))}
              </div>
            </Card>
            <Card className="p-5">
              <h2 className="mb-4 text-sm font-semibold text-slate-900">By status</h2>
              <div className="space-y-3">
                {STATUSES.map((s) => (
                  <BarRow key={s} label={STATUS_LABEL[s]} count={data.by_status[s] ?? 0} max={Math.max(1, ...STATUSES.map((x) => data.by_status[x] ?? 0))} color={STATUS_BAR[s]} />
                ))}
              </div>
            </Card>
            <Card className="p-5">
              <h2 className="mb-2 text-sm font-semibold text-slate-900">Opened in the last 7 days</h2>
              <Trend points={data.created_last_7_days} />
            </Card>
          </div>

          <Card>
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
              <h2 className="text-sm font-semibold text-slate-900">Needs attention · closest SLA deadlines</h2>
              <Link to="/incidents?active=1" className="text-sm font-medium text-indigo-600 hover:text-indigo-700">
                View all
              </Link>
            </div>
            {attention && attention.items.length === 0 ? (
              <EmptyState title="All clear" hint="There are no open incidents." />
            ) : (
              <ul className="divide-y divide-slate-100">
                {attention?.items.map((i) => {
                  const sla = slaInfo(i);
                  return (
                    <li key={i.id} className="flex items-center gap-3 px-5 py-3">
                      <SeverityBadge severity={i.severity} />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium text-slate-900">
                          #{i.id} · {i.title}
                        </p>
                        <p className="text-xs text-slate-500">{i.assignee ? i.assignee.name : "Unassigned"}</p>
                      </div>
                      <StatusBadge status={i.status} />
                      <span className={cn("w-28 text-right text-xs font-medium", sla.tone === "bad" ? "text-red-600" : sla.tone === "warn" ? "text-amber-600" : "text-slate-500")}>
                        {sla.label}
                      </span>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
