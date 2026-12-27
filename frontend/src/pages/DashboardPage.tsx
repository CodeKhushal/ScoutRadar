import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";
import {
  Area,
  AreaChart,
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
  PageHeader,
  RangeSelector,
  StatusBadge,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { formatBucketLabel, formatMs, formatPct, formatRelativeTime } from "../lib/format";
import type {
  DashboardSummary,
  Incident,
  Monitor,
  PerformanceTrend,
  TimeRange,
  UptimeTrend,
} from "../types/api";

export function DashboardPage() {
  const { activeWorkspace } = useAuth();
  const [range, setRange] = useState<TimeRange>("24h");
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [uptime, setUptime] = useState<UptimeTrend | null>(null);
  const [performance, setPerformance] = useState<PerformanceTrend | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [monitors, setMonitors] = useState<Monitor[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const workspaceId = activeWorkspace?.id ?? null;
  const load = useCallback(async () => {
    if (!workspaceId) return;
    setLoading(true);
    setError(null);
    try {
      const [sumRes, upRes, perfRes, incRes, monRes] = await Promise.all([
        api.getDashboardSummary(range),
        api.getUptimeTrend({ range }),
        api.getPerformanceTrend({ range }),
        api.listIncidents({ page: 1, page_size: 5 }),
        api.listMonitors({ page: 1, page_size: 6 }),
      ]);
      setSummary(sumRes);
      setUptime(upRes);
      setPerformance(perfRes);
      setIncidents(incRes.items);
      setMonitors(monRes.items);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load dashboard metrics.");
    } finally {
      setLoading(false);
    }
  }, [workspaceId, range]);

  useEffect(() => {
    void load();
  }, [load]);

  const uptimeChartData = (uptime?.points ?? []).map((pt) => ({
    label: formatBucketLabel(pt.timestamp, uptime?.bucket ?? "hour"),
    uptime: pt.uptime_percentage,
    checks: pt.total_checks,
  }));

  const perfChartData = (performance?.points ?? []).map((pt) => ({
    label: formatBucketLabel(pt.timestamp, performance?.bucket ?? "hour"),
    avg: pt.avg_response_time_ms,
    p95: pt.p95_response_time_ms,
    errorRate: pt.error_rate_percentage,
  }));

  return (
    <div>
      <PageHeader
        title="Dashboard"
        description={
          activeWorkspace ? `Live overview for ${activeWorkspace.name}` : "Service health overview"
        }
        actions={
          <>
            <RangeSelector value={range} onChange={setRange} />
            <Link
              to="/monitors"
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-zinc-950 hover:bg-emerald-400"
            >
              Manage monitors
            </Link>
          </>
        }
      />

      {error && (
        <div className="mb-4">
          <ErrorBanner message={error} onRetry={load} />
        </div>
      )}

      {loading || !summary ? (
        <LoadingState label="Loading dashboard metrics..." />
      ) : (
        <div className="space-y-6">
          {/* Stat cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Card className="p-4">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>Total Monitors</span>
                <Activity className="h-4 w-4 text-zinc-500" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-zinc-50 tabular-nums">
                {summary.total_monitors}
              </div>
              <div className="mt-1 text-xs text-zinc-500 tabular-nums">
                {summary.active_monitors} active · {summary.paused_monitors} paused
              </div>
            </Card>

            <Card className="p-4">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>Healthy</span>
                <CheckCircle2 className="h-4 w-4 text-emerald-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-emerald-400 tabular-nums">
                {summary.healthy_monitors}
              </div>
              <div className="mt-1 text-xs text-zinc-500 tabular-nums">
                {summary.unhealthy_monitors} unhealthy · {summary.pending_monitors} pending
              </div>
            </Card>

            <Card className="p-4">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>Active Incidents</span>
                <ShieldAlert
                  className={`h-4 w-4 ${summary.active_incidents > 0 ? "text-rose-400" : "text-zinc-500"}`}
                />
              </div>
              <div
                className={`mt-2 text-2xl font-semibold tabular-nums ${summary.active_incidents > 0 ? "text-rose-400" : "text-zinc-50"}`}
              >
                {summary.active_incidents}
              </div>
              <div className="mt-1 text-xs text-zinc-500 tabular-nums">
                {summary.open_incidents} open · {summary.acknowledged_incidents} acknowledged
              </div>
            </Card>

            <Card className="p-4">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>Overall Uptime ({range.toUpperCase()})</span>
                <TrendingUp className="h-4 w-4 text-emerald-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-zinc-50 tabular-nums">
                {formatPct(summary.overall_uptime_percentage)}
              </div>
              <div className="mt-1 text-xs text-zinc-500 tabular-nums">
                {summary.total_checks.toLocaleString()} checks recorded
              </div>
            </Card>
          </div>

          {/* Charts */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card className="p-5">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-zinc-100">Response Time Trend</h2>
                  <p className="text-xs text-zinc-500">Average and P95 latency (ms)</p>
                </div>
              </div>
              {perfChartData.length === 0 ? (
                <EmptyState
                  title="No latency data yet"
                  description="Once the monitoring worker records checks, average and P95 trends appear here."
                />
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={perfChartData}>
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
                      <Line
                        type="monotone"
                        dataKey="avg"
                        name="Avg Latency"
                        stroke="#10b981"
                        strokeWidth={2}
                        dot={false}
                      />
                      <Line
                        type="monotone"
                        dataKey="p95"
                        name="P95 Latency"
                        stroke="#f59e0b"
                        strokeWidth={2}
                        dot={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>

            <Card className="p-5">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-zinc-100">Availability Trend</h2>
                  <p className="text-xs text-zinc-500">Uptime percentage over time</p>
                </div>
              </div>
              {uptimeChartData.length === 0 ? (
                <EmptyState
                  title="No uptime history yet"
                  description="Availability buckets populate automatically as health checks complete."
                />
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={uptimeChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                      <XAxis dataKey="label" tick={{ fill: "#71717a", fontSize: 11 }} />
                      <YAxis
                        domain={[0, 100]}
                        tick={{ fill: "#71717a", fontSize: 11 }}
                        tickFormatter={(v: number) => `${v}%`}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#09090b",
                          borderColor: "#27272a",
                          borderRadius: 8,
                          fontSize: 12,
                        }}
                        formatter={(value: number) => `${value.toFixed(2)}%`}
                      />
                      <Area
                        type="monotone"
                        dataKey="uptime"
                        name="Uptime"
                        stroke="#10b981"
                        fill="#10b981"
                        fillOpacity={0.14}
                        strokeWidth={2}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>
          </div>

          {/* Bottom panels */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card>
              <div className="flex items-center justify-between border-b border-zinc-800/80 px-5 py-3.5">
                <h2 className="text-sm font-semibold text-zinc-100">Recent Monitors</h2>
                <Link
                  to="/monitors"
                  className="inline-flex items-center gap-1 text-xs font-medium text-emerald-400 hover:text-emerald-300"
                >
                  View all <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
              {monitors.length === 0 ? (
                <EmptyState
                  title="No monitors registered"
                  description="Add your first HTTP/HTTPS endpoint to start tracking uptime and latency."
                  action={
                    <Link
                      to="/monitors"
                      className="rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-zinc-950 hover:bg-emerald-400"
                    >
                      Add monitor
                    </Link>
                  }
                />
              ) : (
                <ul className="divide-y divide-zinc-800/60">
                  {monitors.map((m) => (
                    <li key={m.id}>
                      <Link
                        to={`/monitors/${m.id}`}
                        className="flex items-center justify-between gap-3 px-5 py-3 transition hover:bg-zinc-800/40"
                      >
                        <div className="min-w-0">
                          <div className="truncate text-sm font-medium text-zinc-100">{m.name}</div>
                          <div className="truncate font-mono text-xs text-zinc-500">
                            {m.target_url}
                          </div>
                        </div>
                        <div className="flex shrink-0 flex-col items-end gap-1">
                          <StatusBadge status={m.last_status} isActive={m.is_active} />
                          <span className="text-[11px] text-zinc-500">
                            {formatRelativeTime(m.last_checked_at)}
                          </span>
                        </div>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card>
              <div className="flex items-center justify-between border-b border-zinc-800/80 px-5 py-3.5">
                <h2 className="text-sm font-semibold text-zinc-100">Recent Incidents</h2>
                <Link
                  to="/incidents"
                  className="inline-flex items-center gap-1 text-xs font-medium text-emerald-400 hover:text-emerald-300"
                >
                  View all <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
              {incidents.length === 0 ? (
                <EmptyState
                  title="All quiet"
                  description="No incidents have been triggered in this workspace yet."
                />
              ) : (
                <ul className="divide-y divide-zinc-800/60">
                  {incidents.map((inc) => (
                    <li key={inc.id}>
                      <Link
                        to={`/incidents/${inc.id}`}
                        className="flex items-center justify-between gap-3 px-5 py-3 transition hover:bg-zinc-800/40"
                      >
                        <div className="flex min-w-0 items-center gap-2.5">
                          <AlertTriangle className="h-4 w-4 shrink-0 text-rose-400" />
                          <div className="min-w-0">
                            <div className="truncate text-sm font-medium text-zinc-100">
                              {inc.title}
                            </div>
                            <div className="text-xs text-zinc-500">
                              Started {formatRelativeTime(inc.started_at)}
                            </div>
                          </div>
                        </div>
                        <IncidentStatusBadge status={inc.status} />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
