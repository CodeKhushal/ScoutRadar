import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { MailCheck } from "lucide-react";

import { api, ApiError } from "../api/client";
import { ErrorBanner } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export function VerifyEmailPage() {
  const { user, verifyEmail } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [email, setEmail] = useState(searchParams.get("email") || user?.email || "");
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [cooldown, setCooldown] = useState(0);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = window.setTimeout(() => setCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => window.clearTimeout(timer);
  }, [cooldown]);

  const handleVerify = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    const cleanedEmail = email.trim();
    const cleanedCode = code.replace(/\s+/g, "");
    if (!cleanedEmail) {
      setError("Please enter your email address.");
      return;
    }
    if (!/^\d{6}$/.test(cleanedCode)) {
      setError("Enter the 6-digit verification code sent to your email.");
      return;
    }

    setSubmitting(true);
    try {
      await verifyEmail(cleanedEmail, cleanedCode);
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Verification failed. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleResend = async () => {
    setError(null);
    setInfo(null);
    if (!email.trim()) {
      setError("Please enter your email address to resend the code.");
      return;
    }
    setResending(true);
    try {
      const resp = await api.resendVerification({ email: email.trim() });
      setInfo(resp.message);
      setCooldown(60);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not resend code right now.");
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-zinc-950 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex flex-col items-center text-center">
          <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
            <MailCheck className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-semibold tracking-tight text-zinc-50">Verify your email</h1>
          <p className="mt-1 text-sm text-zinc-400">
            Enter the 6-digit OTP code sent to your email address.
          </p>
        </div>

        <form
          onSubmit={handleVerify}
          className="space-y-4 rounded-xl border border-zinc-800 bg-zinc-900/60 p-6"
          noValidate
        >
          {error && <ErrorBanner message={error} />}
          {info && (
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">
              {info}
            </div>
          )}

          <div>
            <label htmlFor="verify-email" className="mb-1.5 block text-xs font-medium text-zinc-300">
              Email
            </label>
            <input
              id="verify-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@company.com"
              className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 placeholder:text-zinc-600 outline-none focus:border-emerald-500/60"
            />
          </div>

          <div>
            <label htmlFor="verify-code" className="mb-1.5 block text-xs font-medium text-zinc-300">
              6-digit verification code
            </label>
            <input
              id="verify-code"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              required
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
              placeholder="123456"
              className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2.5 text-center font-mono text-lg tracking-[0.4em] text-zinc-100 placeholder:text-zinc-700 outline-none focus:border-emerald-500/60"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-emerald-500 px-4 py-2 text-sm font-medium text-zinc-950 transition hover:bg-emerald-400 disabled:opacity-50"
          >
            {submitting ? "Verifying..." : "Verify email"}
          </button>

          <div className="flex items-center justify-between pt-1 text-xs">
            <button
              type="button"
              onClick={handleResend}
              disabled={resending || cooldown > 0}
              className="font-medium text-emerald-400 hover:text-emerald-300 disabled:cursor-not-allowed disabled:text-zinc-500"
            >
              {cooldown > 0
                ? `Resend code in ${cooldown}s`
                : resending
                  ? "Sending..."
                  : "Resend code"}
            </button>
            <Link to="/dashboard" className="text-zinc-400 hover:text-zinc-200">
              Skip for now
            </Link>
          </div>
        </form>

        <p className="mt-4 text-center text-[11px] text-zinc-500">
          In local development (<code className="font-mono text-zinc-400">EMAIL_PROVIDER=console</code>),
          check the backend terminal logs for your OTP code.
        </p>
      </div>
    </div>
  );
}
