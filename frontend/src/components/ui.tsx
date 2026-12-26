import { useState } from "react";
import type { DecisionStatus } from "../types";

const statusStyles: Record<DecisionStatus, string> = {
  ACCEPT: "border-emerald-200 bg-emerald-50 text-emerald-700",
  SEND_FOR_REVIEW: "border-amber-200 bg-amber-50 text-amber-700",
  ABSTAIN: "border-red-200 bg-red-50 text-red-700",
};

export function StatusBadge({ status }: { status: DecisionStatus }) {
  return (
    <span className={`inline-flex rounded-full border px-3 py-1 text-xs font-bold ${statusStyles[status]}`}>
      {status.replaceAll("_", " ")}
    </span>
  );
}

export function FieldRow({ label, value, page, confidence }: {
  label: string; value: string | null; page: number | null; confidence: number;
}) {
  const [revealed, setRevealed] = useState(false);
  const sensitive = /name|number|account/i.test(label);
  return (
    <div className="grid grid-cols-[1fr_auto] gap-3 border-b border-slate-100 py-3 last:border-0">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
        <p className="mt-1 font-semibold text-slate-800">
          {sensitive && value && value !== "NOT_FOUND" && !revealed
            ? "•••• " + value.slice(-4)
            : value ?? "NOT_FOUND"}
        </p>
        {sensitive && value && (
          <button type="button" onClick={() => setRevealed((shown) => !shown)}
            className="mt-1 text-xs font-bold text-blue-700">
            {revealed ? "Hide" : "Reveal"}
          </button>
        )}
      </div>
      <div className="text-right">
        <p className="text-xs text-slate-400">{page ? `Page ${page}` : "Page citation unavailable"}</p>
        <p className="mt-1 text-xs font-bold text-slate-600">{Math.round(confidence * 100)}%</p>
      </div>
    </div>
  );
}

export function ErrorBanner({ message }: { message: string }) {
  return <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{message}</div>;
}

export function MetricCard({ label, value, detail, color }: {
  label: string;
  value: string | number;
  detail: string;
  color: "blue" | "green" | "amber" | "rose" | "violet";
}) {
  const palettes = {
    blue: "from-blue-700 to-cyan-500 shadow-blue-200",
    green: "from-emerald-700 to-teal-500 shadow-emerald-200",
    amber: "from-amber-700 to-orange-500 shadow-amber-200",
    rose: "from-rose-700 to-pink-500 shadow-rose-200",
    violet: "from-violet-700 to-indigo-500 shadow-violet-200",
  };
  return (
    <article className={`relative overflow-hidden rounded-2xl bg-gradient-to-br ${palettes[color]} p-5 text-white shadow-lg transition hover:-translate-y-1 hover:shadow-xl`}>
      <div aria-hidden="true" className="absolute -right-7 -top-9 h-28 w-28 rounded-full border-[18px] border-white/10" />
      <div aria-hidden="true" className="absolute bottom-0 right-16 h-16 w-16 rounded-full bg-white/10 blur-xl" />
      <p className="relative text-sm font-bold text-white/85">{label}</p>
      <p className="relative mt-3 font-display text-3xl font-extrabold tracking-tight">{value}</p>
      <p className="relative mt-1 text-xs text-white/80">{detail}</p>
    </article>
  );
}

export function WorkspaceNav({ role, active, onNavigate }: {
  role: "user" | "admin";
  active: string;
  onNavigate: (page: string) => void;
}) {
  const items = role === "admin"
    ? [
      { id: "overview", label: "Overview", initial: "OV" },
      { id: "cases", label: "Review queue", initial: "RQ" },
      { id: "analytics", label: "Reliability", initial: "RE" },
    ]
    : [
      { id: "overview", label: "Overview", initial: "OV" },
      { id: "cases", label: "My claims", initial: "MC" },
    ];
  return (
    <nav aria-label="Workspace navigation" className="space-y-1">
      {items.map((item) => (
        <button key={item.id} onClick={() => onNavigate(item.id)}
          className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-semibold transition ${
            active === item.id
              ? "bg-blue-600 text-white shadow-md shadow-blue-200"
              : "text-slate-600 hover:bg-blue-50 hover:text-blue-700"
          }`}>
          <span className={`flex h-7 w-7 items-center justify-center rounded-lg text-[10px] font-extrabold ${
            active === item.id ? "bg-white/20 text-white" : "bg-slate-100 text-slate-500"
          }`}>{item.initial}</span>
          {item.label}
        </button>
      ))}
    </nav>
  );
}

export function ReadinessRow({ label, state, detail }: {
  label: string;
  state: "ready" | "pending" | "blocked";
  detail: string;
}) {
  const stateStyles = {
    ready: "bg-emerald-100 text-emerald-700",
    pending: "bg-amber-100 text-amber-700",
    blocked: "bg-rose-100 text-rose-700",
  };
  return (
    <div className="flex items-start justify-between gap-3 border-b border-slate-100 py-3 last:border-0">
      <div>
        <p className="text-sm font-bold text-slate-800">{label}</p>
        <p className="mt-1 text-xs leading-relaxed text-slate-500">{detail}</p>
      </div>
      <span className={`shrink-0 rounded-full px-2.5 py-1 text-[10px] font-extrabold uppercase ${stateStyles[state]}`}>
        {state}
      </span>
    </div>
  );
}
