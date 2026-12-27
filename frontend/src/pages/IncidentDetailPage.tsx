import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Clock, Eye } from "lucide-react";

import { api, ApiError } from "../api/client";
import { AIInvestigationPanel } from "../components/AIInvestigationPanel";
import {
  Card,
  ErrorBanner,
  IncidentStatusBadge,
  LoadingState,
  SeverityBadge,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { formatDateTime, formatDuration } from "../lib/format";
import type { IncidentDetail, Monitor } from "../types/api";

export function IncidentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { activeWorkspace, refreshUnreadCount } = useAuth();
  const [incident, setIncident] = useState<IncidentDetail | null>(null);
  const [monitor, setMonitor] = useState<Monitor | null>(null);
  const [loading, setLoading] = useState(true);
  const [acting, setActing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const workspaceId = activeWorkspace?.id ?? null;
  const load = useCallback(async () => {
    if (!id || !workspaceId) return;
    setLoading(true);
    setError(null);
    try {
      const inc = await api.getIncident(id);
      setIncident(inc);
      try {
        const mon = await api.getMonitor(inc.monitor_id);
        setMonitor(mon);
      } catch {
        setMonitor(null);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load incident.");
    } finally {
      setLoading(false);
    }
  }, [id, workspaceId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleAcknowledge = async () => {
    if (!incident) return;
    setActing(true);
    setError(null);
    try {
      const updated = await api.acknowledgeIncident(incident.id);
      setIncident(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to acknowledge incident.");
    } finally {
      setActing(false);
    }
  };

  const handleResolve = async () => {
    if (!incident) return;
    setActing(true);
    setError(null);
    try {
      const updated = await api.resolveIncident(incident.id);
      setIncident(updated);
      await refreshUnreadCount();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to resolve incident.");
    } finally {
      setActing(false);
    }
  };

  if (loading && !incident) return <LoadingState label="Loading incident timeline..." />;
  if (error && !incident) {
    return (
      <div className="space-y-4">
        <Link to="/incidents" className="inline-flex items-center gap-1.5 text-sm text-zinc-400 hover:text-zinc-200">
          <ArrowLeft className="h-4 w-4" /> Back to incidents
        </Link>
        <ErrorBanner message={error} onRetry={load} />
      </div>
    );
  }
  if (!incident) return null;

  return (
    <div className="space-y-6">
      <div>
        <Link
          to="/incidents"
          className="mb-3 inline-flex items-center gap-1.5 text-xs font-medium text-zinc-400 hover:text-zinc-200"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back to incidents
        </Link>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <SeverityBadge severity={incident.severity} />
              <IncidentStatusBadge status={incident.status} />
            </div>
            <h1 className="mt-2 text-xl font-semibold tracking-tight text-zinc-50">
              {incident.title}
            </h1>
            {incident.description && (
              <p className="mt-1 text-sm text-zinc-400">{incident.description}</p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {incident.status === "OPEN" && (
              <button
                type="button"
                disabled={acting}
                onClick={handleAcknowledge}
                className="inline-flex items-center gap-1.5 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3.5 py-2 text-xs font-medium text-amber-200 hover:bg-amber-500/20 disabled:opacity-50"
              >
                <Eye className="h-3.5 w-3.5" /> Acknowledge
              </button>
            )}
            {incident.status !== "RESOLVED" && (
              <button
                type="button"
                disabled={acting}
                onClick={handleResolve}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-zinc-950 hover:bg-emerald-400 disabled:opacity-50"
              >
                <CheckCircle2 className="h-3.5 w-3.5" /> Resolve
              </button>
            )}
          </div>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Card className="p-4">
          <div className="text-xs text-zinc-500">Affected Monitor</div>
          {monitor ? (
            <Link
              to={`/monitors/${monitor.id}`}
              className="mt-1 block text-sm font-medium text-emerald-400 hover:text-emerald-300"
            >
              {monitor.name}
            </Link>
          ) : (
            <div className="mt-1 font-mono text-xs text-zinc-400">{incident.monitor_id}</div>
          )}
          {monitor && (
            <div className="mt-0.5 truncate font-mono text-xs text-zinc-500">
              {monitor.target_url}
            </div>
          )}
        </Card>

        <Card className="p-4">
          <div className="text-xs text-zinc-500">Duration</div>
          <div className="mt-1 flex items-center gap-1.5 text-sm font-semibold text-zinc-100 tabular-nums">
            <Clock className="h-4 w-4 text-zinc-500" />
            {formatDuration(incident.started_at, incident.resolved_at)}
          </div>
          <div className="mt-0.5 text-xs text-zinc-500">
            Started {formatDateTime(incident.started_at)}
          </div>
        </Card>

        <Card className="p-4">
          <div className="text-xs text-zinc-500">Latest Error</div>
          <div className="mt-1 text-sm font-medium text-rose-300">
            {incident.last_error_type ?? "—"}
          </div>
          <div className="mt-0.5 truncate text-xs text-zinc-400">
            {incident.last_error_message ?? "No additional diagnostic message."}
          </div>
        </Card>
      </div>

      <div className="space-y-4">
        {/* Chronological Timeline */}
        <Card className="p-5">
          <h2 className="mb-4 text-sm font-semibold text-zinc-100">Incident Timeline</h2>
          {incident.events.length === 0 ? (
            <p className="text-sm text-zinc-500">No events recorded.</p>
          ) : (
            <ol className="relative ml-2 space-y-5 border-l border-zinc-800 pl-5">
              {incident.events.map((ev) => (
                <li key={ev.id} className="relative">
                  <span className="absolute -left-[25px] top-1 h-2.5 w-2.5 rounded-full border-2 border-zinc-950 bg-emerald-400" />
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold text-zinc-200">
                      {ev.event_type}
                    </span>
                    <span className="text-xs text-zinc-500">{formatDateTime(ev.created_at)}</span>
                  </div>
                  <p className="mt-1 text-sm text-zinc-400">{ev.description}</p>
                </li>
              ))}
            </ol>
          )}
        </Card>

        {/* Multi-LLM Evidence-Cited AI Investigation */}
        <AIInvestigationPanel incidentId={incident.id} />
      </div>
    </div>
  );
}
