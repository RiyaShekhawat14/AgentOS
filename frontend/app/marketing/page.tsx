"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { parseUtc } from "@/lib/runs";
import { Badge, type Tone } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Field, Input, Textarea } from "@/components/ui/Field";

type Status = { ready: boolean; provider: string | null; sender: string | null; error: string | null };
type List = { name: string; contacts: number; subscribed: number };
type Contact = { id: number; list_name: string; email: string; name: string; subscribed: boolean };
type Email = {
  id: number;
  list_name: string;
  subject: string;
  body: string;
  status: string;
  agent_id: number | null;
  sent_count: number;
  error: string | null;
  created: string | null;
};

const STATUS_TONE: Record<string, Tone> = { pending: "amber", sending: "blue", sent: "green", rejected: "gray", failed: "red" };

const EXAMPLE_TASK =
  'Write a short, friendly marketing email for the list "customers" about this week\'s offer. ' +
  'Start with "Hi {name},". Then add it to the Outbox with the queue_email tool.';

function OutboxItem({ item, onChange, onError }: { item: Email; onChange: () => void; onError: (m: string) => void }) {
  const [editing, setEditing] = useState(false);
  const [subject, setSubject] = useState(item.subject);
  const [body, setBody] = useState(item.body);
  const [busy, setBusy] = useState(false);

  async function act(path: string, init: RequestInit, confirmText?: string) {
    if (confirmText && !confirm(confirmText)) return;
    setBusy(true);
    onError("");
    try {
      await api(`/marketing/outbox/${item.id}${path}`, init);
      setEditing(false);
      onChange();
    } catch (e) {
      onError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="rounded-xl border border-gray-200 bg-white/70 p-4">
      <div className="mb-2 flex flex-wrap items-center gap-2 text-xs text-gray-500">
        <Badge tone={STATUS_TONE[item.status] ?? "gray"}>{item.status}</Badge>
        <span>to list <b className="text-gray-700">{item.list_name}</b></span>
        {item.status === "sent" && <span>· sent to {item.sent_count}</span>}
        {item.created && <span>· {parseUtc(item.created).toLocaleString()}</span>}
      </div>
      {editing ? (
        <>
          <Field label="Subject"><Input value={subject} maxLength={150} onChange={(e) => setSubject(e.target.value)} /></Field>
          <Field label="Body" hint="{name} becomes each person's name.">
            <Textarea rows={8} value={body} maxLength={5000} onChange={(e) => setBody(e.target.value)} />
          </Field>
        </>
      ) : (
        <>
          <p className="font-semibold">{item.subject}</p>
          <p className="mt-1 whitespace-pre-line text-sm text-gray-700">{item.body}</p>
        </>
      )}
      {item.error && <p className="mt-2 text-sm text-clay-700">{item.error}</p>}
      {item.status === "pending" && (
        <div className="mt-3 flex flex-wrap gap-2">
          {editing ? (
            <>
              <Button disabled={busy} onClick={() => act("", { method: "PATCH", body: JSON.stringify({ subject, body }) })}>Save</Button>
              <Button variant="secondary" onClick={() => setEditing(false)}>Cancel</Button>
            </>
          ) : (
            <>
              <Button disabled={busy} onClick={() => act("/approve", { method: "POST" }, `Send this email to everyone subscribed to "${item.list_name}"?`)}>
                {busy ? "Sending..." : "Approve & send"}
              </Button>
              <Button variant="secondary" onClick={() => setEditing(true)}>Edit</Button>
              <Button variant="danger" disabled={busy} onClick={() => act("/reject", { method: "POST" })}>Reject</Button>
            </>
          )}
        </div>
      )}
    </li>
  );
}

export default function MarketingPage() {
  const [status, setStatus] = useState<Status | null>(null);
  const [lists, setLists] = useState<List[]>([]);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [outbox, setOutbox] = useState<Email[]>([]);
  const [listName, setListName] = useState("customers");
  const [lines, setLines] = useState("");
  const [consent, setConsent] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const load = () =>
    Promise.all([
      api<Status>("/marketing/status").then(setStatus),
      api<List[]>("/marketing/lists").then(setLists),
      api<Contact[]>("/marketing/contacts").then(setContacts),
      api<Email[]>("/marketing/outbox").then(setOutbox),
    ]).catch((e) => setError(errorMessage(e)));
  useEffect(() => { load(); }, []);

  async function addContacts() {
    setError("");
    setMessage("");
    try {
      const r = await api<{ added: number; errors: string[] }>("/marketing/contacts/import", {
        method: "POST",
        body: JSON.stringify({ list_name: listName, lines, consent }),
      });
      setMessage(`Added ${r.added} contact(s).` + (r.errors.length ? ` Skipped: ${r.errors.join("; ")}` : ""));
      setLines("");
      load();
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  async function removeContact(id: number) {
    try {
      await api(`/marketing/contacts/${id}`, { method: "DELETE" });
      load();
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  const waiting = outbox.filter((e) => e.status === "pending");
  const history = outbox.filter((e) => e.status !== "pending");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Marketing emails</h1>
        <p className="text-sm text-gray-500">
          An agent writes the email on a schedule. It waits in the Outbox until you approve it. Only then is it sent.
        </p>
      </div>

      {status && (
        <div className="card p-4 text-sm">
          {status.ready ? (
            <p>Email sending is ready <Badge tone="green">{status.provider}</Badge> from <b>{status.sender}</b></p>
          ) : (
            <p className="text-clay-700">Email sending is not set up yet: {status.error} You can still add contacts and let agents fill the Outbox.</p>
          )}
        </div>
      )}
      {error && <p className="text-sm text-clay-700">{error}</p>}

      <section className="card p-5">
        <h2 className="mb-3 text-lg font-semibold">Outbox — waiting for you ({waiting.length})</h2>
        {waiting.length === 0 ? (
          <p className="text-sm text-gray-500">Nothing waiting. Emails written by agents appear here.</p>
        ) : (
          <ul className="space-y-3">
            {waiting.map((e) => <OutboxItem key={e.id} item={e} onChange={load} onError={setError} />)}
          </ul>
        )}
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card p-5">
          <h2 className="mb-3 text-lg font-semibold">Add contacts</h2>
          <Field label="List name" hint="Letters, numbers, - and _ only.">
            <Input value={listName} onChange={(e) => setListName(e.target.value)} />
          </Field>
          <Field label="Contacts" hint='One per line: "email, name". Name is optional.'>
            <Textarea rows={5} value={lines} placeholder={"asha@example.com, Asha\nravi@example.com"} onChange={(e) => setLines(e.target.value)} />
          </Field>
          <label className="mb-4 flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            These people agreed to get marketing emails from us.
          </label>
          <Button disabled={!consent || !lines.trim() || !listName.trim()} onClick={addContacts}>Add contacts</Button>
          {message && <p className="mt-3 text-sm text-gray-600">{message}</p>}
        </section>

        <section className="card p-5">
          <h2 className="mb-3 text-lg font-semibold">Send it every day</h2>
          <ol className="list-decimal space-y-2 pl-5 text-sm text-gray-700">
            <li>On <Link href="/agents" className="text-brand-600 underline">Agents</Link>, give an agent the <b>Email to list (Outbox)</b> tool.</li>
            <li>On <Link href="/schedule" className="text-brand-600 underline">Schedule</Link>, run it every day with a task like:</li>
          </ol>
          <pre className="mt-3 whitespace-pre-wrap rounded-xl bg-gray-50 p-3 text-xs text-gray-700">{EXAMPLE_TASK}</pre>
          <p className="mt-3 text-xs text-gray-500">Every email has an unsubscribe link. People who unsubscribe are skipped.</p>
        </section>
      </div>

      <section className="card p-5">
        <h2 className="mb-3 text-lg font-semibold">Lists</h2>
        {lists.length === 0 ? (
          <p className="text-sm text-gray-500">No contacts yet.</p>
        ) : (
          <div className="space-y-4">
            {lists.map((l) => (
              <div key={l.name}>
                <p className="mb-1 text-sm font-semibold">{l.name} <span className="font-normal text-gray-500">· {l.subscribed} of {l.contacts} subscribed</span></p>
                <ul className="divide-y divide-gray-100 text-sm">
                  {contacts.filter((c) => c.list_name === l.name).map((c) => (
                    <li key={c.id} className="flex items-center justify-between py-1.5">
                      <span>{c.email}{c.name && <span className="text-gray-500"> · {c.name}</span>} {!c.subscribed && <Badge>unsubscribed</Badge>}</span>
                      <button className="text-xs text-clay-600 hover:underline" onClick={() => removeContact(c.id)}>Remove</button>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </section>

      {history.length > 0 && (
        <section className="card p-5">
          <h2 className="mb-3 text-lg font-semibold">History</h2>
          <ul className="space-y-3">
            {history.map((e) => <OutboxItem key={e.id} item={e} onChange={load} onError={setError} />)}
          </ul>
        </section>
      )}
    </div>
  );
}
