"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { isActive } from "@/lib/runs";
import { useAgents } from "@/lib/useAgents";
import { AgentSelect } from "@/components/AgentSelect";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Field";

type ChatItem = { id: number; agent_id: number; agent_name: string | null; title: string };
type Turn = {
  id: number;
  message: string;
  run_id: number;
  status: string | null;
  reply: string | null;
  error: string | null;
  tools: string[];
};
type ChatDetail = ChatItem & { turns: Turn[] };

const POLL_MS = 2000;

function AgentReply({ turn }: { turn: Turn }) {
  if (turn.status === "waiting_approval") {
    return (
      <p className="text-sm">
        Waiting for your approval.{" "}
        <Link href={`/runs/${turn.run_id}`} className="font-medium text-brand-600 underline">Open run #{turn.run_id}</Link>
      </p>
    );
  }
  if (turn.status === "running") return <p className="animate-pulse text-sm text-gray-500">Thinking...</p>;
  if (turn.status === "failed") return <p className="text-sm text-clay-700">{turn.error ?? "The run failed."}</p>;
  return <p className="whitespace-pre-line text-sm">{turn.reply ?? "(no reply)"}</p>;
}

export default function ChatPage() {
  const { agents, error: agentsError } = useAgents();
  const [chats, setChats] = useState<ChatItem[]>([]);
  const [chat, setChat] = useState<ChatDetail | null>(null);
  const [pickedAgent, setPickedAgent] = useState<number | null>(null);
  const agentId = pickedAgent ?? agents?.[0]?.id ?? null;
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const bottom = useRef<HTMLDivElement>(null);

  const loadList = () => api<ChatItem[]>("/chats").then(setChats).catch((e) => setError(errorMessage(e)));
  useEffect(() => { loadList(); }, []);

  async function open(id: number) {
    setError("");
    try {
      setChat(await api<ChatDetail>(`/chats/${id}`));
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  // While the agent is answering, check again every 2 seconds.
  const answering = chat?.turns.some((t) => t.status !== null && isActive(t.status)) ?? false;
  useEffect(() => {
    if (!chat || !answering) return;
    const timer = setTimeout(() => { api<ChatDetail>(`/chats/${chat.id}`).then(setChat).catch(() => {}); }, POLL_MS);
    return () => clearTimeout(timer);
  }, [chat, answering]);

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth" }); }, [chat?.turns.length, answering]);

  async function newChat() {
    if (agentId === null) return;
    setError("");
    try {
      const c = await api<ChatItem>("/chats", { method: "POST", body: JSON.stringify({ agent_id: agentId }) });
      await loadList();
      setChat({ ...c, turns: [] });
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  async function send() {
    if (!chat || !message.trim()) return;
    setBusy(true);
    setError("");
    try {
      const turn = await api<Turn>(`/chats/${chat.id}/messages`, { method: "POST", body: JSON.stringify({ message }) });
      setChat({ ...chat, turns: [...chat.turns, turn] });
      setMessage("");
      if (chat.turns.length === 0) loadList();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: number) {
    if (!confirm("Delete this chat? Its runs stay on the Runs page.")) return;
    try {
      await api(`/chats/${id}`, { method: "DELETE" });
      if (chat?.id === id) setChat(null);
      loadList();
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  return (
    <div className="max-w-5xl">
      <h1 className="mb-1 text-3xl font-bold tracking-tight">Chat</h1>
      <p className="mb-6 text-sm text-gray-500">
        Talk to an agent. Every message is a normal run, so the agent can use its tools and risky steps still
        wait for your approval.
      </p>
      {agentsError && <p className="mb-4 text-clay-700">{agentsError}</p>}
      {error && <p className="mb-4 text-clay-700" role="alert">{error}</p>}

      <div className="grid gap-6 md:grid-cols-[260px_1fr]">
        <aside className="card h-fit p-4">
          {agents && (
            <>
              <AgentSelect agents={agents} value={agentId} onChange={setPickedAgent} />
              {agents.length > 0 && <Button className="mb-4 w-full" onClick={newChat}>New chat</Button>}
            </>
          )}
          <ul className="space-y-1">
            {chats.map((c) => (
              <li key={c.id} className={`group flex items-center gap-2 rounded-lg px-2 py-1.5 ${chat?.id === c.id ? "bg-gray-100" : "hover:bg-gray-50"}`}>
                <button className="min-w-0 flex-1 text-left" onClick={() => open(c.id)}>
                  <span className="block truncate text-sm font-medium">{c.title}</span>
                  <span className="block truncate text-xs text-gray-500">{c.agent_name}</span>
                </button>
                <button aria-label="Delete chat" className="text-xs text-gray-400 hover:text-clay-600" onClick={() => remove(c.id)}>✕</button>
              </li>
            ))}
            {chats.length === 0 && <li className="text-sm text-gray-500">No chats yet.</li>}
          </ul>
        </aside>

        <section className="card flex min-h-[480px] flex-col p-4">
          {!chat ? (
            <p className="m-auto text-sm text-gray-500">Start a new chat or open one from the list.</p>
          ) : (
            <>
              <div className="mb-3 flex items-center gap-2 border-b border-gray-100 pb-3">
                <h2 className="truncate font-semibold">{chat.title}</h2>
                <Badge>{chat.agent_name}</Badge>
              </div>
              <div className="flex-1 space-y-4 overflow-y-auto pr-1">
                {chat.turns.length === 0 && <p className="text-sm text-gray-500">Say hello, or give the agent a task.</p>}
                {chat.turns.map((t) => (
                  <div key={t.id} className="space-y-2">
                    <div className="ml-auto max-w-[80%] rounded-2xl rounded-br-sm bg-brand-50 px-4 py-2 text-sm text-gray-900">
                      <p className="whitespace-pre-line">{t.message}</p>
                    </div>
                    <div className="max-w-[85%] rounded-2xl rounded-bl-sm bg-gray-50 px-4 py-2 text-gray-900">
                      <AgentReply turn={t} />
                      {t.tools.length > 0 && (
                        <p className="mt-1 text-xs text-gray-500">
                          Used: {[...new Set(t.tools)].join(", ")} ·{" "}
                          <Link href={`/runs/${t.run_id}`} className="underline">see steps</Link>
                        </p>
                      )}
                    </div>
                  </div>
                ))}
                <div ref={bottom} />
              </div>
              <div className="mt-3 flex items-end gap-2 border-t border-gray-100 pt-3">
                <Textarea
                  rows={2}
                  value={message}
                  placeholder={answering ? "Wait for the agent to answer..." : "Type a message. Enter to send, Shift+Enter for a new line."}
                  disabled={answering}
                  onChange={(e) => setMessage(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
                  }}
                />
                <Button disabled={busy || answering || !message.trim()} onClick={send}>Send</Button>
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
