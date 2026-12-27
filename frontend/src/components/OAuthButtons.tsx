import { useEffect, useState } from "react";

import { api } from "../api/client";
import type { OAuthProvidersStatus } from "../types/api";

function GoogleIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
      />
      <path
        fill="#34A853"
        d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
      />
      <path
        fill="#FBBC05"
        d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
      />
      <path
        fill="#EA4335"
        d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
      />
    </svg>
  );
}

function GitHubIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0 fill-current" aria-hidden="true">
      <path d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.58.11.79-.25.79-.56 0-.28-.01-1.02-.02-2-3.2.7-3.88-1.54-3.88-1.54-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.71 1.26 3.37.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.68 0-1.25.45-2.28 1.18-3.08-.12-.29-.51-1.46.11-3.04 0 0 .97-.31 3.17 1.18a10.96 10.96 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.62 1.58.23 2.75.11 3.04.74.8 1.18 1.83 1.18 3.08 0 4.41-2.69 5.38-5.25 5.67.41.36.78 1.06.78 2.14 0 1.55-.01 2.79-.01 3.17 0 .31.21.68.8.56A11.51 11.51 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5z" />
    </svg>
  );
}

interface OAuthButtonsProps {
  mode: "login" | "register";
  onError?: (message: string) => void;
}

export function OAuthButtons({ mode, onError }: OAuthButtonsProps) {
  const [status, setStatus] = useState<OAuthProvidersStatus | null>(null);
  const verb = mode === "register" ? "Sign up" : "Continue";

  useEffect(() => {
    let cancelled = false;
    api
      .getOAuthProviders()
      .then((res) => {
        if (!cancelled) setStatus(res);
      })
      .catch(() => {
        // Leave status null if provider check fails; button click handles gracefully.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleStart = (provider: "google" | "github") => {
    const label = provider === "google" ? "Google" : "GitHub";
    if (status && !status[provider]) {
      const envPrefix = provider.toUpperCase();
      onError?.(
        `${label} sign-in is not configured yet. Set ${envPrefix}_CLIENT_ID and ${envPrefix}_CLIENT_SECRET in backend .env.`,
      );
      return;
    }
    window.location.href = api.getOAuthStartUrl(provider);
  };

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
        <button
          type="button"
          onClick={() => handleStart("google")}
          className="inline-flex w-full items-center justify-center gap-2 rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-xs font-medium text-zinc-100 transition hover:border-zinc-700 hover:bg-zinc-900"
        >
          <GoogleIcon />
          <span>{verb} with Google</span>
        </button>
        <button
          type="button"
          onClick={() => handleStart("github")}
          className="inline-flex w-full items-center justify-center gap-2 rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-xs font-medium text-zinc-100 transition hover:border-zinc-700 hover:bg-zinc-900"
        >
          <GitHubIcon />
          <span>{verb} with GitHub</span>
        </button>
      </div>

      <div className="relative flex items-center py-1">
        <div className="flex-grow border-t border-zinc-800" />
        <span className="mx-3 shrink-0 text-[11px] uppercase tracking-wider text-zinc-500">
          or with email
        </span>
        <div className="flex-grow border-t border-zinc-800" />
      </div>
    </div>
  );
}
