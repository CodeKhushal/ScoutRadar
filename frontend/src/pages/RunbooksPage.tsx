import { useCallback, useEffect, useState, type FormEvent } from "react";
import { BookOpen, Pencil, Plus, Trash2 } from "lucide-react";

import { api, ApiError } from "../api/client";
import { Card, EmptyState, ErrorBanner, LoadingState, Modal, PageHeader } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { formatDateTime } from "../lib/format";
import type { Runbook } from "../types/api";

export function RunbooksPage() {
  const { activeWorkspace } = useAuth();
  const canManage = activeWorkspace?.role === "OWNER" || activeWorkspace?.role === "ADMIN";
  const workspaceId = activeWorkspace?.id ?? null;

  const [runbooks, setRunbooks] = useState<Runbook[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Runbook | null>(null);

  const [title, setTitle] = useState("");
  const [tagsText, setTagsText] = useState("");
  const [content, setContent] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    if (!workspaceId) return;
    setLoading(true);
    setError(null);
    try {
      const list = await api.listRunbooks();
      setRunbooks(list);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load runbooks.");
    } finally {
      setLoading(false);
    }
  }, [workspaceId]);

  useEffect(() => {
    void load();
  }, [load]);

  const openCreate = () => {
    setEditing(null);
    setTitle("");
    setTagsText("");
    setContent("");
    setModalOpen(true);
  };

  const openEdit = (rb: Runbook) => {
    setEditing(rb);
    setTitle(rb.title);
    setTagsText(rb.tags.join(", "));
    setContent(rb.content);
    setModalOpen(true);
  };

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !content.trim()) {
      setError("Title and content are required.");
      return;
    }
    setSaving(true);
    setError(null);
    const tags = tagsText
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);
    try {
      if (editing) {
        await api.updateRunbook(editing.id, {
          title: title.trim(),
          content: content.trim(),
          tags,
        });
      } else {
        await api.createRunbook({
          title: title.trim(),
          content: content.trim(),
          tags,
        });
      }
      setModalOpen(false);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save runbook.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (rb: Runbook) => {
    if (!window.confirm(`Delete runbook "${rb.title}"?`)) return;
    try {
      await api.deleteRunbook(rb.id);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete runbook.");
    }
  };

  return (
    <div>
      <PageHeader
        title="Runbooks"
        description="Store markdown troubleshooting guides indexed for AI RAG incident investigations."
        actions={
          canManage ? (
            <button
              type="button"
              onClick={openCreate}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-zinc-950 hover:bg-emerald-400"
            >
              <Plus className="h-3.5 w-3.5" /> Add runbook
            </button>
          ) : null
        }
      />

      {error && (
        <div className="mb-4">
          <ErrorBanner message={error} onRetry={load} />
        </div>
      )}

      <Card>
        {loading ? (
          <LoadingState label="Loading runbooks..." />
        ) : runbooks.length === 0 ? (
          <EmptyState
            title="No runbooks yet"
            description="Add operational guides so the AI assistant can cite service-specific recovery steps during incidents."
            action={
              canManage ? (
                <button
                  type="button"
                  onClick={openCreate}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-zinc-950 hover:bg-emerald-400"
                >
                  <Plus className="h-3.5 w-3.5" /> Add runbook
                </button>
              ) : undefined
            }
          />
        ) : (
          <ul className="divide-y divide-zinc-800/60">
            {runbooks.map((rb) => (
              <li
                key={rb.id}
                className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-start sm:justify-between"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <BookOpen className="h-4 w-4 shrink-0 text-emerald-400" />
                    <span className="text-sm font-semibold text-zinc-100">{rb.title}</span>
                    <span className="rounded border border-zinc-800 bg-zinc-900 px-2 py-0.5 text-[10px] text-zinc-400 tabular-nums">
                      {rb.chunk_count} chunk{rb.chunk_count === 1 ? "" : "s"}
                    </span>
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs text-zinc-400">{rb.content}</p>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    {rb.tags.map((tag) => (
                      <span
                        key={tag}
                        className="rounded border border-zinc-700 bg-zinc-900 px-1.5 py-0.5 font-mono text-[10px] text-zinc-300"
                      >
                        #{tag}
                      </span>
                    ))}
                    <span className="text-[11px] text-zinc-500">
                      Updated {formatDateTime(rb.updated_at)}
                    </span>
                  </div>
                </div>
                {canManage && (
                  <div className="flex shrink-0 items-center gap-1">
                    <button
                      type="button"
                      onClick={() => openEdit(rb)}
                      aria-label={`Edit ${rb.title}`}
                      className="rounded-md p-1.5 text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(rb)}
                      aria-label={`Delete ${rb.title}`}
                      className="rounded-md p-1.5 text-zinc-400 hover:bg-rose-500/15 hover:text-rose-300"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>

      {modalOpen && (
        <Modal
          title={editing ? "Edit runbook" : "Add runbook"}
          description="Content is automatically chunked and embedded for RAG retrieval."
          onClose={() => setModalOpen(false)}
        >
          <form onSubmit={handleSave} className="space-y-4">
            <div>
              <label htmlFor="rb-title" className="mb-1 block text-xs font-medium text-zinc-300">
                Title
              </label>
              <input
                id="rb-title"
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Payments API 503 Playbook"
                className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm text-zinc-100 outline-none focus:border-emerald-500/60"
              />
            </div>
            <div>
              <label htmlFor="rb-tags" className="mb-1 block text-xs font-medium text-zinc-300">
                Tags <span className="text-zinc-500">(comma separated)</span>
              </label>
              <input
                id="rb-tags"
                type="text"
                value={tagsText}
                onChange={(e) => setTagsText(e.target.value)}
                placeholder="payments, 503, database"
                className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 font-mono text-xs text-zinc-100 outline-none focus:border-emerald-500/60"
              />
            </div>
            <div>
              <label htmlFor="rb-content" className="mb-1 block text-xs font-medium text-zinc-300">
                Markdown Content
              </label>
              <textarea
                id="rb-content"
                required
                rows={8}
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="## Symptoms\nRepeated HTTP 503 errors...\n\n## Investigation Steps\n1. Check DB connection pool..."
                className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 font-mono text-xs text-zinc-100 outline-none focus:border-emerald-500/60"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded-lg border border-zinc-800 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-300 hover:bg-zinc-800"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-zinc-950 hover:bg-emerald-400 disabled:opacity-50"
              >
                {saving ? "Indexing..." : editing ? "Save runbook" : "Create runbook"}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}
