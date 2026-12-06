"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Agent, toolLabel } from "@/lib/agents";
import { Badge } from "@/components/ui/Badge";
import { Button, buttonClass } from "@/components/ui/Button";

export default function AgentsPage() {
  const [agents, setAgents] = useState<Agent[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Agent[]>("/agents")
      .then(setAgents)
      .catch((e: Error) => setError(e.message));
  }, []);

  async function remove(agent: Agent) {
    if (!confirm(`Delete "${agent.name}"? Its runs, documents and memory will be deleted too.`)) return;
    try {
      await api(`/agents/${agent.id}`, { method: "DELETE" });
      setAgents((list) => (list ?? []).filter((a) => a.id !== agent.id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not delete the agent");
    }
  }

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-3xl font-bold tracking-tight">Agents</h1>
        <Link href="/agents/new" className={buttonClass()}>New agent</Link>
      </div>

      {error && <p className="mb-4 text-clay-600">{error}</p>}
      {!agents && !error && <p className="text-gray-500">Loading...</p>}
      {agents && agents.length === 0 && (
        <div className="card p-8 text-center text-gray-500">
          You have no agents yet. Create your first one to get started.
        </div>
      )}

      {agents && agents.length > 0 && (
        <ul className="space-y-3">
          {agents.map((a) => (
            <li key={a.id} className="card card-hover flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <div className="font-display text-lg font-semibold">{a.name}</div>
                {a.schedule && <div className="text-xs text-gray-500">Scheduled: {a.schedule}</div>}
                <div className="mt-2 flex flex-wrap gap-1">
                  {a.tools.length === 0 && <span className="text-xs text-gray-400">No tools</span>}
                  {a.tools.map((t) => (
                    <Badge key={t} tone={a.permissions[t] === "blocked" ? "red" : a.permissions[t] === "ask" ? "amber" : "green"}>
                      {toolLabel(t)}
                    </Badge>
                  ))}
                </div>
              </div>
              <div className="flex gap-2">
                <Link href={`/runs/new?agent=${a.id}`} className={buttonClass()}>Run</Link>
                <Link href={`/agents/${a.id}`} className={buttonClass("secondary")}>Edit</Link>
                <Button variant="danger" onClick={() => remove(a)}>Delete</Button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
