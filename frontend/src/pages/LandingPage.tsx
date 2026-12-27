import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bell,
  BookOpen,
  CheckCircle2,
  Cpu,
  Radar,
  ShieldCheck,
  Sparkles,
  Zap,
} from "lucide-react";

const features = [
  {
    icon: Activity,
    title: "Async Health Monitoring",
    description:
      "Independent Python worker executes non-blocking HTTPX checks with strict timeouts, DNS pinning, and lease-based scheduling.",
  },
  {
    icon: AlertTriangle,
    title: "Zero-Duplicate Incidents",
    description:
      "Consecutive-failure detection backed by PostgreSQL partial unique indexes ensures one incident per outage with auto-recovery.",
  },
  {
    icon: Sparkles,
    title: "Multi-LLM AI Investigation",
    description:
      "Switch seamlessly between Gemini, OpenAI-compatible APIs, Claude, or local Ollama to analyze telemetry with cited evidence.",
  },
  {
    icon: BookOpen,
    title: "Runbook RAG Retrieval",
    description:
      "Index markdown troubleshooting guides per workspace. The assistant retrieves relevant steps and never invents root causes.",
  },
  {
    icon: ShieldCheck,
    title: "SSRF-Protected & Multi-Tenant",
    description:
      "Blocks loopback, private, and cloud metadata IPs with redirect revalidation. Strict workspace isolation across every query.",
  },
  {
    icon: Bell,
    title: "Uptime, P95 & Alerts",
    description:
      "Track availability, error rates, and PostgreSQL P95 latency trends across 1h, 6h, 24h, 7d, and 30d windows with deduplicated notifications.",
  },
];

const steps = [
  {
    step: "01",
    title: "Register your API",
    description: "Add any HTTP/HTTPS endpoint with custom check intervals, expected status codes, and alert thresholds.",
  },
  {
    step: "02",
    title: "Detect & track automatically",
    description: "Our background worker polls on schedule, records latency metrics, opens incidents on repeated failures, and resolves on recovery.",
  },
  {
    step: "03",
    title: "Investigate with evidence",
    description: "Run an AI investigation using your preferred LLM to separate confirmed observations from hypotheses with cited runbook excerpts.",
  },
];

const providers = ["Google Gemini", "OpenAI / Compatible", "Anthropic Claude", "Ollama (Local)"];

