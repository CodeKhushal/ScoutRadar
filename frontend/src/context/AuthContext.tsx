import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

import { api, TOKEN_STORAGE_KEY, WORKSPACE_STORAGE_KEY } from "../api/client";
import type { User, Workspace } from "../types/api";

interface AuthContextValue {
  user: User | null;
  workspaces: Workspace[];
  activeWorkspace: Workspace | null;
  isLoading: boolean;
  unreadCount: number;
  login: (email: string, password: string) => Promise<void>;
  loginWithToken: (token: string) => Promise<void>;
  verifyEmail: (email: string, code: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  logout: () => void;
  selectWorkspace: (workspaceId: string) => void;
  refreshWorkspaces: () => Promise<Workspace[]>;
  refreshUnreadCount: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState<string | null>(() =>
    localStorage.getItem(WORKSPACE_STORAGE_KEY),
  );
  const [isLoading, setIsLoading] = useState(true);
  const [unreadCount, setUnreadCount] = useState(0);

  const activeWorkspace =
    workspaces.find((ws) => ws.id === activeWorkspaceId) ?? workspaces[0] ?? null;

  const persistWorkspace = useCallback((id: string | null) => {
    setActiveWorkspaceId(id);
    if (id) {
      localStorage.setItem(WORKSPACE_STORAGE_KEY, id);
    } else {
      localStorage.removeItem(WORKSPACE_STORAGE_KEY);
    }
  }, []);

  const refreshUnreadCount = useCallback(async () => {
    if (!localStorage.getItem(TOKEN_STORAGE_KEY) || !localStorage.getItem(WORKSPACE_STORAGE_KEY)) {
      setUnreadCount(0);
      return;
    }
    try {
      const resp = await api.listNotifications({ page: 1, page_size: 1, unread_only: true });
      setUnreadCount(resp.total);
    } catch {
      // Non-critical badge refresh failure
    }
  }, []);

  const refreshWorkspaces = useCallback(async () => {
    const list = await api.listWorkspaces();
    setWorkspaces(list);
    const stored = localStorage.getItem(WORKSPACE_STORAGE_KEY);
    if (!stored || !list.some((ws) => ws.id === stored)) {
      persistWorkspace(list[0]?.id ?? null);
    }
    return list;
  }, [persistWorkspace]);

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    localStorage.removeItem(WORKSPACE_STORAGE_KEY);
    setUser(null);
    setWorkspaces([]);
    setActiveWorkspaceId(null);
    setUnreadCount(0);
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function bootstrap() {
      const token = localStorage.getItem(TOKEN_STORAGE_KEY);
      if (!token) {
        if (!cancelled) setIsLoading(false);
        return;
      }
      try {
        const [me, wsList] = await Promise.all([api.me(), api.listWorkspaces()]);
        if (cancelled) return;
        setUser(me);
        setWorkspaces(wsList);
        const stored = localStorage.getItem(WORKSPACE_STORAGE_KEY);
        const chosen = wsList.find((w) => w.id === stored)?.id ?? wsList[0]?.id ?? null;
        persistWorkspace(chosen);
      } catch {
        if (!cancelled) logout();
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }
    void bootstrap();
    return () => {
      cancelled = true;
    };
  }, [logout, persistWorkspace]);

  useEffect(() => {
    if (user && activeWorkspace) {
      void refreshUnreadCount();
    }
  }, [user, activeWorkspace, refreshUnreadCount]);

  const login = useCallback(
    async (email: string, password: string) => {
      const data = await api.login({ email, password });
      localStorage.setItem(TOKEN_STORAGE_KEY, data.access_token);
      setUser(data.user);
      const wsList = await api.listWorkspaces(data.access_token);
      setWorkspaces(wsList);
      persistWorkspace(wsList[0]?.id ?? null);
    },
    [persistWorkspace],
  );

  const loginWithToken = useCallback(
    async (token: string) => {
      const [me, wsList] = await Promise.all([
        api.me(token),
        api.listWorkspaces(token),
      ]);
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
      setUser(me);
      setWorkspaces(wsList);
      persistWorkspace(wsList[0]?.id ?? null);
    },
    [persistWorkspace],
  );

  const verifyEmail = useCallback(
    async (email: string, code: string) => {
      const data = await api.verifyEmail({ email, code });
      localStorage.setItem(TOKEN_STORAGE_KEY, data.access_token);
      setUser(data.user);
      const wsList = await api.listWorkspaces(data.access_token);
      setWorkspaces(wsList);
      const stored = localStorage.getItem(WORKSPACE_STORAGE_KEY);
      persistWorkspace(wsList.find((w) => w.id === stored)?.id ?? wsList[0]?.id ?? null);
    },
    [persistWorkspace],
  );

  const register = useCallback(
    async (name: string, email: string, password: string) => {
      const data = await api.register({ name, email, password });
      localStorage.setItem(TOKEN_STORAGE_KEY, data.access_token);
      setUser(data.user);
      setWorkspaces([{ ...data.workspace, role: "OWNER" }]);
      persistWorkspace(data.workspace.id);
    },
    [persistWorkspace],
  );

  const selectWorkspace = useCallback(
    (workspaceId: string) => {
      persistWorkspace(workspaceId);
    },
    [persistWorkspace],
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        workspaces,
        activeWorkspace,
        isLoading,
        unreadCount,
        login,
        loginWithToken,
        verifyEmail,
        register,
        logout,
        selectWorkspace,
        refreshWorkspaces,
        refreshUnreadCount,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
