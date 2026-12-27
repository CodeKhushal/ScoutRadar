import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, ExternalLink, Pause, Play } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { api, ApiError } from "../api/client";
import {
  Card,
  EmptyState,
  ErrorBanner,
  IncidentStatusBadge,
  LoadingState,
  Pagination,
  RangeSelector,
  StatusBadge,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import {
  formatBucketLabel,
  formatDateTime,
  formatMs,
  formatPct,
  formatRelativeTime,
} from "../lib/format";
import type {
  CheckResult,
  Incident,
  Monitor,
  MonitorMetrics,
  MonitorStatus,
  PerformanceTrend,
  TimeRange,
} from "../types/api";

export function MonitorDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { activeWorkspace } = useAuth();
  const canManage = activeWorkspace?.role === "OWNER" || activeWorkspace?.role === "ADMIN";

  const [range, setRange] = useState<TimeRange>("24h");
  const [checksPage, setChecksPage] = useState(1);
  const checksPageSize = 15;

  const [monitor, setMonitor] = useState<Monitor | null>(null);
  const [status, setStatus] = useState<MonitorStatus | null>(null);
  const [metrics, setMetrics] = useState<MonitorMetrics | null>(null);
  const [perf, setPerf] = useState<PerformanceTrend | null>(null);
  const [checks, setChecks] = useState<CheckResult[]>([]);
  const [checksTotal, setChecksTotal] = useState(0);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const workspaceId = activeWorkspace?.id ?? null;
  const load = useCallback(async () => {
    if (!id || !workspaceId) return;
    setLoading(true);
    setError(null);
    try {
      const [monRes, statRes, metRes, perfRes, chkRes, incRes] = await Promise.all([
        api.getMonitor(id),
        api.getMonitorStatus(id),
        api.getMonitorMetrics(id, range),
        api.getPerformanceTrend({ range, monitor_id: id }),
        api.listChecks(id, { page: checksPage, page_size: checksPageSize }),
        api.listIncidents({ monitor_id: id, page: 1, page_size: 10 }),
      ]);
      setMonitor(monRes);
      setStatus(statRes);
      setMetrics(metRes);
      setPerf(perfRes);
      setChecks(chkRes.items);
      setChecksTotal(chkRes.total);
      setIncidents(incRes.items);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load monitor details.");
    } finally {
      setLoading(false);
    }
  }, [id, workspaceId, range, checksPage]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleTogglePause = async () => {
    if (!monitor) return;
    try {
      if (monitor.is_active) {
        await api.pauseMonitor(monitor.id);
      } else {
        await api.resumeMonitor(monitor.id);
      }
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update monitor state.");
    }
  };

  if (loading && !monitor) return <LoadingState label="Loading monitor details..." />;
  if (error && !monitor) {
    return (
      <div className="space-y-4">
        <Link to="/monitors" className="inline-flex items-center gap-1.5 text-sm text-zinc-400 hover:text-zinc-200">
          <ArrowLeft className="h-4 w-4" /> Back to monitors
        </Link>
        <ErrorBanner message={error} onRetry={load} />
      </div>
    );
  }
  if (!monitor) return null;

  const chartData = (perf?.points ?? []).map((pt) => ({
    label: formatBucketLabel(pt.timestamp, perf?.bucket ?? "hour"),
    avg: pt.avg_response_time_ms,
    p95: pt.p95_response_time_ms,
  }));

  return (
    <div className="space-y-6">
      <div>
        <Link
          to="/monitors"
          className="mb-3 inline-flex items-center gap-1.5 text-xs font-medium text-zinc-400 hover:text-zinc-200"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back to monitors
        </Link>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-xl font-semibold tracking-tight text-zinc-50">{monitor.name}</h1>
              <StatusBadge status={monitor.last_status} isActive={monitor.is_active} />
            </div>
            <a
              href={monitor.target_url}
              target="_blank"
              rel="noreferrer"
              className="mt-1 inline-flex items-center gap-1 font-mono text-xs text-zinc-400 hover:text-emerald-400"
            >
              {monitor.target_url} <ExternalLink className="h-3 w-3" />
            </a>
            {status?.active_incident_id && (
              <div className="mt-2">
                <Link
                  to={`/incidents/${status.active_incident_id}`}
                  className="inline-flex items-center gap-1.5 rounded-md border border-rose-500/30 bg-rose-500/10 px-2.5 py-1 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
                >
                  Active incident — investigate
                </Link>
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <RangeSelector value={range} onChange={setRange} />
            {canManage && (
              <button
                type="button"
                onClick={handleTogglePause}
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-800"
              >
                {monitor.is_active ? (
                  <>
                    <Pause className="h-3.5 w-3.5" /> Pause
                  </>
                ) : (
                  <>
                    <Play className="h-3.5 w-3.5" /> Resume
                  </>
                )}
              </button>
            )}
          </div>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Card className="p-4">
          <div className="text-xs text-zinc-400">Uptime ({range.toUpperCase()})</div>
          <div className="mt-1.5 text-2xl font-semibold text-zinc-50 tabular-nums">
            {formatPct(metrics?.uptime_percentage)}
          </div>
          <div className="mt-1 text-xs text-zinc-500 tabular-nums">
            {metrics?.healthy_checks ?? 0} / {metrics?.total_checks ?? 0} healthy
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-zinc-400">Avg Latency</div>
          <div className="mt-1.5 text-2xl font-semibold text-zinc-50 tabular-nums">
            {formatMs(metrics?.avg_response_time_ms)}
          </div>
          <div className="mt-1 text-xs text-zinc-500 tabular-nums">
            Min {formatMs(metrics?.min_response_time_ms)} · Max {formatMs(metrics?.max_response_time_ms)}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-zinc-400">P95 Latency</div>
          <div className="mt-1.5 text-2xl font-semibold text-amber-300 tabular-nums">
            {formatMs(metrics?.p95_response_time_ms)}
          </div>
          <div className="mt-1 text-xs text-zinc-500">HTTP responses only</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-zinc-400">Error Rate</div>
          <div className="mt-1.5 text-2xl font-semibold text-zinc-50 tabular-nums">
            {formatPct(metrics?.error_rate_percentage)}
          </div>
          <div className="mt-1 text-xs text-zinc-500 tabular-nums">
            {metrics?.failed_checks ?? 0} failed checks
          </div>
        </Card>
      </div>

      {/* Latency Chart */}
      <Card className="p-5">
        <div className="mb-4">
          <h2 className="text-sm font-semibold text-zinc-100">Response Time History</h2>
          <p className="text-xs text-zinc-500">
            Checked every {monitor.check_interval_seconds}s · timeout {monitor.timeout_seconds}s ·
            last checked {formatRelativeTime(monitor.last_checked_at)}
          </p>
        </div>
        {chartData.length === 0 ? (
          <EmptyState
            title="No trend data for this range"
            description="Run the monitoring worker to collect response-time samples."
          />
        ) : (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                <XAxis dataKey="label" tick={{ fill: "#71717a", fontSize: 11 }} />
                <YAxis
                  tick={{ fill: "#71717a", fontSize: 11 }}
                  tickFormatter={(v: number) => `${v}ms`}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#09090b",
                    borderColor: "#27272a",
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(value: number) => formatMs(value)}
                />
                <Line type="monotone" dataKey="avg" name="Avg" stroke="#10b981" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="p95" name="P95" stroke="#f59e0b" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </Card>

      {/* Check History */}
      <Card>
        <div className="border-b border-zinc-800/80 px-5 py-3.5">
          <h2 className="text-sm font-semibold text-zinc-100">Check History</h2>
        </div>
        {checks.length === 0 ? (
          <EmptyState
            title="No checks recorded yet"
            description="Checks will appear here as soon as the worker polls this endpoint."
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-zinc-800/80 uppercase tracking-wider text-zinc-500">
                  <tr>
                    <th className="px-5 py-2.5">Checked At</th>
                    <th className="px-4 py-2.5">Status</th>
                    <th className="px-4 py-2.5">HTTP</th>
                    <th className="px-4 py-2.5">Latency</th>
                    <th className="px-5 py-2.5">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800/60">
                  {checks.map((c) => (
                    <tr key={c.id}>
                      <td className="whitespace-nowrap px-5 py-2.5 text-zinc-300">
                        {formatDateTime(c.checked_at)}
                      </td>
                      <td className="px-4 py-2.5">
                        <StatusBadge status={c.status} />
                      </td>
                      <td className="px-4 py-2.5 font-mono text-zinc-300 tabular-nums">
                        {c.http_status_code ?? "—"}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-zinc-300 tabular-nums">
                        {formatMs(c.response_time_ms)}
                      </td>
                      <td className="max-w-md truncate px-5 py-2.5 text-zinc-400">
                        {c.error_message || c.error_type || "OK"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={checksPage}
              pageSize={checksPageSize}
              total={checksTotal}
              onPageChange={setChecksPage}
            />
          </>
        )}
      </Card>

      {/* Related Incidents */}
      <Card>
        <div className="border-b border-zinc-800/80 px-5 py-3.5">
          <h2 className="text-sm font-semibold text-zinc-100">Related Incidents</h2>
        </div>
        {incidents.length === 0 ? (
          <EmptyState
            title="No incidents for this monitor"
            description="Repeated failures will automatically open an incident here."
          />
        ) : (
          <ul className="divide-y divide-zinc-800/60">
            {incidents.map((inc) => (
              <li key={inc.id}>
                <Link
                  to={`/incidents/${inc.id}`}
                  className="flex items-center justify-between px-5 py-3 transition hover:bg-zinc-800/40"
                >
                  <div>
                    <div className="text-sm font-medium text-zinc-100">{inc.title}</div>
                    <div className="text-xs text-zinc-500">Started {formatDateTime(inc.started_at)}</div>
                  </div>
                  <IncidentStatusBadge status={inc.status} />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
