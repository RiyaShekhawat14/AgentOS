"use client";
import Link from "next/link";
import { ChangeEvent, useEffect, useRef, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { toolLabel } from "@/lib/agents";
import { isActive } from "@/lib/runs";
import { useAgents } from "@/lib/useAgents";
import { AgentSelect } from "@/components/AgentSelect";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Field";
import { Markdown } from "@/components/Markdown";

type ChatItem = { id: number; agent_id: number; agent_name: string | null; title: string };
// run_id: a teammate agent's steps (helper) belong to its own run; agent: who ask_agent asked.
type TurnStep = { id: number; run_id?: number; tool: string; status: string; ms: number; helper?: string; agent?: string };
type Turn = {
  id: number;
  message: string;
  run_id: number;
  status: string | null;
  reply: string | null;
  error: string | null;
  tools: string[];
  steps?: TurnStep[];
};
type ChatDetail = ChatItem & { turns: Turn[] };

const POLL_MS = 2000;
const FILE_TYPES = ".csv,.pdf,.docx,.txt,.md,.py,.js,.ts,.tsx,.jsx,.java,.c,.cpp,.html,.css,.sql,.json,.sh"; // the same list the agent files API accepts

const STEP_ICON: Record<string, string> = {
  running: "⏳", waiting_approval: "✋", done: "✅", failed: "⚠️", blocked: "⛔", rejected: "✖️",
};
const STEP_TEXT: Record<string, string> = {
  running: "working...", waiting_approval: "needs your approval", done: "done",
  failed: "failed", blocked: "not allowed", rejected: "rejected",
};

// What the agent did in this turn, live while it runs. Steps that wait for approval get buttons here.
function Steps({ turn, onDecide }: { turn: Turn; onDecide: (step: TurnStep, approve: boolean) => void }) {
  if (!turn.steps?.length) return null;
  return (
    <ul className="mb-2 space-y-1 text-xs text-gray-600">
      {turn.steps.map((s) => (
        <li key={s.id} className="flex flex-wrap items-center gap-2">
          <span aria-hidden>{STEP_ICON[s.status] ?? "•"}</span>
          <span className="font-medium">
            {s.helper && <span className="font-normal text-gray-500">↳ {s.helper} · </span>}
            {toolLabel(s.tool)}{s.agent && ` → ${s.agent}`}
          </span>
          <span className="text-gray-400">
            {s.tool === "self_check" && s.status === "failed" ? "found a problem, fixing it" : STEP_TEXT[s.status] ?? s.status}
            {s.status === "done" && s.ms > 0 && ` · ${(s.ms / 1000).toFixed(1)}s`}
          </span>
          {s.status === "waiting_approval" && (
            <span className="flex gap-1">
              <Button className="!px-2 !py-0.5 text-xs" onClick={() => onDecide(s, true)}>Approve</Button>
              <Button variant="danger" className="!px-2 !py-0.5 text-xs" onClick={() => onDecide(s, false)}>Reject</Button>
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}

function AgentReply({ turn }: { turn: Turn }) {
  if (turn.status === "waiting_approval") return <p className="text-sm text-gray-600">Waiting for your approval above.</p>;
  if (turn.status === "running") return <p className="animate-pulse text-sm text-gray-500">Thinking...</p>;
  if (turn.status === "failed") return <p className="text-sm text-clay-700">{turn.error ?? "The run failed."}</p>;
  return turn.reply ? <Markdown text={turn.reply} className="text-sm" /> : <p className="text-sm">(no reply)</p>;
}

export default function ChatPage() {
  const { agents, error: agentsError } = useAgents();
  const [chats, setChats] = useState<ChatItem[]>([]);
  const [chat, setChat] = useState<ChatDetail | null>(null);
  const [pickedAgent, setPickedAgent] = useState<number | null>(null);
  const agentId = pickedAgent ?? agents?.[0]?.id ?? null;
  const [message, setMessage] = useState("");
  const [attached, setAttached] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const bottom = useRef<HTMLDivElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const startedFromLink = useRef(false);

  const loadList = () => api<ChatItem[]>("/chats").then(setChats).catch((e) => setError(errorMessage(e)));
  useEffect(() => { loadList(); }, []);

  async function open(id: number) {
    setError("");
    setAttached([]);
    setChat(null);  // nothing can be sent to the old chat while the new one loads
    try {
      setChat(await api<ChatDetail>(`/chats/${id}`));
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  async function newChat(forAgent: number | null = agentId) {
    if (forAgent === null) return;
    setChat(null);  // nothing can be sent to the old chat while the new one is created
    try {
      const c = await api<ChatItem>("/chats", { method: "POST", body: JSON.stringify({ agent_id: forAgent }) });
      setError("");
      setAttached([]);
      await loadList();
      setPickedAgent(forAgent);
      setChat({ ...c, turns: [] });
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  // /chat?agent=5 (the Chat button on the Agents page) opens a new chat with that agent.
  useEffect(() => {
    if (startedFromLink.current || !agents) return;
    const wanted = Number(new URLSearchParams(window.location.search).get("agent"));
    if (!wanted || !agents.some((a) => a.id === wanted)) return;
    const timer = setTimeout(() => {
      startedFromLink.current = true;
      window.history.replaceState(null, "", "/chat");
      newChat(wanted);
    }, 0);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [agents]);

  // While the agent is answering, check again every 2 seconds.
  const answering = chat?.turns.some((t) => t.status !== null && isActive(t.status)) ?? false;
  const refresh = () => {
    // A late answer for a chat the user has left must not replace the open one.
    if (chat) api<ChatDetail>(`/chats/${chat.id}`)
      .then((fresh) => setChat((open) => (open?.id === fresh.id ? fresh : open))).catch(() => {});
  };
  useEffect(() => {
    if (!chat || !answering) return;
    const timer = setTimeout(refresh, POLL_MS);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chat, answering]);

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth" }); }, [chat?.turns.length, answering]);

  // Files go to the agent's files, where its tools (resume reader, CSV reader...) can read them.
  async function attach(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file || !chat) return;
    setUploading(true);
    setError("");
    try {
      const form = new FormData();
      form.append("file", file);
      const saved = await api<{ name: string }>(`/agents/${chat.agent_id}/files`, { method: "POST", body: form });
      setAttached((list) => [...new Set([...list, saved.name])]);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setUploading(false);
    }
  }

  // again: the message of a failed turn, sent once more as it was (with its file note).
  async function send(again?: string) {
    if (!chat || (!again && !message.trim())) return;
    const sentTo = chat.id;
    const files = attached.length ? `\n\n(Attached files: ${attached.join(", ")}. Use these file names with your tools.)` : "";
    const text = again ?? message.trim() + files;
    setBusy(true);
    setError("");
    try {
      const turn = await api<Turn>(`/chats/${chat.id}/messages`, {
        method: "POST",
        body: JSON.stringify({ message: text }),
      });
      setChat((open) => (open?.id === sentTo ? { ...open, turns: [...open.turns, turn] } : open));
      if (!again) {
        setMessage("");
        setAttached([]);
      }
      if (chat.turns.length === 0) loadList();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  async function decide(turn: Turn, step: TurnStep, approve: boolean) {
    setError("");
    try {
      await api(`/runs/${step.run_id ?? turn.run_id}/steps/${step.id}/${approve ? "approve" : "reject"}`, { method: "POST" });
      refresh();
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  // Stop button: ends the run that is answering now (the same as Stop on the Runs page).
  async function stop() {
    const turn = chat?.turns.find((t) => t.status !== null && isActive(t.status));
    if (!turn) return;
    setError("");
    try {
      await api(`/runs/${turn.run_id}/stop`, { method: "POST" });
    } catch (e) {
      setError(errorMessage(e));
    }
    refresh();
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
        Talk to an agent. It uses only its own tools, and risky steps wait for your approval right here.
        No agent yet? <Link href="/agents" className="text-brand-600 underline">Start from a template</Link>.
      </p>
      {agentsError && <p className="mb-4 text-clay-700">{agentsError}</p>}
      {error && <p className="mb-4 text-clay-700" role="alert">{error}</p>}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 md:grid-cols-[260px_minmax(0,1fr)]">
        <aside className="card h-fit p-4">
          {agents && (
            <>
              <AgentSelect agents={agents} value={agentId} onChange={setPickedAgent} />
              {agents.length > 0 && <Button className="mb-4 w-full" onClick={() => newChat()}>New chat</Button>}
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
                {chat.turns.length === 0 && (
                  <p className="text-sm text-gray-500">Say hello, or give the agent a task. Use 📎 to attach a resume, job description or CSV file.</p>
                )}
                {chat.turns.map((t, i) => (
                  <div key={t.id} className="space-y-2">
                    <div className="ml-auto max-w-[80%] rounded-2xl rounded-br-sm bg-brand-50 px-4 py-2 text-sm text-gray-900">
                      <p className="whitespace-pre-line">{t.message}</p>
                    </div>
                    <div className="max-w-[85%] rounded-2xl rounded-bl-sm bg-gray-50 px-4 py-2 text-gray-900">
                      <Steps turn={t} onDecide={(s, ok) => decide(t, s, ok)} />
                      <AgentReply turn={t} />
                      {t.status === "failed" && i === chat.turns.length - 1 && !answering && (
                        <button className="mt-1 text-xs font-medium text-brand-600 underline disabled:opacity-50"
                                disabled={busy} onClick={() => send(t.message)}>Try again</button>
                      )}
                      {t.tools.length > 0 && (
                        <p className="mt-1 text-xs text-gray-500">
                          <Link href={`/runs/${t.run_id}`} className="underline">See full run</Link>
                        </p>
                      )}
                    </div>
                  </div>
                ))}
                <div ref={bottom} />
              </div>
              {attached.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {attached.map((name) => (
                    <span key={name} className="inline-flex items-center gap-1 rounded-full bg-gray-100 px-3 py-1 text-xs">
                      📎 {name}
                      <button aria-label={`Remove ${name}`} className="text-gray-400 hover:text-clay-600"
                              onClick={() => setAttached((list) => list.filter((n) => n !== name))}>✕</button>
                    </span>
                  ))}
                </div>
              )}
              <div className="mt-3 flex items-end gap-2 border-t border-gray-100 pt-3">
                <input ref={fileInput} type="file" accept={FILE_TYPES} className="hidden" onChange={attach} />
                <Button variant="secondary" aria-label="Attach a file" title="Attach a file (max 5 MB)"
                        disabled={uploading || answering} onClick={() => fileInput.current?.click()}>
                  {uploading ? "..." : "📎"}
                </Button>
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
                {answering
                  ? <Button variant="danger" onClick={stop}>Stop</Button>
                  : <Button disabled={busy || uploading || !message.trim()} onClick={() => send()}>Send</Button>}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
