import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Pause, Pencil, Play, Plus, Search, Trash2 } from "lucide-react";

import { api, ApiError } from "../api/client";
import { MonitorFormModal } from "../components/MonitorFormModal";
import {
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  PageHeader,
  Pagination,
  StatusBadge,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { formatRelativeTime } from "../lib/format";
import type { Monitor, MonitorCreatePayload } from "../types/api";

export function MonitorsPage() {
  const { activeWorkspace } = useAuth();
  const canManage = activeWorkspace?.role === "OWNER" || activeWorkspace?.role === "ADMIN";

  const [monitors, setMonitors] = useState<Monitor[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 15;
  const [search, setSearch] = useState("");
  const [activeFilter, setActiveFilter] = useState<"all" | "active" | "paused">("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingMonitor, setEditingMonitor] = useState<Monitor | null>(null);

  const workspaceId = activeWorkspace?.id ?? null;
  const load = useCallback(async () => {
    if (!workspaceId) return;
    setLoading(true);
    setError(null);
    try {
      const resp = await api.listMonitors({
        page,
        page_size: pageSize,
        search: search.trim() || undefined,
        is_active: activeFilter === "all" ? undefined : activeFilter === "active",
      });
      setMonitors(resp.items);
      setTotal(resp.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load monitors.");
    } finally {
      setLoading(false);
    }
  }, [workspaceId, page, search, activeFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSave = async (payload: MonitorCreatePayload) => {
    if (editingMonitor) {
      await api.updateMonitor(editingMonitor.id, payload);
    } else {
      await api.createMonitor(payload);
    }
    setEditingMonitor(null);
    await load();
  };

  const handleTogglePause = async (monitor: Monitor) => {
    try {
      if (monitor.is_active) {
        await api.pauseMonitor(monitor.id);
      } else {
        await api.resumeMonitor(monitor.id);
      }
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Action failed.");
    }
  };

  const handleDelete = async (monitor: Monitor) => {
    if (!window.confirm(`Delete "${monitor.name}" and its check history?`)) return;
    try {
      await api.deleteMonitor(monitor.id);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete monitor.");
    }
  };

  return (
    <div>
      <PageHeader
        title="Monitors"
        description="Manage HTTP/HTTPS endpoints, intervals, and alert thresholds."
        actions={
          canManage ? (
            <button
              type="button"
              onClick={() => {
                setEditingMonitor(null);
                setModalOpen(true);
              }}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-zinc-950 hover:bg-emerald-400"
            >
              <Plus className="h-3.5 w-3.5" /> Add monitor
            </button>
          ) : null
        }
      />

      {/* Filters */}
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative w-full max-w-xs">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
          <input
            type="search"
            placeholder="Search by name or URL..."
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            className="w-full rounded-lg border border-zinc-800 bg-zinc-900 py-2 pl-9 pr-3 text-sm text-zinc-100 placeholder:text-zinc-500 outline-none focus:border-emerald-500/60"
          />
        </div>
        <div className="inline-flex rounded-lg border border-zinc-800 bg-zinc-900 p-0.5 text-xs">
          {(["all", "active", "paused"] as const).map((opt) => (
            <button
              key={opt}
              type="button"
              onClick={() => {
                setPage(1);
                setActiveFilter(opt);
              }}
              className={`rounded-md px-3 py-1.5 font-medium capitalize transition ${
                activeFilter === opt
                  ? "bg-zinc-800 text-zinc-50"
                  : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              {opt}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="mb-4">
          <ErrorBanner message={error} onRetry={load} />
        </div>
      )}

      <Card>
        {loading ? (
          <LoadingState label="Loading monitors..." />
        ) : monitors.length === 0 ? (
          <EmptyState
            title="No monitors found"
            description="Register an API endpoint so ScoutRadar can begin scheduled health checks."
            action={
              canManage ? (
                <button
                  type="button"
                  onClick={() => {
                    setEditingMonitor(null);
                    setModalOpen(true);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-zinc-950 hover:bg-emerald-400"
                >
                  <Plus className="h-3.5 w-3.5" /> Add monitor
                </button>
              ) : undefined
            }
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-zinc-800/80 text-xs font-medium uppercase tracking-wider text-zinc-500">
                  <tr>
                    <th className="px-5 py-3">Monitor</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Interval</th>
                    <th className="px-4 py-3">Thresholds</th>
                    <th className="px-4 py-3">Last Checked</th>
                    {canManage && <th className="px-5 py-3 text-right">Actions</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800/60">
                  {monitors.map((m) => (
                    <tr key={m.id} className="transition hover:bg-zinc-800/30">
                      <td className="px-5 py-3.5">
                        <Link
                          to={`/monitors/${m.id}`}
                          className="font-medium text-zinc-100 hover:text-emerald-400"
                        >
                          {m.name}
                        </Link>
                        <div className="mt-0.5 max-w-xs truncate font-mono text-xs text-zinc-500">
                          {m.target_url}
                        </div>
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge status={m.last_status} isActive={m.is_active} />
                      </td>
                      <td className="px-4 py-3.5 text-xs text-zinc-300 tabular-nums">
                        {m.check_interval_seconds}s
                      </td>
                      <td className="px-4 py-3.5 text-xs text-zinc-400 tabular-nums">
                        {m.failure_threshold} fail / {m.recovery_threshold} ok
                      </td>
                      <td className="px-4 py-3.5 text-xs text-zinc-400">
                        {formatRelativeTime(m.last_checked_at)}
                      </td>
                      {canManage && (
                        <td className="px-5 py-3.5">
                          <div className="flex items-center justify-end gap-1">
                            <button
                              type="button"
                              onClick={() => handleTogglePause(m)}
                              title={m.is_active ? "Pause monitor" : "Resume monitor"}
                              aria-label={m.is_active ? `Pause ${m.name}` : `Resume ${m.name}`}
                              className="rounded-md p-1.5 text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100"
                            >
                              {m.is_active ? (
                                <Pause className="h-3.5 w-3.5" />
                              ) : (
                                <Play className="h-3.5 w-3.5" />
                              )}
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setEditingMonitor(m);
                                setModalOpen(true);
                              }}
                              title="Edit monitor"
                              aria-label={`Edit ${m.name}`}
                              className="rounded-md p-1.5 text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100"
                            >
                              <Pencil className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDelete(m)}
                              title="Delete monitor"
                              aria-label={`Delete ${m.name}`}
                              className="rounded-md p-1.5 text-zinc-400 hover:bg-rose-500/15 hover:text-rose-300"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={pageSize} total={total} onPageChange={setPage} />
          </>
        )}
      </Card>

      {modalOpen && (
        <MonitorFormModal
          monitor={editingMonitor}
          onClose={() => {
            setModalOpen(false);
            setEditingMonitor(null);
          }}
          onSave={handleSave}
        />
      )}
    </div>
  );
}
