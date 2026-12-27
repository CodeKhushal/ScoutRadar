import { useState, type FormEvent } from "react";

import { ApiError } from "../api/client";
import type { Monitor, MonitorCreatePayload } from "../types/api";
import { ErrorBanner, Modal } from "./ui";

interface MonitorFormModalProps {
  monitor?: Monitor | null;
  onClose: () => void;
  onSave: (payload: MonitorCreatePayload) => Promise<void>;
}

export function MonitorFormModal({ monitor, onClose, onSave }: MonitorFormModalProps) {
  const isEdit = Boolean(monitor);
  const [name, setName] = useState(monitor?.name ?? "");
  const [description, setDescription] = useState(monitor?.description ?? "");
  const [targetUrl, setTargetUrl] = useState(monitor?.target_url ?? "");
  const [interval, setIntervalValue] = useState(String(monitor?.check_interval_seconds ?? 60));
  const [timeout, setTimeoutValue] = useState(String(monitor?.timeout_seconds ?? 10));
  const [statusCodes, setStatusCodes] = useState(
    (monitor?.expected_status_codes ?? [200]).join(", "),
  );
  const [failureThreshold, setFailureThreshold] = useState(String(monitor?.failure_threshold ?? 3));
  const [recoveryThreshold, setRecoveryThreshold] = useState(
    String(monitor?.recovery_threshold ?? 2),
  );
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    const parsedCodes = statusCodes
      .split(",")
      .map((s) => Number(s.trim()))
      .filter((n) => Number.isInteger(n) && n >= 100 && n <= 599);

    if (!name.trim()) {
      setError("Monitor name is required.");
      return;
    }
    if (!targetUrl.trim()) {
      setError("Target URL is required.");
      return;
    }
    if (parsedCodes.length === 0) {
      setError("Provide at least one valid HTTP status code (100–599).");
      return;
    }

    setSubmitting(true);
    try {
      await onSave({
        name: name.trim(),
        description: description.trim() || null,
        target_url: targetUrl.trim(),
        http_method: "GET",
        check_interval_seconds: Number(interval),
        timeout_seconds: Number(timeout),
        expected_status_codes: Array.from(new Set(parsedCodes)).sort((a, b) => a - b),
        failure_threshold: Number(failureThreshold),
        recovery_threshold: Number(recoveryThreshold),
      });
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save monitor.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      title={isEdit ? "Edit monitor" : "Add monitor"}
      description="ScoutRadar sends periodic HTTP/HTTPS GET health checks from the background worker."
      onClose={onClose}
    >
      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        {error && <ErrorBanner message={error} />}

        <div>
          <label htmlFor="mon-name" className="mb-1 block text-xs font-medium text-zinc-300">
            Name
          </label>
          <input
            id="mon-name"
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Payment API"
            className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm text-zinc-100 placeholder:text-zinc-600 outline-none focus:border-emerald-500/60"
          />
        </div>

        <div>
          <label htmlFor="mon-url" className="mb-1 block text-xs font-medium text-zinc-300">
            Target URL
          </label>
          <input
            id="mon-url"
            type="url"
            required
            value={targetUrl}
            onChange={(e) => setTargetUrl(e.target.value)}
            placeholder="https://api.example.com/health"
            className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 font-mono text-xs text-zinc-100 placeholder:text-zinc-600 outline-none focus:border-emerald-500/60"
          />
        </div>

        <div>
          <label htmlFor="mon-desc" className="mb-1 block text-xs font-medium text-zinc-300">
            Description <span className="text-zinc-500">(optional)</span>
          </label>
          <input
            id="mon-desc"
            type="text"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Production checkout health endpoint"
            className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm text-zinc-100 placeholder:text-zinc-600 outline-none focus:border-emerald-500/60"
          />
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="mon-interval" className="mb-1 block text-xs font-medium text-zinc-300">
              Interval (seconds)
            </label>
            <input
              id="mon-interval"
              type="number"
              min={30}
              max={3600}
              value={interval}
              onChange={(e) => setIntervalValue(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm text-zinc-100 tabular-nums outline-none focus:border-emerald-500/60"
            />
          </div>
          <div>
            <label htmlFor="mon-timeout" className="mb-1 block text-xs font-medium text-zinc-300">
              Timeout (seconds)
            </label>
            <input
              id="mon-timeout"
              type="number"
              min={1}
              max={30}
              value={timeout}
              onChange={(e) => setTimeoutValue(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm text-zinc-100 tabular-nums outline-none focus:border-emerald-500/60"
            />
          </div>
        </div>

        <div>
          <label htmlFor="mon-codes" className="mb-1 block text-xs font-medium text-zinc-300">
            Expected status codes
          </label>
          <input
            id="mon-codes"
            type="text"
            value={statusCodes}
            onChange={(e) => setStatusCodes(e.target.value)}
            placeholder="200, 204"
            className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 font-mono text-xs text-zinc-100 outline-none focus:border-emerald-500/60"
          />
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="mon-fail-th" className="mb-1 block text-xs font-medium text-zinc-300">
              Failure threshold
            </label>
            <input
              id="mon-fail-th"
              type="number"
              min={1}
              max={20}
              value={failureThreshold}
              onChange={(e) => setFailureThreshold(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm text-zinc-100 tabular-nums outline-none focus:border-emerald-500/60"
            />
          </div>
          <div>
            <label htmlFor="mon-rec-th" className="mb-1 block text-xs font-medium text-zinc-300">
              Recovery threshold
            </label>
            <input
              id="mon-rec-th"
              type="number"
              min={1}
              max={20}
              value={recoveryThreshold}
              onChange={(e) => setRecoveryThreshold(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm text-zinc-100 tabular-nums outline-none focus:border-emerald-500/60"
            />
          </div>
        </div>

        <div className="flex items-center justify-end gap-2 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-zinc-800 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-300 hover:bg-zinc-800"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-zinc-950 hover:bg-emerald-400 disabled:opacity-50"
          >
            {submitting ? "Saving..." : isEdit ? "Save changes" : "Create monitor"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
