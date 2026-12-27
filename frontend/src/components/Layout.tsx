import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Bell,
  BookOpen,
  LayoutDashboard,
  LogOut,
  MailWarning,
  Menu,
  Radar,
  Settings,
  X,
} from "lucide-react";

import { useAuth } from "../context/AuthContext";

const navItems = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/monitors", label: "Monitors", icon: Activity, end: false },
  { to: "/incidents", label: "Incidents", icon: AlertTriangle, end: false },
  { to: "/runbooks", label: "Runbooks", icon: BookOpen, end: false },
  { to: "/notifications", label: "Notifications", icon: Bell, end: false },
  { to: "/settings", label: "Settings", icon: Settings, end: false },
];

export function Layout() {
  const { user, workspaces, activeWorkspace, unreadCount, selectWorkspace, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleWorkspaceChange = (workspaceId: string) => {
    selectWorkspace(workspaceId);
    // Refresh current view context cleanly by staying on route (pages depend on activeWorkspace.id).
  };

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  const sidebarContent = (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-2.5 border-b border-zinc-800/80 px-5 py-4">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
          <Radar className="h-4 w-4" />
        </div>
        <div>
          <div className="text-sm font-semibold tracking-tight text-zinc-50">ScoutRadar</div>
          <div className="text-[11px] text-zinc-500">API Observability</div>
        </div>
      </div>

      {/* Workspace selector */}
      <div className="border-b border-zinc-800/80 px-4 py-3">
        <label
          htmlFor="workspace-switcher"
          className="mb-1.5 block text-[10px] font-semibold uppercase tracking-wider text-zinc-500"
        >
          Workspace
        </label>
        <select
          id="workspace-switcher"
          value={activeWorkspace?.id ?? ""}
          onChange={(e) => handleWorkspaceChange(e.target.value)}
          className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-2 text-xs font-medium text-zinc-100 outline-none focus:border-emerald-500/60"
        >
          {workspaces.map((ws) => (
            <option key={ws.id} value={ws.id}>
              {ws.name}
            </option>
          ))}
        </select>
        {activeWorkspace?.role && (
          <div className="mt-1.5 text-[11px] text-zinc-500">
            Role: <span className="text-zinc-300">{activeWorkspace.role}</span>
          </div>
        )}
      </div>

      <nav className="flex-1 space-y-1 px-3 py-4" aria-label="Main navigation">
        {navItems.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition ${
                isActive
                  ? "bg-zinc-800/90 text-zinc-50"
                  : "text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200"
              }`
            }
          >
            <span className="flex items-center gap-2.5">
              <Icon className="h-4 w-4" />
              {label}
            </span>
            {to === "/notifications" && unreadCount > 0 && (
              <span className="rounded-full bg-rose-500/20 px-2 py-0.5 text-[11px] font-semibold text-rose-300 tabular-nums">
                {unreadCount}
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-zinc-800/80 p-4">
        <div className="mb-3 truncate">
          <div className="truncate text-sm font-medium text-zinc-100">{user?.name}</div>
          <div className="truncate text-xs text-zinc-500">{user?.email}</div>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-300 hover:bg-zinc-800 hover:text-zinc-100"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-zinc-950 text-zinc-100">
      {/* Desktop sidebar */}
      <aside className="hidden w-60 shrink-0 border-r border-zinc-800/80 bg-zinc-950 lg:block">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-50 w-64 border-r border-zinc-800 bg-zinc-950">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation"
              className="absolute right-3 top-3 rounded-md p-1 text-zinc-400 hover:bg-zinc-800"
            >
              <X className="h-4 w-4" />
            </button>
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-zinc-800/80 bg-zinc-950/90 px-4 py-3 backdrop-blur lg:hidden">
          <div className="flex items-center gap-2">
            <Radar className="h-5 w-5 text-emerald-400" />
            <span className="text-sm font-semibold">ScoutRadar</span>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation"
            className="rounded-md border border-zinc-800 p-1.5 text-zinc-300"
          >
            <Menu className="h-4 w-4" />
          </button>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {user && user.email_verified === false && (
            <div className="mb-5 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200">
              <div className="flex items-center gap-2">
                <MailWarning className="h-4 w-4 shrink-0 text-amber-400" />
                <span>Your email address ({user.email}) is not verified yet.</span>
              </div>
              <NavLink
                to={`/verify-email?email=${encodeURIComponent(user.email)}`}
                className="rounded-md border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 font-medium text-amber-100 hover:bg-amber-500/20"
              >
                Verify now
              </NavLink>
            </div>
          )}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
