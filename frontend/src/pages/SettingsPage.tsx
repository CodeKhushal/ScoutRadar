import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";

import { api, ApiError } from "../api/client";
import { Card, ErrorBanner, PageHeader } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export function SettingsPage() {
  const { user, workspaces, activeWorkspace, refreshWorkspaces, selectWorkspace } = useAuth();
  const [newName, setNewName] = useState("");
  const [newSlug, setNewSlug] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const handleCreateWorkspace = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (!newName.trim()) {
      setError("Workspace name is required.");
      return;
    }
    setCreating(true);
    try {
      const ws = await api.createWorkspace({
        name: newName.trim(),
        slug: newSlug.trim() || undefined,
      });
      await refreshWorkspaces();
      selectWorkspace(ws.id);
      setNewName("");
      setNewSlug("");
      setSuccess(`Created and switched to "${ws.name}".`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create workspace.");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Manage your profile and workspaces."
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-zinc-100">Profile</h2>
          <dl className="mt-4 space-y-3 text-sm">
            <div>
              <dt className="text-xs text-zinc-500">Name</dt>
              <dd className="mt-0.5 text-zinc-100">{user?.name}</dd>
            </div>
            <div>
              <dt className="text-xs text-zinc-500">Email</dt>
              <dd className="mt-0.5 flex flex-wrap items-center gap-2 text-zinc-100">
                <span>{user?.email}</span>
                {user?.email_verified ? (
                  <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-medium text-emerald-300">
                    Verified
                  </span>
                ) : (
                  <Link
                    to={`/verify-email?email=${encodeURIComponent(user?.email ?? "")}`}
                    className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[10px] font-medium text-amber-300 hover:bg-amber-500/20"
                  >
                    Unverified — Verify
                  </Link>
                )}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-zinc-500">Active Workspace</dt>
              <dd className="mt-0.5 text-zinc-100">
                {activeWorkspace?.name}{" "}
                <span className="font-mono text-xs text-zinc-500">({activeWorkspace?.slug})</span>
              </dd>
            </div>
          </dl>
        </Card>

        <Card className="p-5">
          <h2 className="text-sm font-semibold text-zinc-100">Create Workspace</h2>
          <p className="mt-1 text-xs text-zinc-400">
            Isolate monitors, incidents, and notifications per team or project.
          </p>

          <form onSubmit={handleCreateWorkspace} className="mt-4 space-y-3" noValidate>
            {error && <ErrorBanner message={error} />}
            {success && (
              <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">
                {success}
              </div>
            )}
            <div>
              <label htmlFor="ws-name" className="mb-1 block text-xs font-medium text-zinc-300">
                Workspace name
              </label>
              <input
                id="ws-name"
                type="text"
                required
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="Production APIs"
                className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm text-zinc-100 placeholder:text-zinc-600 outline-none focus:border-emerald-500/60"
              />
            </div>
            <div>
              <label htmlFor="ws-slug" className="mb-1 block text-xs font-medium text-zinc-300">
                Slug <span className="text-zinc-500">(optional)</span>
              </label>
              <input
                id="ws-slug"
                type="text"
                value={newSlug}
                onChange={(e) => setNewSlug(e.target.value)}
                placeholder="production-apis"
                className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 font-mono text-xs text-zinc-100 placeholder:text-zinc-600 outline-none focus:border-emerald-500/60"
              />
            </div>
            <button
              type="submit"
              disabled={creating}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-zinc-950 hover:bg-emerald-400 disabled:opacity-50"
            >
              <Plus className="h-3.5 w-3.5" /> {creating ? "Creating..." : "Create workspace"}
            </button>
          </form>
        </Card>
      </div>

      <Card className="p-5">
        <h2 className="mb-3 text-sm font-semibold text-zinc-100">Your Workspaces</h2>
        <ul className="divide-y divide-zinc-800/60">
          {workspaces.map((ws) => (
            <li key={ws.id} className="flex items-center justify-between py-2.5 text-sm">
              <div>
                <div className="font-medium text-zinc-100">{ws.name}</div>
                <div className="font-mono text-xs text-zinc-500">{ws.slug}</div>
              </div>
              <div className="flex items-center gap-2">
                <span className="rounded border border-zinc-800 bg-zinc-900 px-2 py-0.5 text-[11px] font-medium text-zinc-300">
                  {ws.role ?? "MEMBER"}
                </span>
                {activeWorkspace?.id !== ws.id && (
                  <button
                    type="button"
                    onClick={() => selectWorkspace(ws.id)}
                    className="rounded-md border border-zinc-800 px-2.5 py-1 text-xs text-zinc-300 hover:bg-zinc-800"
                  >
                    Switch
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