export function LandingPage() {
  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      {/* Navbar */}
      <header className="sticky top-0 z-30 border-b border-zinc-800/80 bg-zinc-950/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
              <Radar className="h-4 w-4" />
            </div>
            <span className="text-sm font-semibold tracking-tight text-zinc-50">ScoutRadar</span>
          </Link>

          <nav className="hidden items-center gap-6 text-xs font-medium text-zinc-400 md:flex">
            <a href="#features" className="transition hover:text-zinc-100">
              Features
            </a>
            <a href="#how-it-works" className="transition hover:text-zinc-100">
              How it works
            </a>
            <a href="#ai" className="transition hover:text-zinc-100">
              Multi-LLM AI
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <Link
              to="/login"
              className="rounded-lg px-3 py-1.5 text-xs font-medium text-zinc-300 transition hover:bg-zinc-900 hover:text-zinc-100"
            >
              Sign in
            </Link>
            <Link
              to="/register"
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-1.5 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-400"
            >
              Get started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="mx-auto max-w-6xl px-4 pb-16 pt-16 sm:px-6 sm:pt-24">
        <div className="mx-auto max-w-3xl text-center">
          <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
            <Zap className="h-3.5 w-3.5" />
            API Monitoring &amp; Evidence-Based Incident Intelligence
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-zinc-50 sm:text-5xl sm:leading-[1.12]">
            Catch API failures early.
            <br />
            <span className="text-emerald-400">Investigate incidents faster.</span>
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-sm leading-relaxed text-zinc-400 sm:text-base">
            ScoutRadar monitors your HTTP/HTTPS endpoints asynchronously, computes real uptime and
            P95 latency metrics, manages incident lifecycles without duplicate alert noise, and
            helps you investigate outages using your choice of LLM and runbook RAG.
          </p>
          <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <Link
              to="/register"
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-500 px-5 py-2.5 text-sm font-semibold text-zinc-950 transition hover:bg-emerald-400 sm:w-auto"
            >
              Start monitoring free
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/login"
              className="inline-flex w-full items-center justify-center rounded-lg border border-zinc-800 bg-zinc-900/70 px-5 py-2.5 text-sm font-medium text-zinc-200 transition hover:border-zinc-700 hover:bg-zinc-900 sm:w-auto"
            >
              Sign in with Google / GitHub
            </Link>
          </div>
        </div>

        {/* Product preview mockup */}
        <div className="mx-auto mt-14 max-w-4xl overflow-hidden rounded-2xl border border-zinc-800/90 bg-zinc-900/50 shadow-2xl">
          <div className="flex items-center justify-between border-b border-zinc-800/80 bg-zinc-950/70 px-4 py-2.5">
            <div className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-zinc-700" />
              <span className="h-2.5 w-2.5 rounded-full bg-zinc-700" />
              <span className="h-2.5 w-2.5 rounded-full bg-zinc-700" />
            </div>
            <span className="font-mono text-[11px] text-zinc-500">app.scoutradar / dashboard</span>
            <span className="inline-flex items-center gap-1.5 text-[11px] text-emerald-400">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" /> Live
            </span>
          </div>

          <div className="grid grid-cols-1 gap-4 p-5 sm:grid-cols-3">
            <div className="rounded-xl border border-zinc-800 bg-zinc-950/80 p-4">
              <div className="text-[11px] text-zinc-500">Overall Uptime (24h)</div>
              <div className="mt-1 text-2xl font-semibold text-zinc-50 tabular-nums">99.94%</div>
              <div className="mt-1 text-[11px] text-emerald-400">12 / 12 active monitors</div>
            </div>
            <div className="rounded-xl border border-zinc-800 bg-zinc-950/80 p-4">
              <div className="text-[11px] text-zinc-500">P95 Latency</div>
              <div className="mt-1 text-2xl font-semibold text-amber-300 tabular-nums">184ms</div>
              <div className="mt-1 text-[11px] text-zinc-500">Avg 72ms · HTTP responses</div>
            </div>
            <div className="rounded-xl border border-zinc-800 bg-zinc-950/80 p-4">
              <div className="text-[11px] text-zinc-500">Active Incidents</div>
              <div className="mt-1 text-2xl font-semibold text-rose-400 tabular-nums">1</div>
              <div className="mt-1 text-[11px] text-zinc-500">Auto-recovery armed</div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 border-t border-zinc-800/80 p-5 md:grid-cols-2">
            <div className="space-y-2">
              {[
                { name: "Payment API", status: "Healthy", latency: "68ms", ok: true },
                { name: "Auth Service", status: "Healthy", latency: "41ms", ok: true },
                { name: "Checkout Webhook", status: "Unhealthy", latency: "HTTP 503", ok: false },
              ].map((row) => (
                <div
                  key={row.name}
                  className="flex items-center justify-between rounded-lg border border-zinc-800/70 bg-zinc-950/60 px-3.5 py-2.5 text-xs"
                >
                  <span className="font-medium text-zinc-200">{row.name}</span>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-zinc-400 tabular-nums">{row.latency}</span>
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                        row.ok
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                          : "border-rose-500/30 bg-rose-500/10 text-rose-300"
                      }`}
                    >
                      {row.status}
                    </span>
                  </div>
                </div>
              ))}
            </div>

            <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-3.5 text-xs">
              <div className="mb-2 flex items-center gap-1.5 font-semibold text-emerald-300">
                <Sparkles className="h-3.5 w-3.5" />
                AI Investigation Summary
              </div>
              <p className="leading-relaxed text-zinc-300">
                <strong className="text-zinc-100">Confirmed:</strong> 3 consecutive HTTP 503 checks
                starting 18:42 UTC <span className="font-mono text-emerald-300">[CHECK-1]</span>.
                Matched playbook{" "}
                <span className="font-mono text-emerald-300">[RUNBOOK-1]</span>.
              </p>
              <p className="mt-2 leading-relaxed text-zinc-400">
                <strong className="text-amber-300">Hypothesis (unconfirmed):</strong> Downstream
                queue or DB pool saturation — verify application logs before acting.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="border-t border-zinc-800/70 py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="max-w-2xl">
            <h2 className="text-2xl font-semibold tracking-tight text-zinc-50">
              Built for backend reliability
            </h2>
            <p className="mt-2 text-sm text-zinc-400">
              Everything small engineering teams need to monitor APIs, track outages, and debug
              using real telemetry instead of guesswork.
            </p>
          </div>
          <div className="mt-10 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {features.map(({ icon: Icon, title, description }) => (
              <div
                key={title}
                className="rounded-xl border border-zinc-800/90 bg-zinc-900/50 p-5 transition hover:border-zinc-700"
              >
                <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-lg border border-emerald-500/25 bg-emerald-500/10 text-emerald-400">
                  <Icon className="h-4 w-4" />
                </div>
                <h3 className="text-sm font-semibold text-zinc-100">{title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-zinc-400">{description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section id="how-it-works" className="border-t border-zinc-800/70 py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <h2 className="text-2xl font-semibold tracking-tight text-zinc-50">How it works</h2>
          <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-3">
            {steps.map((item) => (
              <div key={item.step} className="rounded-xl border border-zinc-800/80 bg-zinc-900/40 p-5">
                <span className="font-mono text-xs font-semibold text-emerald-400">
                  {item.step}
                </span>
                <h3 className="mt-2 text-sm font-semibold text-zinc-100">{item.title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-zinc-400">{item.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Multi-LLM section */}
      <section id="ai" className="border-t border-zinc-800/70 py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="rounded-2xl border border-zinc-800 bg-zinc-900/50 p-6 sm:p-10">
            <div className="grid grid-cols-1 items-center gap-8 md:grid-cols-2">
              <div>
                <div className="mb-3 inline-flex items-center gap-1.5 text-xs font-medium text-emerald-400">
                  <Cpu className="h-3.5 w-3.5" />
                  Adaptable Multi-LLM Architecture
                </div>
                <h2 className="text-2xl font-semibold tracking-tight text-zinc-50">
                  Bring your own LLM. Keep evidence grounded.
                </h2>
                <p className="mt-3 text-sm leading-relaxed text-zinc-400">
                  Never lock your observability workflow to a single AI vendor. Switch providers per
                  environment or per incident investigation, with strict evidence citation checks
                  that strip ungrounded references automatically.
                </p>
                <div className="mt-5 flex flex-wrap gap-2">
                  {providers.map((name) => (
                    <span
                      key={name}
                      className="rounded-md border border-zinc-700 bg-zinc-950 px-2.5 py-1 font-mono text-xs text-zinc-300"
                    >
                      {name}
                    </span>
                  ))}
                </div>
              </div>
              <ul className="space-y-3 text-xs text-zinc-300">
                {[
                  "Separates confirmed observations from unconfirmed hypotheses",
                  "Cites exact [CHECK-N], [EVENT-N], [METRICS], and [RUNBOOK-N] IDs",
                  "Lists missing logs or traces instead of inventing root causes",
                  "Works offline with a deterministic mock provider & local RAG embeddings",
                ].map((point) => (
                  <li key={point} className="flex items-start gap-2.5">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                    <span>{point}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section className="border-t border-zinc-800/70 py-16">
        <div className="mx-auto max-w-3xl px-4 text-center sm:px-6">
          <h2 className="text-2xl font-semibold tracking-tight text-zinc-50">
            Ready to monitor your APIs?
          </h2>
          <p className="mt-2 text-sm text-zinc-400">
            Create a workspace in seconds with email, Google, or GitHub.
          </p>
          <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
            <Link
              to="/register"
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-500 px-5 py-2.5 text-sm font-semibold text-zinc-950 transition hover:bg-emerald-400"
            >
              Create free account
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/login"
              className="inline-flex items-center justify-center rounded-lg border border-zinc-800 bg-zinc-900 px-5 py-2.5 text-sm font-medium text-zinc-200 transition hover:bg-zinc-800"
            >
              Sign in
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-zinc-800/80 py-8">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-4 text-xs text-zinc-500 sm:flex-row sm:px-6">
          <div className="flex items-center gap-2">
            <Radar className="h-3.5 w-3.5 text-emerald-400" />
            <span>ScoutRadar — API Monitoring &amp; Incident Intelligence</span>
          </div>
          <div className="flex items-center gap-4">
            <Link to="/login" className="hover:text-zinc-300">
              Sign in
            </Link>
            <Link to="/register" className="hover:text-zinc-300">
              Register
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
