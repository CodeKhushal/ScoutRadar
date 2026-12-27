import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Check } from "lucide-react";

import { api, ApiError } from "../api/client";
import {
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  PageHeader,
  Pagination,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { formatDateTime } from "../lib/format";
import type { NotificationItem } from "../types/api";

export function NotificationsPage() {
  const { activeWorkspace, refreshUnreadCount } = useAuth();
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 20;
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const workspaceId = activeWorkspace?.id ?? null;
  const load = useCallback(async () => {
    if (!workspaceId) return;
    setLoading(true);
    setError(null);
    try {
      const resp = await api.listNotifications({
        page,
        page_size: pageSize,
        unread_only: unreadOnly,
      });
      setItems(resp.items);
      setTotal(resp.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load notifications.");
    } finally {
      setLoading(false);
    }
  }, [workspaceId, page, unreadOnly]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleMarkRead = async (notification: NotificationItem) => {
    try {
      await api.markNotificationRead(notification.id);
      await Promise.all([load(), refreshUnreadCount()]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to mark notification as read.");
    }
  };

  return (
    <div>
      <PageHeader
        title="Notifications"
        description="In-app incident alerts for this workspace."
        actions={
          <div className="inline-flex rounded-lg border border-zinc-800 bg-zinc-900 p-0.5 text-xs">
            <button
              type="button"
              onClick={() => {
                setPage(1);
                setUnreadOnly(false);
              }}
              className={`rounded-md px-3 py-1.5 font-medium transition ${
                !unreadOnly ? "bg-zinc-800 text-zinc-50" : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              All
            </button>
            <button
              type="button"
              onClick={() => {
                setPage(1);
                setUnreadOnly(true);
              }}
              className={`rounded-md px-3 py-1.5 font-medium transition ${
                unreadOnly ? "bg-zinc-800 text-zinc-50" : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              Unread
            </button>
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
          <LoadingState label="Loading notifications..." />
        ) : items.length === 0 ? (
          <EmptyState
            title={unreadOnly ? "No unread notifications" : "No notifications yet"}
            description="Alerts appear here automatically when incidents open or resolve."
          />
        ) : (
          <>
            <ul className="divide-y divide-zinc-800/60">
              {items.map((n) => (
                <li
                  key={n.id}
                  className={`flex flex-col gap-2 px-5 py-4 sm:flex-row sm:items-center sm:justify-between ${
                    n.read_at ? "opacity-65" : "bg-zinc-900/40"
                  }`}
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      {!n.read_at && (
                        <span className="h-2 w-2 rounded-full bg-emerald-400" aria-label="Unread" />
                      )}
                      <span
                        className={`rounded border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
                          n.event_type === "INCIDENT_OPENED"
                            ? "border-rose-500/30 bg-rose-500/10 text-rose-300"
                            : "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                        }`}
                      >
                        {n.event_type === "INCIDENT_OPENED" ? "Opened" : "Resolved"}
                      </span>
                      <span className="text-xs text-zinc-500">{formatDateTime(n.created_at)}</span>
                    </div>
                    <p className="mt-1.5 text-sm text-zinc-200">{n.message}</p>
                    {n.incident_id && (
                      <Link
                        to={`/incidents/${n.incident_id}`}
                        className="mt-1 inline-block text-xs font-medium text-emerald-400 hover:text-emerald-300"
                      >
                        View incident →
                      </Link>
                    )}
                  </div>

                  {!n.read_at && (
                    <button
                      type="button"
                      onClick={() => handleMarkRead(n)}
                      className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-800"
                    >
                      <Check className="h-3.5 w-3.5" /> Mark read
                    </button>
                  )}
                </li>
              ))}
            </ul>
            <Pagination page={page} pageSize={pageSize} total={total} onPageChange={setPage} />
          </>
        )}
      </Card>
    </div>
  );
}
