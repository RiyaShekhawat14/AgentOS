"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, errorMessage } from "@/lib/api";
import { toolLabel } from "@/lib/agents";
import { StatusBadge } from "@/components/runs/StatusBadge";

type Metrics = {
  agents: number;
  tasks_run: number;
  success_rate: number;
  avg_seconds: number;
  tool_calls: number;
  runs_per_day: { day: string; count: number }[];
  tool_usage: { tool: string; count: number }[];
  recent_runs: { id: number; task: string; status: string; agent: string }[];
};

// Both charts count the same kind of thing, so they share one sunset gradient.
const BAR = "url(#sunsetBar)";
const AXIS = { fill: "#6f6b87", fontSize: 12 };
const GRID = "#e3e1ee";
const TIP = { borderRadius: 12, border: "1px solid #e3e1ee", boxShadow: "0 10px 30px -12px rgba(23,19,45,.25)" };

function SunsetDefs({ vertical }: { vertical?: boolean }) {
  return (
    <defs>
      <linearGradient id="sunsetBar" x1="0" y1={vertical ? 0 : 1} x2={vertical ? 1 : 0} y2="0">
        <stop offset="0%" stopColor="#f8335f" />
        <stop offset="60%" stopColor="#ff6a3d" />
        <stop offset="100%" stopColor="#ffa823" />
      </linearGradient>
    </defs>
  );
}

