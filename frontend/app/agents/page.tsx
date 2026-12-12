"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Agent, AgentTemplate, TemplateList, toolLabel } from "@/lib/agents";
import { Badge } from "@/components/ui/Badge";
import { Button, buttonClass } from "@/components/ui/Button";

export default function AgentsPage() {
  const [agents, setAgents] = useState<Agent[] | null>(null);
  const [error, setError] = useState("");
  const [templates, setTemplates] = useState<AgentTemplate[]>([]);

  useEffect(() => {
    api<Agent[]>("/agents")
      .then(setAgents)
      .catch((e: Error) => setError(e.message));
    api<TemplateList>("/agent-templates")
      .then((list) => setTemplates(list.templates))
      .catch(() => {}); // the page still works without templates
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

      {templates.length > 0 && (
        <section className="mb-8">
          <h2 className="mb-1 text-lg font-semibold">Start from a template</h2>
          <p className="mb-3 text-sm text-gray-500">A ready-made agent with the right tools. You can change it before saving.</p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {templates.map((t) => (
              <Link key={t.id} href={`/agents/new?template=${t.id}`} className="card card-hover flex flex-col p-4">
                <span className="font-display font-semibold">{t.name}</span>
                <span className="mt-1 flex-1 text-xs text-gray-500">{t.summary}</span>
                <span className="mt-3 text-xs text-gray-400">{Object.keys(t.tools).map(toolLabel).join(" · ")}</span>
              </Link>
            ))}
          </div>
        </section>
      )}
      {!agents && !error && <p className="text-gray-500">Loading...</p>}
      {agents && agents.length === 0 && (
        <div className="card p-8 text-center text-gray-500">
          You have no agents yet. Pick a template above, or create your own.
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
                <Link href={`/chat?agent=${a.id}`} className={buttonClass()}>Chat</Link>
                <Link href={`/runs/new?agent=${a.id}`} className={buttonClass("secondary")}>Run</Link>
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
