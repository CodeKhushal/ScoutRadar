import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { api, ApiError } from "../api/client";
import {
  Card,
  EmptyState,
  ErrorBanner,
  IncidentStatusBadge,
  LoadingState,
  PageHeader,
  Pagination,
  SeverityBadge,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { formatDateTime, formatDuration } from "../lib/format";
import type { Incident, IncidentStatus } from "../types/api";

export function IncidentsPage() {
  const { activeWorkspace } = useAuth();
  const [statusFilter, setStatusFilter] = useState<"ALL" | IncidentStatus>("ALL");
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 15;
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const workspaceId = activeWorkspace?.id ?? null;
  const load = useCallback(async () => {
    if (!workspaceId) return;
    setLoading(true);
    setError(null);
    try {
      const resp = await api.listIncidents({
        page,
        page_size: pageSize,
        status: statusFilter === "ALL" ? undefined : statusFilter,
      });
      setIncidents(resp.items);
      setTotal(resp.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load incidents.");
    } finally {
      setLoading(false);
    }
  }, [workspaceId, page, statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div>
      <PageHeader
        title="Incidents"
        description="Track active outages, acknowledge alerts, and inspect recovery timelines."
        actions={
          <div className="inline-flex rounded-lg border border-zinc-800 bg-zinc-900 p-0.5 text-xs">
            {(["ALL", "OPEN", "ACKNOWLEDGED", "RESOLVED"] as const).map((opt) => (
              <button
                key={opt}
                type="button"
                onClick={() => {
                  setPage(1);
                  setStatusFilter(opt);
                }}
                className={`rounded-md px-3 py-1.5 font-medium transition ${
                  statusFilter === opt
                    ? "bg-zinc-800 text-zinc-50"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                {opt === "ALL" ? "All" : opt.charAt(0) + opt.slice(1).toLowerCase()}
              </button>
            ))}
          </div>
        }
      />

      {error && (
        <div className="mb-4">
          <ErrorBanner message={error} onRetry={load} />
        </div>
      )}

      <Card>
        {loading ? (
          <LoadingState label="Loading incidents..." />
        ) : incidents.length === 0 ? (
          <EmptyState
            title="No incidents found"
            description={
              statusFilter === "ALL"
                ? "Everything is operating normally in this workspace."
                : `No ${statusFilter.toLowerCase()} incidents match this filter.`
            }
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-zinc-800/80 text-xs font-medium uppercase tracking-wider text-zinc-500">
                  <tr>
                    <th className="px-5 py-3">Incident</th>
                    <th className="px-4 py-3">Severity</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Started</th>
                    <th className="px-5 py-3 text-right">Duration</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800/60">
                  {incidents.map((inc) => (
                    <tr key={inc.id} className="transition hover:bg-zinc-800/30">
                      <td className="px-5 py-3.5">
                        <Link
                          to={`/incidents/${inc.id}`}
                          className="font-medium text-zinc-100 hover:text-emerald-400"
                        >
                          {inc.title}
                        </Link>
                        {inc.last_error_message && (
                          <div className="mt-0.5 max-w-md truncate text-xs text-zinc-500">
                            {inc.last_error_message}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3.5">
                        <SeverityBadge severity={inc.severity} />
                      </td>
                      <td className="px-4 py-3.5">
                        <IncidentStatusBadge status={inc.status} />
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-xs text-zinc-400">
                        {formatDateTime(inc.started_at)}
                      </td>
                      <td className="whitespace-nowrap px-5 py-3.5 text-right font-mono text-xs text-zinc-300 tabular-nums">
                        {formatDuration(inc.started_at, inc.resolved_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={pageSize} total={total} onPageChange={setPage} />
          </>
        )}
      </Card>
    </div>
  );
}
