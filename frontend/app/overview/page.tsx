"use client";
import Link from "next/link";
import { ReactNode, useEffect, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { TOOLS } from "@/lib/agents";
import { StatusBadge } from "@/components/runs/StatusBadge";

type Metrics = {
  agents: number;
  tasks_run: number;
  success_rate: number;
  recent_runs: { id: number; task: string; status: string; agent: string }[];
};

// The start page: your numbers, quick actions, recent work and the tools agents can use.
function Icon({ children, size = 20 }: { children: ReactNode; size?: number }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth={1.7}
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {children}
    </svg>
  );
}

const BOT = <><rect x="4" y="8" width="16" height="12" rx="3" /><path d="M12 8V5M9 14h.01M15 14h.01" /></>;
const FLOW = <><rect x="3" y="3" width="8" height="8" rx="2" /><rect x="13" y="13" width="8" height="8" rx="2" /><path d="M7 11v4a2 2 0 0 0 2 2h4" /></>;
const ACTIVITY = <><rect x="3" y="3" width="18" height="18" rx="3" /><path d="M17 12h-2l-2 4-2-8-2 4H7" /></>;
const SHIELD = <><path d="M20 13c0 5-3.5 7.5-7.7 9a1 1 0 0 1-.6 0C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.2-2.7a1.2 1.2 0 0 1 1.6 0C14.5 3.8 17 5 19 5a1 1 0 0 1 1 1z" /><path d="m9 12 2 2 4-4" /></>;
const PLUS = <><circle cx="12" cy="12" r="9" /><path d="M8 12h8M12 8v8" /></>;
const CHAT = <path d="M7.9 20A9 9 0 1 0 4 16.1L2 22z" />;
const WRENCH = <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.8-3.8a6 6 0 0 1-7.9 7.9l-6.9 6.9a2.1 2.1 0 0 1-3-3l6.9-6.9a6 6 0 0 1 7.9-7.9z" />;

const ACTIONS = [
  { href: "/agents", label: "Create Agent", text: "Start from a template or build your own", icon: PLUS },
  { href: "/chat", label: "Start Chat", text: "Give one of your agents a task", icon: CHAT },
  { href: "/schedule", label: "Build Workflow", text: "Run an agent every day or week", icon: FLOW },
  { href: "#tools", label: "Explore Tools", text: "See what an agent can use", icon: WRENCH },
];

const pad = (n: number) => String(n).padStart(2, "0");

export default function OverviewPage() {
  const [m, setM] = useState<Metrics | null>(null);
  const [workflows, setWorkflows] = useState<number | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Metrics>("/metrics").then(setM).catch((e) => setError(errorMessage(e)));
    api<unknown[]>("/schedules").then((list) => setWorkflows(list.length)).catch(() => setWorkflows(0));
  }, []);

  // Workflows are scheduled tasks. Success rate counts finished runs that ended well.
  const stats = [
    { icon: BOT, value: m ? pad(m.agents) : "–", label: "My Agents", href: "/agents" },
    { icon: FLOW, value: workflows === null ? "–" : pad(workflows), label: "Workflows", href: "/schedule" },
    { icon: ACTIVITY, value: m ? pad(m.tasks_run) : "–", label: "Total Runs", href: "/runs" },
    { icon: SHIELD, value: m && m.tasks_run ? `${Math.round(m.success_rate)}%` : "–", label: "Success Rate", href: "/dashboard" },
  ];

  return (
    <div className="max-w-5xl">
      <section className="mb-8">
        <h1 className="text-3xl font-semibold sm:text-4xl">Build. Assign. Execute.</h1>
        <p className="mt-2 text-gray-600">Create specialised AI agents, give them tools and let them handle your work.</p>
        {error && <p className="mt-3 text-clay-700">{error}</p>}
      </section>

      <section className="card mb-8 grid grid-cols-2 gap-x-6 gap-y-6 p-6 lg:grid-cols-4" aria-label="Your numbers">
        {stats.map((s) => (
          <Link key={s.label} href={s.href} className="group block">
            <span className="inline-grid h-9 w-9 place-items-center rounded-lg bg-brand-50 text-brand-600"><Icon size={18}>{s.icon}</Icon></span>
            <span className="mt-3 block text-3xl font-semibold tabular-nums text-gray-900">{s.value}</span>
            <span className="mt-0.5 block text-sm text-gray-500 group-hover:text-gray-900">{s.label}</span>
          </Link>
        ))}
      </section>

      <section className="mb-8">
        <h2 className="mb-3 text-lg font-semibold">Quick Actions</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          {ACTIONS.map((a) => (
            <Link key={a.label} href={a.href} className="card card-hover flex items-start gap-3 p-4">
              <span className="text-brand-600"><Icon>{a.icon}</Icon></span>
              <span>
                <span className="block font-semibold text-gray-900">{a.label}</span>
                <span className="block text-sm text-gray-500">{a.text}</span>
              </span>
            </Link>
          ))}
        </div>
      </section>

      <section className="card mb-8 p-6">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold">Recent Runs</h2>
          <Link href="/runs" className="text-sm font-medium text-brand-600 underline">All runs</Link>
        </div>
        {m && m.recent_runs.length === 0 && (
          <p className="text-sm text-gray-500">No runs yet. <Link href="/chat" className="text-brand-600 underline">Start a chat</Link> to give an agent its first task.</p>
        )}
        <ul className="divide-y divide-gray-100">
          {m?.recent_runs.map((r) => (
            <li key={r.id} className="flex items-center gap-3 py-2.5">
              <div className="min-w-0 flex-1">
                <Link href={`/runs/${r.id}`} className="block truncate text-sm font-medium text-gray-900 hover:text-brand-600">{r.task}</Link>
                <span className="text-xs text-gray-500">{r.agent}</span>
              </div>
              <StatusBadge status={r.status} />
            </li>
          ))}
        </ul>
      </section>

      <section id="tools" className="card scroll-mt-24 p-6">
        <h2 className="text-lg font-semibold">Tools</h2>
        <p className="mb-4 mt-1 text-sm text-gray-500">Pick these when you create an agent. Risky ones ask you first.</p>
        <ul className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
          {TOOLS.map((t) => (
            <li key={t.id} className="text-sm">
              <span className="font-medium text-gray-900">{t.label}</span>
              <span className="block text-xs text-gray-500">{t.hint}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
