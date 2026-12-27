import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { ErrorBanner, LoadingState } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export function OAuthCallbackPage() {
  const { loginWithToken } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const queryError = searchParams.get("error");
    if (queryError) {
      setError(queryError);
      return;
    }

    const hash = window.location.hash.startsWith("#")
      ? window.location.hash.slice(1)
      : window.location.hash;
    const params = new URLSearchParams(hash);
    const token = params.get("token");

    if (!token) {
      setError("Authentication did not return a session token. Please try again.");
      return;
    }

    // Clear token from URL bar immediately.
    window.history.replaceState(null, "", window.location.pathname);

    loginWithToken(token)
      .then(() => {
        if (!cancelled) navigate("/dashboard", { replace: true });
      })
      .catch(() => {
        if (!cancelled) setError("Could not complete sign-in. Please try again.");
      });

    return () => {
      cancelled = true;
    };
  }, [loginWithToken, navigate, searchParams]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-zinc-950 px-4">
      <div className="w-full max-w-sm rounded-xl border border-zinc-800 bg-zinc-900/60 p-6">
        {error ? (
          <div className="space-y-4">
            <ErrorBanner message={error} />
            <div className="flex items-center justify-between text-xs">
              <Link to="/login" className="font-medium text-emerald-400 hover:text-emerald-300">
                Back to sign in
              </Link>
              <Link to="/" className="text-zinc-400 hover:text-zinc-200">
                Home
              </Link>
            </div>
          </div>
        ) : (
          <LoadingState label="Completing sign-in..." />
        )}
      </div>
    </div>
  );
}
