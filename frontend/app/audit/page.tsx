"use client";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { AuditEvent, AuditKind, AuditLevel, LEVEL_STYLE } from "@/lib/audit";
import { parseUtc } from "@/lib/runs";
import { plainText } from "@/components/Markdown";

const FILTERS: { id: string; label: string; level?: AuditLevel; kind?: AuditKind }[] = [
  { id: "all", label: "All" },
  { id: "error", label: "Failures", level: "error" },
  { id: "approval", label: "Approvals", kind: "approval" },
  { id: "tool", label: "Tool calls", kind: "tool" },
  { id: "run", label: "Runs", kind: "result" },
];
const REFRESH_MS = 10000;

const dayLabel = (iso: string | null) => {
  if (!iso) return "Unknown day";
  const d = parseUtc(iso);
  const today = new Date();
  const yesterday = new Date(Date.now() - 86400000);
  if (d.toDateString() === today.toDateString()) return "Today";
  if (d.toDateString() === yesterday.toDateString()) return "Yesterday";
  return d.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
};
const clock = (iso: string | null) =>
  iso ? parseUtc(iso).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "";

function Json({ label, value }: { label: string; value: unknown }) {
  if (value === null || value === undefined) return null;
  return (
    <div>
      <div className="mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">{label}</div>
      <pre className="max-h-56 overflow-auto rounded-lg bg-gray-50 p-3 text-xs text-gray-800">{JSON.stringify(value, null, 2)}</pre>
    </div>
  );
}

export default function AuditPage() {
  const [events, setEvents] = useState<AuditEvent[] | null>(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [openId, setOpenId] = useState<string | null>(null);

  useEffect(() => {
    const load = () =>
      api<AuditEvent[]>("/audit?limit=500")
        .then((data) => { setEvents(data); setError(""); })
        .catch((e) => setError(errorMessage(e)));
    load();
    const t = window.setInterval(load, REFRESH_MS);
    return () => window.clearInterval(t);
  }, []);

  const shown = useMemo(() => {
    const f = FILTERS.find((x) => x.id === filter)!;
    const q = search.trim().toLowerCase();
    return (events ?? []).filter((e) =>
      (!f.level || e.level === f.level) && (!f.kind || e.kind === f.kind) &&
      (!q || [e.title, e.detail, e.agent, e.task, e.tool, `#${e.run_id}`].join(" ").toLowerCase().includes(q)));
  }, [events, filter, search]);

  const counts = useMemo(() => {
    const all = events ?? [];
    return {
      events: all.length,
      runs: new Set(all.map((e) => e.run_id)).size,
      failures: all.filter((e) => e.level === "error").length,
      approvals: all.filter((e) => e.id.endsWith("-ask")).length,
    };
  }, [events]);

  const groups = useMemo(() => {
    const out: { day: string; items: AuditEvent[] }[] = [];
    for (const e of shown) {
      const day = dayLabel(e.at);
      if (out.at(-1)?.day !== day) out.push({ day, items: [] });
      out.at(-1)!.items.push(e);
    }
    return out;
  }, [shown]);

  return (
    <div>
      <h1 className="text-3xl font-bold tracking-tight">Audit log</h1>
      <p className="mb-6 mt-1 text-gray-500">
        Every step your agents took: what happened, when, with which tool, and what came out. Updates on its own.
      </p>

      <div className="mb-6 grid grid-cols-2 gap-4 md:grid-cols-4">
        {[
          ["Events", counts.events, "from-butter-400 to-butter-200"],
          ["Runs", counts.runs, "from-brand-500 to-blush-400"],
          ["Failures", counts.failures, "from-clay-400 to-clay-200"],
          ["Approvals asked", counts.approvals, "from-blush-500 to-blush-300"],
        ].map(([label, value, accent]) => (
          <div key={label as string} className="card relative overflow-hidden p-4">
            <div className={`absolute inset-x-0 top-0 h-1 bg-gradient-to-r ${accent}`} />
            <div className="text-sm text-gray-500">{label}</div>
            <div className="font-display mt-1 text-3xl font-bold">{events ? value : "—"}</div>
          </div>
        ))}
      </div>

      <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap gap-2">
          {FILTERS.map((f) => (
            <button key={f.id} onClick={() => setFilter(f.id)}
                    className={`rounded-full px-3.5 py-1.5 text-sm font-medium transition-all ${
                      filter === f.id ? "bg-sunset text-white shadow-sm" : "border border-gray-200 bg-white/80 hover:border-gray-300 hover:bg-white"}`}>
              {f.label}
            </button>
          ))}
        </div>
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search agent, task, tool or #run"
               className="w-full rounded-xl border border-gray-200 bg-white/90 px-3.5 py-2 text-sm focus:border-brand-400 focus:outline-none focus:ring-4 focus:ring-brand-100 sm:w-72" />
      </div>

      {error && <p className="mb-4 rounded-xl bg-clay-50 px-4 py-3 text-sm text-clay-700">{error}</p>}
      {events === null && !error && <p className="text-gray-500">Loading…</p>}
      {events !== null && shown.length === 0 && (
        <div className="card p-10 text-center text-gray-500">
          {events.length ? "Nothing matches this filter." : "No activity yet. Start a run and every step will show up here."}
        </div>
      )}

      {groups.map((g) => (
        <section key={g.day} className="mb-8">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-gray-500">{g.day}</h2>
          <ol className="card divide-y divide-gray-100 overflow-hidden">
            {g.items.map((e) => {
              const s = LEVEL_STYLE[e.level];
              const open = openId === e.id;
              return (
                <li key={e.id}>
                  <button onClick={() => setOpenId(open ? null : e.id)}
                          className="flex w-full items-start gap-3 px-4 py-3 text-left transition-colors hover:bg-brand-50/40">
                    <span className="w-[6.75rem] shrink-0 whitespace-nowrap pt-0.5 font-mono text-xs tabular-nums text-gray-500"
                          title={e.approx ? "Worked out from the run's start and the time of earlier steps" : undefined}>
                      {e.approx ? "~" : ""}{clock(e.at)}
                    </span>
                    <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${s.dot}`} />
                    <span className="min-w-0 flex-1">
                      <span className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold">{e.title}</span>
                        <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${s.badge}`}>{s.label}</span>
                        {e.ms ? <span className="text-xs text-gray-400">{e.ms < 1000 ? `${e.ms} ms` : `${(e.ms / 1000).toFixed(1)} s`}</span> : null}
                      </span>
                      <span className="block truncate text-sm text-gray-500">{e.agent} · Run #{e.run_id} · {e.task}</span>
                      {e.detail && <span className={`mt-0.5 block text-sm ${open ? "" : "truncate"} ${e.level === "error" ? "text-clay-700" : "text-gray-700"}`}>{plainText(e.detail)}</span>}
                    </span>
                    <span className={`mt-1 text-gray-400 transition-transform ${open ? "rotate-90" : ""}`}>&rsaquo;</span>
                  </button>
                  {open && (
                    <div className="animate-fade grid gap-3 bg-gray-50/60 px-4 pb-4 pl-4 pt-1 sm:pl-[9.5rem] md:grid-cols-2">
                      <Json label="Input" value={e.input} />
                      <Json label="Output" value={e.output} />
                      <div className="md:col-span-2">
                        <Link href={`/runs/${e.run_id}`} className="text-sm font-semibold text-brand-600 hover:underline">Open run #{e.run_id} &rarr;</Link>
                      </div>
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
        </section>
      ))}
    </div>
  );
}
