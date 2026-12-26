import { useEffect, useMemo, useState, type FormEvent } from "react";
import { askAssistant, evaluateDemo, getSession, listCases, login, logout, reviewCase, uploadCase } from "./api";
import type { UserSession } from "./api";
import type { Case, DecisionStatus } from "./types";
import { ErrorBanner, FieldRow, MetricCard, ReadinessRow, StatusBadge, WorkspaceNav } from "./components/ui";

export function App() {
  const [session, setSession] = useState<UserSession | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [loginLoading, setLoginLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [loginName, setLoginName] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [cases, setCases] = useState<Case[]>([]);
  const [selected, setSelected] = useState<Case | null>(null);
  const [filter, setFilter] = useState("");
  const [error, setError] = useState("");
  const [reason, setReason] = useState("");
  const [chatQuestion, setChatQuestion] = useState("");
  const [chatAnswer, setChatAnswer] = useState("");
  const [chatProvider, setChatProvider] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [activePage, setActivePage] = useState("overview");

  async function refresh(status = filter) {
    const items = await listCases(status || undefined);
    setCases(items);
    if (selected) setSelected(items.find((item) => item.id === selected.id) ?? null);
  }

  useEffect(() => {
    getSession()
      .then(async (user) => {
        setSession(user);
        if (user) {
          await refresh();
        }
      })
      .catch((cause: unknown) => setError(cause instanceof Error ? cause.message : "Could not restore session"))
      .finally(() => setAuthLoading(false));
  }, []);

  const metrics = useMemo(() => {
    const accepted = cases.filter((item) => item.status === "ACCEPT").length;
    const needsReview = cases.filter((item) => item.status === "SEND_FOR_REVIEW").length;
    const abstained = cases.filter((item) => item.status === "ABSTAIN").length;
    return { accepted, needsReview, abstained, total: cases.length };
  }, [cases]);

  async function handleUpload(file: File) {
    setError("");
    const supportedTypes = new Set([
      "application/pdf", "image/bmp", "image/gif", "image/jpeg", "image/png",
      "image/tiff", "image/vnd.microsoft.icon", "image/x-icon", "image/x-pcx",
      "image/x-tga", "image/x-portable-anymap", "image/x-dds", "image/webp",
    ]);
    const supportedExtensions = new Set([
      ".bmp", ".dds", ".gif", ".ico", ".jpeg", ".jpg", ".pbm", ".pcx",
      ".pdf", ".pfm", ".pgm", ".png", ".pnm", ".ppm", ".tga", ".tif",
      ".tiff", ".webp",
    ]);
    const extension = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
    if (!supportedTypes.has(file.type) && !supportedExtensions.has(extension)) {
      return setError("Unsupported format. Upload a PDF or a supported image file.");
    }
    if (file.size > 15 * 1024 * 1024) return setError("Maximum upload size is 15 MB.");
    setUploading(true);
    try {
      const item = await uploadCase(file);
      setCases((items) => [item, ...items.filter((existing) => existing.id !== item.id)]);
      setSelected(item);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function handleLogin(event: FormEvent) {
    event.preventDefault();
    setError("");
    setLoginLoading(true);
    try {
      const user = await login(loginName, loginPassword);
      setSession(user);
      await refresh();
      setLoginName("");
      setLoginPassword("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Login failed");
    } finally {
      setLoginLoading(false);
    }
  }

  async function handleLogout() {
    await logout();
    setSession(null);
    setSelected(null);
    setCases([]);
  }

  async function loadDemo(scenario: string) {
    setError("");
    try {
      const item = await evaluateDemo(scenario);
      setCases((items) => [item, ...items.filter((existing) => existing.id !== item.id)]);
      setSelected(item);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Demo failed");
    }
  }

  async function submitReview(
    status: DecisionStatus,
    action: "DECISION" | "REQUEST_REUPLOAD" = "DECISION",
  ) {
    if (!selected) {
      setError("Select a case before recording a review action.");
      return;
    }
    const auditReason = reason.trim() || (
      action === "REQUEST_REUPLOAD"
        ? "Reviewer requested a clearer document before deciding."
        : `Reviewer recorded ${status.replaceAll("_", " ")} after reviewing the case evidence.`
    );
    try {
      setError("");
      const updated = await reviewCase(selected.id, session?.username ?? "", auditReason, status, action);
      setSelected(updated);
      await refresh();
      setReason("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Review failed");
    }
  }

  async function submitAssistantQuestion() {
    if (!selected || chatQuestion.trim().length < 3) {
      setError("Ask a question with at least 3 characters.");
      return;
    }
    setChatLoading(true);
    setError("");
    try {
      const response = await askAssistant(selected.id, chatQuestion);
      setChatAnswer(response.answer);
      setChatProvider(`${response.provider} · ${response.model}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Local assistant unavailable");
    } finally {
      setChatLoading(false);
    }
  }

  function navigateTo(page: string) {
    setActivePage(page);
    if (filter) {
      setFilter("");
      refresh("").catch(() => setError("Could not load cases"));
    }
  }

  if (authLoading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[radial-gradient(circle_at_top_left,#dbeafe,transparent_35%),#f8fafc] text-sm font-semibold text-slate-600">
        <div className="flex items-center gap-3 rounded-2xl border border-white bg-white/90 px-5 py-4 shadow-xl shadow-blue-900/5">
          <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-cyan-500" />
          Checking your secure workspace...
        </div>
      </main>
    );
  }

  if (!session) {
    return (
      <main className="min-h-screen bg-[radial-gradient(circle_at_12%_10%,#dbeafe,transparent_35%),radial-gradient(circle_at_90%_88%,#fce7f3,transparent_32%),#f8fafc] lg:grid lg:grid-cols-[1.05fr_.95fr]">
        <section className="relative hidden min-h-screen overflow-hidden bg-gradient-to-br from-[#10265f] via-[#293ba9] to-[#7136ad] px-12 py-14 text-white lg:flex lg:flex-col lg:justify-between xl:px-20">
          <div aria-hidden="true" className="absolute -right-32 top-20 h-96 w-96 rounded-full border-[48px] border-white/[0.07]" />
          <div aria-hidden="true" className="absolute -bottom-36 -left-20 h-96 w-96 rounded-full bg-cyan-300/10 blur-3xl" />
          <div className="relative flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white text-lg font-black text-indigo-700 shadow-xl">BD</div>
            <div>
              <p className="font-display text-xl font-extrabold">BharatDoc AI</p>
              <p className="text-xs font-semibold tracking-wide text-blue-100">ZERO SILENT ERRORS</p>
            </div>
          </div>
          <div className="relative max-w-xl py-12">
            <span className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-3 py-1.5 text-xs font-bold text-cyan-100 backdrop-blur">
              <span className="h-2 w-2 rounded-full bg-emerald-300" />
              Evidence-first document review
            </span>
            <h1 className="mt-6 font-display text-4xl font-black leading-tight xl:text-5xl">
              Important decisions deserve <span className="text-cyan-200">careful evidence.</span>
            </h1>
            <p className="mt-5 max-w-lg text-base leading-7 text-indigo-100">
              Review synthetic claim examples with structured extraction, explicit uncertainty, and a human in control.
            </p>
            <div className="mt-8 grid max-w-lg grid-cols-3 gap-3">
              {[
                ["01", "Check evidence"],
                ["02", "Review uncertainty"],
                ["03", "Human decision"],
              ].map(([number, label]) => (
                <div key={number} className="rounded-2xl border border-white/15 bg-white/[0.08] p-3 backdrop-blur">
                  <p className="text-xs font-extrabold text-cyan-200">{number}</p>
                  <p className="mt-2 text-xs font-semibold leading-relaxed text-white">{label}</p>
                </div>
              ))}
            </div>
          </div>
          <p className="relative text-xs leading-relaxed text-indigo-200">
            Safe demo workspace · Use synthetic or explicitly permitted public documents only
          </p>
        </section>

        <section className="flex min-h-screen items-center justify-center px-5 py-10 sm:px-8">
          <form onSubmit={handleLogin} className="w-full max-w-md rounded-[2rem] border border-white bg-white/95 p-7 shadow-[0_28px_90px_rgba(49,46,129,.14)] backdrop-blur sm:p-9">
            <div className="mb-7 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 via-indigo-600 to-violet-600 text-lg font-black text-white shadow-lg shadow-indigo-200">BD</div>
            <p className="font-display text-3xl font-black tracking-tight text-slate-900">Welcome back</p>
            <p className="mt-2 text-sm leading-relaxed text-slate-500">Sign in to your BharatDoc review workspace.</p>
            {error && <div className="mt-5"><ErrorBanner message={error} /></div>}
            <label htmlFor="login-username" className="mt-7 block text-xs font-extrabold uppercase tracking-[0.14em] text-slate-600">
              Username
              <input id="login-username" autoComplete="username" required value={loginName}
                onChange={(event) => setLoginName(event.target.value)}
                className="mt-2.5 w-full rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-3 text-sm font-medium normal-case text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-indigo-400 focus:bg-white focus:ring-4 focus:ring-indigo-100" />
            </label>
            <label htmlFor="login-password" className="mt-5 block text-xs font-extrabold uppercase tracking-[0.14em] text-slate-600">
              Password
              <input id="login-password" type="password" autoComplete="current-password" required value={loginPassword}
                onChange={(event) => setLoginPassword(event.target.value)}
                className="mt-2.5 w-full rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-3 text-sm font-medium normal-case text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-indigo-400 focus:bg-white focus:ring-4 focus:ring-indigo-100" />
            </label>
            <button type="submit" disabled={loginLoading}
              className="mt-6 flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-700 via-indigo-700 to-violet-700 px-4 py-3.5 text-sm font-extrabold text-white shadow-lg shadow-indigo-200 transition hover:-translate-y-0.5 hover:shadow-xl hover:shadow-indigo-200 disabled:cursor-wait disabled:opacity-70">
              {loginLoading && <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />}
              {loginLoading ? "Signing in..." : "Sign in"}
            </button>
            <div className="mt-7">
              <div className="flex items-center gap-3">
                <span className="h-px flex-1 bg-slate-200" />
                <p className="text-[10px] font-extrabold uppercase tracking-[0.16em] text-slate-400">Demo access</p>
                <span className="h-px flex-1 bg-slate-200" />
              </div>
              <div className="mt-3 grid grid-cols-2 gap-3">
                <button type="button" onClick={() => { setLoginName("user"); setLoginPassword("demo1234"); setError(""); }}
                  className="rounded-xl border border-blue-100 bg-gradient-to-br from-blue-50 to-cyan-50 p-3 text-left transition hover:border-blue-300 hover:shadow-md hover:shadow-blue-100">
                  <span className="block text-xs font-extrabold text-blue-800">User workspace</span>
                  <span className="mt-1 block text-[11px] font-medium text-slate-500">Fill demo sign-in</span>
                </button>
                <button type="button" onClick={() => { setLoginName("admin"); setLoginPassword("admin1234"); setError(""); }}
                  className="rounded-xl border border-violet-100 bg-gradient-to-br from-violet-50 to-fuchsia-50 p-3 text-left transition hover:border-violet-300 hover:shadow-md hover:shadow-violet-100">
                  <span className="block text-xs font-extrabold text-violet-800">Reviewer workspace</span>
                  <span className="mt-1 block text-[11px] font-medium text-slate-500">Fill demo sign-in</span>
                </button>
              </div>
              <p className="mt-3 text-center text-[11px] leading-relaxed text-slate-400">Synthetic demo accounts only. No real identity records.</p>
            </div>
          </form>
        </section>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[radial-gradient(ellipse_at_8%_8%,#dbeafe_0%,transparent_32%),radial-gradient(ellipse_at_92%_18%,#f3e8ff_0%,transparent_28%),radial-gradient(ellipse_at_72%_96%,#ccfbf1_0%,transparent_30%),#f8fafc]">
      <header className="border-b border-slate-200/80 bg-white/95 shadow-sm backdrop-blur">
        <div className="mx-auto flex max-w-[1440px] items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-indigo-700 text-sm font-extrabold text-white shadow-md">BD</div>
            <div>
              <p className="font-display text-xl font-extrabold text-slate-900">BharatDoc <span className="text-blue-700">AI</span></p>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-400">
              {session.role === "admin" ? "Admin dashboard · Zero Silent Errors" : "User dashboard · Zero Silent Errors"}
            </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {session.role === "user" && (
              <label className={`rounded-lg bg-gradient-to-r from-fuchsia-600 via-violet-600 to-blue-600 px-4 py-2.5 text-sm font-extrabold text-white shadow-md shadow-violet-200 transition hover:brightness-110 ${uploading ? "cursor-wait opacity-75" : "cursor-pointer"}`}>
                {uploading ? "Analyzing document..." : "Upload claim"}
                <input className="hidden" type="file" accept=".pdf,.bmp,.dds,.gif,.ico,.jpg,.jpeg,.pbm,.pcx,.pfm,.pgm,.png,.pnm,.ppm,.tga,.tif,.tiff,.webp"
                  disabled={uploading}
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    event.target.value = "";
                    if (file) void handleUpload(file);
                  }} />
              </label>
            )}
            <button onClick={handleLogout} className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-bold text-slate-700">Sign out</button>
          </div>
        </div>
      </header>

      <div className="mx-auto grid max-w-[1500px] grid-cols-1 gap-5 px-4 py-6 md:grid-cols-[245px_minmax(0,1fr)] md:px-6">
        <aside className="space-y-4">
          <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
            <p className="mb-3 px-2 text-[10px] font-extrabold uppercase tracking-[0.18em] text-slate-400">Workspace</p>
            <WorkspaceNav role={session.role} active={activePage} onNavigate={navigateTo} />
          </div>
          {session.role === "admin" && (
            <div className="rounded-2xl border border-indigo-100 bg-gradient-to-br from-indigo-600 via-blue-600 to-cyan-500 p-4 text-white shadow-lg shadow-blue-200/60">
              <p className="text-xs font-extrabold uppercase tracking-[0.16em] text-blue-100">Synthetic scenario lab</p>
              <p className="mt-1 text-xs leading-relaxed text-white/80">Run controlled edge cases through the safety rules.</p>
              <div className="mt-3 grid grid-cols-2 gap-2">
                {[
                  ["clean", "Clean"],
                  ["missing", "Missing PPO"],
                  ["blurred", "Blurred"],
                  ["mismatch", "Conflict"],
                  ["injection", "Injection"],
                ].map(([id, label]) => (
                  <button key={id} onClick={() => loadDemo(id)}
                    className="rounded-lg border border-white/20 bg-white/10 px-2 py-2 text-left text-xs font-bold text-white transition hover:bg-white/20">
                    {label}
                  </button>
                ))}
              </div>
            </div>
          )}
          {session.role === "user" && (
            <div className="rounded-2xl border border-emerald-100 bg-gradient-to-br from-emerald-50 to-cyan-50 p-4">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500 text-sm font-extrabold text-white">?</div>
              <p className="mt-3 text-sm font-extrabold text-slate-800">Need help?</p>
              <p className="mt-1 text-xs leading-relaxed text-slate-500">Your claims are private to your account. We only use synthetic demo documents here.</p>
            </div>
          )}
          <div className="rounded-2xl border border-slate-200/80 bg-white p-4 text-xs text-slate-500 shadow-sm">
            <div className="flex items-center gap-2 font-bold text-slate-700">
              <span className="h-2 w-2 rounded-full bg-emerald-500" /> Secure workspace
            </div>
            <p className="mt-2 leading-relaxed">Role-based access · masked identifiers · review audit trail</p>
          </div>
        </aside>

        <section>
          {error && <div className="mb-4"><ErrorBanner message={error} /></div>}
          <div className="relative mb-5 overflow-hidden rounded-3xl bg-gradient-to-r from-blue-700 via-indigo-600 to-violet-600 p-6 text-white shadow-xl shadow-indigo-200/60 sm:p-8">
            <div className="absolute -right-10 -top-20 h-56 w-56 rounded-full border-[34px] border-white/10" />
            <div className="absolute -bottom-28 right-40 h-56 w-56 rounded-full bg-cyan-300/10 blur-2xl" />
            <div className="relative flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.2em] text-blue-100">
                  {session.role === "admin" ? "Operations centre" : "Family pension claims"}
                </p>
                <h1 className="mt-2 font-display text-2xl font-extrabold sm:text-3xl">
                  {session.role === "admin"
                    ? activePage === "analytics" ? "Reliability overview" : "Good day, reviewer"
                    : activePage === "cases" ? "Your claims" : `Welcome, ${session.name}`}
                </h1>
                <p className="mt-2 max-w-xl text-sm leading-relaxed text-blue-50">
                  {session.role === "admin"
                    ? "Review every case with evidence, deterministic rules, and a complete audit trail."
                    : "Track your submitted claims and see what needs attention. This demo uses synthetic documents only."}
                </p>
              </div>
              <div className="relative rounded-2xl border border-white/20 bg-white/10 px-4 py-3 backdrop-blur">
                <p className="text-[10px] font-bold uppercase tracking-widest text-blue-100">Today</p>
                <p className="mt-1 text-sm font-bold">{new Intl.DateTimeFormat("en-IN", {
                  weekday: "short", day: "numeric", month: "short",
                }).format(new Date())}</p>
              </div>
            </div>
          </div>

          <div className="mb-6 grid grid-cols-2 gap-3 xl:grid-cols-4">
            <MetricCard label={session.role === "admin" ? "Total cases" : "My claims"}
              value={metrics.total} detail="In this workspace" color="blue" />
            <MetricCard label="Accepted" value={metrics.accepted}
              detail="Passed all required checks" color="green" />
            <MetricCard label="Needs review" value={metrics.needsReview}
              detail="Waiting for human review" color="amber" />
            <MetricCard label="Abstained" value={metrics.abstained}
              detail="Missing or insufficient evidence" color="rose" />
          </div>
          {session.role === "user" && (
            <p className="mb-5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-relaxed text-amber-900">
              Upload only synthetic or explicitly permitted public documents. When configured, page images are sent to your Hugging Face Patram endpoint for extraction.
            </p>
          )}

          {activePage === "analytics" && session.role === "admin" && (
            <div className="mb-6 grid gap-5 lg:grid-cols-[1fr_1.2fr]">
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-extrabold uppercase tracking-widest text-indigo-600">Submission readiness</p>
                <h2 className="mt-1 font-display text-lg font-extrabold text-slate-900">Evidence before scores</h2>
                <p className="mt-1 text-xs leading-relaxed text-slate-500">
                  Scores stay blank until measured with Patram on a held-out, licensed benchmark.
                </p>
                <div className="mt-4">
                  <ReadinessRow label="Patram 1.5 inference" state="pending" detail="Model is not connected to document uploads yet." />
                  <ReadinessRow label="Public benchmark + licence" state="pending" detail="Choose a permitted benchmark and record its licence and split." />
                  <ReadinessRow label="Measured baseline / gated curve" state="pending" detail="Run both systems on the same held-out inputs and compare accepted precision vs coverage." />
                  <ReadinessRow label="Synthetic stress suite" state="ready" detail="30 generated rule cases cover missing, blur, disagreement, and injection scenarios." />
                  <ReadinessRow label="Video + 2-page report" state="pending" detail="Record the actual system and include measured results and failure cases." />
                </div>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="font-display text-lg font-extrabold text-slate-900">Evaluation protocol</h2>
                <p className="mt-1 text-xs text-slate-500">No fabricated percentages. Report after a reproducible run.</p>
                <div className="mt-5 grid gap-3 sm:grid-cols-2">
                  <div className="rounded-xl bg-gradient-to-br from-blue-50 to-indigo-50 p-4">
                    <p className="text-xs font-bold uppercase tracking-wider text-indigo-600">Accepted precision</p>
                    <p className="mt-2 text-sm font-semibold text-slate-800">Correct accepted answers ÷ all accepted answers</p>
                  </div>
                  <div className="rounded-xl bg-gradient-to-br from-emerald-50 to-teal-50 p-4">
                    <p className="text-xs font-bold uppercase tracking-wider text-emerald-700">Coverage</p>
                    <p className="mt-2 text-sm font-semibold text-slate-800">Accepted answers ÷ all benchmark answers</p>
                  </div>
                </div>
                <div className="mt-4 rounded-xl bg-amber-50 p-4 text-xs leading-relaxed text-amber-900">
                  Keep benchmark test data out of training and threshold tuning. Record model revision, prompt, rule version, licences, and per-case outcomes so another team can reproduce the run.
                </div>
              </div>
            </div>
          )}

          <div className={activePage === "analytics" && session.role === "admin" ? "hidden" : ""}>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-lg font-extrabold text-slate-900">
                {session.role === "admin" ? "Case review queue" : "Recent claims"}
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                {session.role === "admin" ? "Select a case to inspect evidence and record a decision." : "Select a claim to view its status and extracted details."}
              </p>
            </div>
            <select value={filter} onChange={(event) => {
              const value = event.target.value;
              setFilter(value);
              refresh(value).catch(() => setError("Could not filter cases"));
            }} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700">
              <option value="">All statuses</option>
              <option value="ACCEPT">Accept</option>
              <option value="SEND_FOR_REVIEW">Send for review</option>
              <option value="ABSTAIN">Abstain</option>
            </select>
          </div>

          <div className="grid grid-cols-[320px_minmax(0,1fr)] overflow-hidden rounded-2xl border border-slate-200 bg-white">
            <div className="max-h-[680px] overflow-y-auto border-r border-slate-200 bg-gradient-to-b from-white via-blue-50/40 to-violet-50/50">
              {cases.map((item) => (
                <button key={item.id} onClick={() => setSelected(item)}
                  className={`w-full border-b border-slate-100 border-l-4 px-4 py-4 text-left transition-colors hover:bg-white ${
                    item.status === "ACCEPT" ? "border-l-emerald-400" :
                      item.status === "SEND_FOR_REVIEW" ? "border-l-amber-400" : "border-l-rose-400"
                  } ${selected?.id === item.id ? "bg-white shadow-inner" : ""}`}>
                  <div className="flex items-start justify-between gap-2">
                    <p className="truncate text-sm font-bold text-slate-800">{item.id}</p>
                    <StatusBadge status={item.status} />
                  </div>
                  <p className="mt-2 text-xs text-slate-500">{item.rules.filter((rule) => !rule.passed).length} failed rules · {item.risk_level} risk</p>
                  {item.possible_duplicate_upload && (
                    <p className="mt-2 text-[11px] font-bold text-amber-700">Possible duplicate · verify</p>
                  )}
                </button>
              ))}
              {!cases.length && <p className="p-6 text-sm text-slate-500">Load a demo case or upload a claim.</p>}
            </div>

            {selected ? (
              <div className="grid grid-cols-1 xl:grid-cols-[minmax(280px,.85fr)_minmax(0,1.15fr)]">
                {selected.possible_duplicate_upload && (
                  <div role="status" className="col-span-full border-b border-amber-200 bg-gradient-to-r from-amber-50 to-orange-50 px-5 py-3 text-sm font-semibold text-amber-900">
                    Possible repeat upload. Bloom filters can produce false positives; verify the documents before making a decision.
                  </div>
                )}
                    <div className="border-b border-slate-200 p-5 xl:border-b-0 xl:border-r">
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-bold uppercase tracking-widest text-slate-400">Evidence</p>
                    <StatusBadge status={selected.status} />
                  </div>
                  <div className="mt-4 flex h-[310px] items-center justify-center rounded-xl border-2 border-dashed border-slate-200 bg-slate-50">
                    <div className="relative h-72 w-52 rounded-lg border border-slate-300 bg-white p-4 shadow-sm">
                      <div className="h-3 w-28 rounded bg-slate-200" />
                      <div className="mt-5 h-2 w-40 rounded bg-slate-100" />
                      <div className="mt-3 h-2 w-36 rounded bg-slate-100" />
                      <div className="mt-8 h-2 w-32 rounded bg-slate-100" />
                      <div className="mt-3 h-2 w-44 rounded bg-slate-100" />
                      <div className="absolute left-3 top-[72px] h-12 w-[196px] rounded border-2 border-blue-500/70 bg-blue-100/20" />
                    </div>
                  </div>
                  <div className="mt-4 grid grid-cols-2 gap-3">
                    <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-600">Blur variance <b>{selected.blur_variance}</b></div>
                    <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-600">Skew <b>{selected.skew_angle}°</b></div>
                  </div>
                </div>

                <div className="max-h-[680px] overflow-y-auto p-5">
                  <p className="text-xs font-bold uppercase tracking-widest text-slate-400">Extracted fields</p>
                  <div className="mt-2 rounded-xl border border-slate-200 px-4">
                    {Object.entries(selected.fields).map(([name, info]) => (
                      <FieldRow key={name} label={name.replaceAll("_", " ")} value={info.value}
                        page={info.page_number} confidence={info.confidence} />
                    ))}
                  </div>

                  <p className="mt-5 text-xs font-bold uppercase tracking-widest text-slate-400">Rule outcomes</p>
                  <div className="mt-2 space-y-2">
                    {selected.rules.map((rule) => (
                      <div key={rule.rule_id} className={`rounded-lg border px-3 py-2 ${rule.passed ? "border-emerald-100 bg-emerald-50" : "border-red-100 bg-red-50"}`}>
                        <p className="text-xs font-bold text-slate-700">{rule.rule_id} · {rule.passed ? "PASS" : "FAIL"}</p>
                        <p className="mt-1 text-xs text-slate-600">{rule.explanation}</p>
                      </div>
                    ))}
                  </div>

                  {session.role === "admin" ? (
                    <>
                      <p className="mt-5 text-xs font-bold uppercase tracking-widest text-slate-400">Review decision</p>
                      <div className="mt-2 space-y-2 rounded-xl border border-slate-200 p-3">
                        <input value={reason} onChange={(event) => setReason(event.target.value)}
                          placeholder="Optional audit note (a reason is added automatically)" className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
                        <div className="grid grid-cols-3 gap-2">
                          <button onClick={() => submitReview("ACCEPT")}
                            className="rounded-lg bg-emerald-600 px-2 py-2 text-xs font-bold text-white hover:bg-emerald-700">
                            Accept
                          </button>
                          <button onClick={() => submitReview("SEND_FOR_REVIEW")}
                            className="rounded-lg bg-amber-500 px-2 py-2 text-xs font-bold text-white hover:bg-amber-600">
                            Send for review
                          </button>
                          <button onClick={() => submitReview("ABSTAIN")}
                            className="rounded-lg bg-rose-600 px-2 py-2 text-xs font-bold text-white hover:bg-rose-700">
                            Abstain
                          </button>
                        </div>
                        <button onClick={() => submitReview("SEND_FOR_REVIEW", "REQUEST_REUPLOAD")}
                          className="w-full rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-sm font-bold text-blue-700 hover:bg-blue-100">
                          Request re-upload
                        </button>
                      </div>
                      <div className="mt-4 rounded-xl border border-violet-100 bg-violet-50/70 p-3">
                        <p className="text-xs font-bold uppercase tracking-widest text-violet-700">AI reviewer assistant</p>
                        <p className="mt-1 text-[11px] leading-relaxed text-violet-800">
                          Provider is configured by the server. Only rule evidence is shared; never include personal data in your question.
                        </p>
                        <textarea value={chatQuestion} onChange={(event) => setChatQuestion(event.target.value)}
                          placeholder="Ask about failed rules or evidence..." rows={2}
                          className="mt-2 w-full resize-y rounded-lg border border-violet-200 bg-white px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-violet-300" />
                        <button onClick={submitAssistantQuestion} disabled={chatLoading}
                          className="mt-2 rounded-lg bg-violet-700 px-3 py-2 text-xs font-bold text-white hover:bg-violet-800 disabled:opacity-50">
                          {chatLoading ? "Thinking locally..." : "Ask assistant"}
                        </button>
                        {chatAnswer && <div className="mt-3 rounded-lg bg-white p-3">
                          <p className="mb-2 text-[10px] font-bold uppercase tracking-wider text-violet-600">{chatProvider}</p>
                          <p className="whitespace-pre-wrap text-xs leading-relaxed text-slate-700">{chatAnswer}</p>
                          <p className="mt-2 text-[10px] text-slate-400">Human reviewer makes the final decision.</p>
                        </div>}
                      </div>
                    </>
                  ) : (
                    <p className="mt-5 rounded-lg bg-blue-50 p-3 text-xs leading-relaxed text-blue-800">
                      This claim is reviewed by an authorized officer. Your status and document references are shown above.
                    </p>
                  )}
                  {selected.audit.length > 0 && (
                    <p className="mt-3 text-xs text-slate-500">{selected.audit.length} audit entry recorded</p>
                  )}
                </div>
              </div>
            ) : (
              <div className="flex min-h-[680px] items-center justify-center text-sm text-slate-400">Select a case to review</div>
            )}
          </div>
          </div>
        </section>
      </div>
    </main>
  );
}