// Counts up from 0 when the dashboard opens.
function useCountUp(target: number) {
  const [value, setValue] = useState(0);
  useEffect(() => {
    const start = performance.now();
    let frame = 0;
    const tick = (t: number) => {
      const p = Math.min(1, (t - start) / 900);
      setValue(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [target]);
  return value;
}

// Last 7 days (oldest first), with 0 for days that had no runs. Days are UTC, like the API.
function lastSevenDays(rows: Metrics["runs_per_day"]) {
  const counts = new Map(rows.map((r) => [r.day, r.count]));
  return Array.from({ length: 7 }, (_, i) => {
    const key = new Date(Date.now() - (6 - i) * 86_400_000).toISOString().slice(0, 10);
    const label = new Date(`${key}T00:00:00Z`).toLocaleDateString(undefined, {
      weekday: "short", day: "numeric", timeZone: "UTC",
    });
    return { day: label, count: counts.get(key) ?? 0 };
  });
}

const ACCENTS = [
  "from-brand-500 to-blush-400",
  "from-blush-500 to-blush-300",
  "from-leaf-500 to-leaf-300",
  "from-butter-400 to-butter-200",
  "from-brand-400 to-butter-400",
];

// 45s, 3m 20s, 10h 8m: long averages stay readable and fit the card.
function formatSeconds(total: number) {
  const s = Math.round(total);
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m ${s % 60}s`;
  return `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`;
}

function Card({ label, value, suffix = "", index, format }: {
  label: string; value: number | null; suffix?: string; index: number; format?: (v: number) => string;
}) {
  const shown = useCountUp(value ?? 0);
  return (
    <div className="card card-hover animate-rise relative overflow-hidden p-5" style={{ animationDelay: `${index * 70}ms` }}>
      <div className={`absolute inset-x-0 top-0 h-1 bg-gradient-to-r ${ACCENTS[index % ACCENTS.length]}`} />
      <div className={`pointer-events-none absolute -right-8 -top-8 h-24 w-24 rounded-full bg-gradient-to-br opacity-15 blur-xl ${ACCENTS[index % ACCENTS.length]}`} />
      <div className="text-sm font-medium text-gray-500">{label}</div>
      <div className="font-display mt-2 truncate text-3xl font-bold tracking-tight sm:text-4xl">
        {value === null ? "—" : format ? format(shown) : `${Number.isInteger(value) ? Math.round(shown) : shown.toFixed(1)}${suffix}`}
      </div>
    </div>
  );
}

function AsTable({ head, rows }: { head: [string, string]; rows: (string | number)[][] }) {
  return (
    <details className="mt-3 text-sm text-gray-600">
      <summary className="cursor-pointer">Show as table</summary>
      <table className="mt-2 w-full text-left">
        <thead><tr><th className="py-1 font-medium">{head[0]}</th><th className="font-medium">{head[1]}</th></tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-t"><td className="py-1">{r[0]}</td><td>{r[1]}</td></tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}

export default function Dashboard() {
  const [m, setM] = useState<Metrics | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Metrics>("/metrics").then(setM).catch((e) => setError(errorMessage(e)));
  }, []);

  if (error) return <p className="text-clay-700">{error}</p>;
  if (!m) return <p className="text-gray-500">Loading...</p>;

  const days = lastSevenDays(m.runs_per_day);
  const tools = m.tool_usage.map((t) => ({ tool: toolLabel(t.tool), count: t.count }));
  const noRuns = m.tasks_run === 0;

  return (
    <div>
      <h1 className="text-3xl font-bold tracking-tight">Dashboard</h1>
      <p className="mb-6 mt-1 text-gray-500">How your agents are doing, at a glance.</p>

      <div className="mb-8 grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
        <Card index={0} label="Agents" value={m.agents} />
        <Card index={1} label="Tasks run" value={m.tasks_run} />
        <Card index={2} label="Success rate" value={noRuns ? null : m.success_rate} suffix="%" />
        <Card index={3} label="Average time" value={noRuns ? null : m.avg_seconds} format={formatSeconds} />
        <Card index={4} label="Tool calls" value={m.tool_calls} />
      </div>

      <div className="mb-8 grid gap-6 lg:grid-cols-2">
        <section className="card p-4">
          <h2 className="mb-3 text-lg font-semibold">Runs per day (last 7 days)</h2>
          <div role="img" aria-label="Bar chart of runs per day for the last 7 days">
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={days} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
                <SunsetDefs />
                <CartesianGrid stroke={GRID} vertical={false} />
                <XAxis dataKey="day" tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} />
                <YAxis allowDecimals={false} tick={AXIS} tickLine={false} axisLine={false} />
                <Tooltip cursor={{ fill: "rgba(248,51,95,0.06)" }} contentStyle={TIP} formatter={(v) => [v, "Runs"]} />
                <Bar dataKey="count" fill={BAR} radius={[4, 4, 0, 0]} maxBarSize={26} animationDuration={900} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <AsTable head={["Day", "Runs"]} rows={days.map((d) => [d.day, d.count])} />
        </section>

        <section className="card p-4">
          <h2 className="mb-3 text-lg font-semibold">Tool usage</h2>
          {tools.length === 0 ? (
            <p className="py-16 text-center text-gray-500">No tool calls yet.</p>
          ) : (
            <>
              <div role="img" aria-label="Bar chart of how many times each tool was used">
                <ResponsiveContainer width="100%" height={Math.max(160, tools.length * 44 + 40)}>
                  <BarChart data={tools} layout="vertical" margin={{ top: 8, right: 16, bottom: 0, left: 8 }}>
                    <SunsetDefs vertical />
                    <CartesianGrid stroke={GRID} horizontal={false} />
                    <XAxis type="number" allowDecimals={false} tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} />
                    <YAxis type="category" dataKey="tool" width={130} tick={AXIS} tickLine={false} axisLine={false} />
                    <Tooltip cursor={{ fill: "rgba(248,51,95,0.06)" }} contentStyle={TIP} formatter={(v) => [v, "Calls"]} />
                    <Bar dataKey="count" fill={BAR} radius={[0, 4, 4, 0]} maxBarSize={26} animationDuration={900} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <AsTable head={["Tool", "Calls"]} rows={tools.map((t) => [t.tool, t.count])} />
            </>
          )}
        </section>
      </div>

      <section className="card p-4">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold">Recent runs</h2>
          <Link href="/runs" className="text-sm font-medium text-brand-600 underline">All runs</Link>
        </div>
        {m.recent_runs.length === 0 ? (
          <p className="text-gray-500">No runs yet. Start one from the Agents page.</p>
        ) : (
          <table className="w-full text-left">
            <thead className="text-sm text-gray-500">
              <tr><th className="py-2 font-medium">Task</th><th className="font-medium">Agent</th><th className="font-medium">Status</th></tr>
            </thead>
            <tbody>
              {m.recent_runs.map((r) => (
                <tr key={r.id} className="border-t transition-colors hover:bg-brand-50/50">
                  <td className="py-2 pr-4"><Link href={`/runs/${r.id}`} className="font-medium text-brand-600 hover:underline">{r.task}</Link></td>
                  <td className="pr-4">{r.agent}</td>
                  <td><StatusBadge status={r.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}
