import { useCallback, useEffect, useState, type FormEvent } from "react";
import { BookOpen, CheckCircle2, HelpCircle, Loader2, Sparkles, Wrench } from "lucide-react";

import { api, ApiError } from "../api/client";
import { formatDateTime } from "../lib/format";
import type { AIInvestigation, AIProviderInfo } from "../types/api";
import { Card, ErrorBanner } from "./ui";

export function AIInvestigationPanel({ incidentId }: { incidentId: string }) {
  const [providers, setProviders] = useState<AIProviderInfo[]>([]);
  const [embeddingProvider, setEmbeddingProvider] = useState("local");
  const [selectedProvider, setSelectedProvider] = useState("mock");
  const [modelOverride, setModelOverride] = useState("");
  const [question, setQuestion] = useState("");

  const [history, setHistory] = useState<AIInvestigation[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [provRes, invList] = await Promise.all([
        api.listAIProviders(),
        api.listInvestigations(incidentId),
      ]);
      setProviders(provRes.providers);
      setEmbeddingProvider(provRes.embedding_provider);
      setSelectedProvider(provRes.default_provider || provRes.providers[0]?.name || "mock");
      setHistory(invList);
      setSelectedId(invList[0]?.id ?? null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load AI assistant.");
    } finally {
      setLoading(false);
    }
  }, [incidentId]);

  useEffect(() => {
    void load();
  }, [load]);

  const active = history.find((item) => item.id === selectedId) ?? history[0] ?? null;
  const activeProviderMeta = providers.find((p) => p.name === selectedProvider);

  const handleRun = async (e: FormEvent) => {
    e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const inv = await api.runInvestigation(incidentId, {
        provider: selectedProvider,
        model: modelOverride.trim() || null,
        question: question.trim() || null,
        top_k: 4,
      });
      setHistory((prev) => [inv, ...prev]);
      setSelectedId(inv.id);
      setQuestion("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "AI investigation failed.");
    } finally {
      setRunning(false);
    }
  };

  return (
    <Card className="p-5">
      <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-emerald-400" />
          <h2 className="text-sm font-semibold text-zinc-100">AI Incident Investigation</h2>
          <span className="rounded border border-zinc-700 bg-zinc-900 px-1.5 py-0.5 font-mono text-[10px] text-zinc-400">
            RAG: {embeddingProvider}
          </span>
        </div>
        {history.length > 1 && (
          <select
            aria-label="Previous investigations"
            value={active?.id ?? ""}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded-md border border-zinc-800 bg-zinc-900 px-2 py-1 text-xs text-zinc-300 outline-none focus:border-emerald-500/60"
          >
            {history.map((item) => (
              <option key={item.id} value={item.id}>
                {item.provider} ({item.model}) · {formatDateTime(item.created_at)}
              </option>
            ))}
          </select>
        )}
      </div>

      {error && (
        <div className="mb-4">
          <ErrorBanner message={error} onRetry={load} />
        </div>
      )}

      {/* Multi-LLM controls */}
      <form onSubmit={handleRun} className="space-y-3 border-b border-zinc-800/80 pb-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label
              htmlFor="ai-provider"
              className="mb-1 block text-[11px] font-medium text-zinc-400"
            >
              LLM Provider
            </label>
            <select
              id="ai-provider"
              value={selectedProvider}
              onChange={(e) => {
                setSelectedProvider(e.target.value);
                setModelOverride("");
              }}
              className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-xs text-zinc-100 outline-none focus:border-emerald-500/60"
            >
              {providers.map((p) => (
                <option key={p.name} value={p.name}>
                  {p.label} {p.configured ? "" : "(not configured)"}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="ai-model" className="mb-1 block text-[11px] font-medium text-zinc-400">
              Model <span className="text-zinc-500">(optional override)</span>
            </label>
            <input
              id="ai-model"
              type="text"
              value={modelOverride}
              onChange={(e) => setModelOverride(e.target.value)}
              placeholder={activeProviderMeta?.default_model ?? "Default model"}
              className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 font-mono text-xs text-zinc-100 placeholder:text-zinc-500 outline-none focus:border-emerald-500/60"
            />
          </div>
        </div>

        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            type="text"
            aria-label="Investigation question"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Optional question (e.g., Did latency spike before errors started?)"
            className="flex-1 rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-zinc-100 placeholder:text-zinc-500 outline-none focus:border-emerald-500/60"
          />
          <button
            type="submit"
            disabled={running || loading}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-400 disabled:opacity-50"
          >
            {running ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" /> Investigating...
              </>
            ) : (
              <>
                <Sparkles className="h-3.5 w-3.5" /> Investigate
              </>
            )}
          </button>
        </div>
      </form>

      {/* Output */}
      {loading ? (
        <div className="py-8 text-center text-xs text-zinc-500">Loading investigation history...</div>
      ) : !active ? (
        <p className="pt-4 text-xs leading-relaxed text-zinc-400">
          Run an investigation to summarize monitoring evidence, retrieve matching runbook chunks,
          and separate confirmed observations from unconfirmed hypotheses.
        </p>
      ) : active.status === "FAILED" ? (
        <div className="mt-4">
          <ErrorBanner
            message={`Investigation with ${active.provider} (${active.model}) failed: ${active.error_message || "Unknown provider error"}`}
          />
        </div>
      ) : (
        <div className="mt-4 space-y-4">
          <div className="flex flex-wrap items-center gap-2 text-[11px] text-zinc-400">
            <span className="rounded border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 font-mono text-emerald-300">
              {active.provider} · {active.model}
            </span>
            <span>{formatDateTime(active.created_at)}</span>
            {active.cited_evidence_refs.length > 0 && (
              <span className="text-zinc-500">
                Cited: {active.cited_evidence_refs.map((r) => `[${r}]`).join(" ")}
              </span>
            )}
          </div>

          <p className="text-sm leading-relaxed text-zinc-200">{active.summary}</p>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-3">
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-emerald-300">
                <CheckCircle2 className="h-3.5 w-3.5" /> Confirmed Observations
              </div>
              <ul className="list-disc space-y-1 pl-4 text-xs text-zinc-300">
                {active.confirmed_observations.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="rounded-lg border border-amber-500/20 bg-amber-500/5 p-3">
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-amber-300">
                <HelpCircle className="h-3.5 w-3.5" /> Hypotheses (Unconfirmed)
              </div>
              <ul className="list-disc space-y-1 pl-4 text-xs text-zinc-300">
                {active.hypotheses.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
          </div>

          {active.suggested_steps.length > 0 && (
            <div className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-3">
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-zinc-200">
                <Wrench className="h-3.5 w-3.5 text-emerald-400" /> Suggested Debugging Steps
              </div>
              <ol className="list-decimal space-y-1 pl-4 text-xs text-zinc-300">
                {active.suggested_steps.map((step, idx) => (
                  <li key={idx}>{step}</li>
                ))}
              </ol>
            </div>
          )}

          {active.missing_information.length > 0 && (
            <div className="rounded-lg border border-zinc-800/80 bg-zinc-950/60 p-3">
              <div className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-zinc-500">
                Missing Information
              </div>
              <ul className="list-disc space-y-0.5 pl-4 text-xs text-zinc-400">
                {active.missing_information.map((m, idx) => (
                  <li key={idx}>{m}</li>
                ))}
              </ul>
            </div>
          )}

          {active.evidence.length > 0 && (
            <div>
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-zinc-300">
                <BookOpen className="h-3.5 w-3.5 text-zinc-400" /> Supporting Evidence (
                {active.evidence.length})
              </div>
              <div className="space-y-1.5">
                {active.evidence.map((ev) => {
                  const isCited = active.cited_evidence_refs.includes(ev.ref_id);
                  return (
                    <div
                      key={ev.id}
                      className={`rounded-md border px-3 py-2 text-xs ${
                        isCited
                          ? "border-emerald-500/30 bg-emerald-500/5"
                          : "border-zinc-800 bg-zinc-900/40"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono font-semibold text-zinc-200">
                          [{ev.ref_id}] {ev.title}
                        </span>
                        <span className="text-[10px] uppercase text-zinc-500">
                          {ev.evidence_type.replace("_", " ")}
                          {ev.relevance_score !== null ? ` · score ${ev.relevance_score}` : ""}
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-2 font-mono text-[11px] text-zinc-400">
                        {ev.excerpt}
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      )}
    </Card>
  );
}
