"use client";
import Link from "next/link";
import { ChangeEvent, useEffect, useState } from "react";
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

// A contacts file from Excel or Google Sheets ("Save as CSV"): any column order, with or without a
// header row. The cell with an @ is the email; the first other filled cell is the name.
function csvToLines(text: string): { lines: string; rows: number; skipped: number } {
  const out: string[] = [];
  let skipped = 0;
  for (const row of text.replace(/^\uFEFF/, "").split(/\r?\n/)) {
    if (!row.trim()) continue;
    const cells = row.split(/[,;\t]/).map((c) => c.trim().replace(/^"|"$/g, "").trim());
    const email = cells.find((c) => c.includes("@"));
    if (!email) { skipped++; continue; }  // a header row or a row without an email
    const name = cells.find((c) => c && c !== email) ?? "";
    out.push(name ? `${email}, ${name}` : email);
  }
  return { lines: out.join("\n"), rows: out.length, skipped };
}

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
  // "Write an email": the user's own email (or an AI draft they edit) goes to the Outbox.
  const [toList, setToList] = useState("");
  const [brief, setBrief] = useState("");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [drafting, setDrafting] = useState(false);
  const [composeNote, setComposeNote] = useState("");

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

  async function loadFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setError("");
    if (file.size > 500_000) { setError("That file is too big (max 500 KB)."); return; }
    const r = csvToLines(await file.text());
    if (!r.rows) { setError("No email addresses found in that file."); return; }
    setLines(r.lines);
    setMessage(`Loaded ${r.rows} contact(s) from ${file.name}` + (r.skipped ? ` (${r.skipped} row(s) without an email skipped)` : "") +
      ". Check them, tick the box and press Add contacts.");
  }

  const pickedList = toList || lists[0]?.name || "";

  async function writeWithAi() {
    setDrafting(true);
    setError("");
    try {
      const d = await api<{ subject: string; body: string }>("/marketing/draft", { method: "POST", body: JSON.stringify({ brief }) });
      setSubject(d.subject);
      setBody(d.body);
      setComposeNote("Draft ready. Change anything you like, then save it to the Outbox.");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setDrafting(false);
    }
  }

  async function saveToOutbox() {
    setError("");
    try {
      await api("/marketing/outbox", { method: "POST", body: JSON.stringify({ list_name: pickedList, subject, body }) });
      const count = lists.find((l) => l.name === pickedList)?.subscribed ?? 0;
      setComposeNote(`Saved to the Outbox. Approve it there to send it to ${count} subscribed contact(s) in "${pickedList}".`);
      setSubject("");
      setBody("");
      setBrief("");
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
          Write an email yourself (or let AI draft it), or let an agent write one on a schedule. Every email waits in the
          Outbox until you approve it. Only then is it sent.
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
        <h2 className="mb-1 text-lg font-semibold">Write an email</h2>
        <p className="mb-4 text-sm text-gray-500">Goes to every subscribed contact in the list, after you approve it in the Outbox.</p>
        {lists.length === 0 ? (
          <p className="text-sm text-gray-500">Add contacts first (below), then write the email here.</p>
        ) : (
          <>
            <Field label="To list">
              <select className="w-full rounded-xl border border-gray-200 bg-white px-3 py-2 text-sm" value={pickedList}
                      onChange={(e) => setToList(e.target.value)}>
                {lists.map((l) => <option key={l.name} value={l.name}>{l.name} ({l.subscribed} subscribed)</option>)}
              </select>
            </Field>
            <Field label="Write with AI (optional)" hint="Say what the email is about; you can edit the draft before saving.">
              <div className="flex gap-2">
                <Input value={brief} maxLength={1000} placeholder="e.g. 20% off all notebooks this week, ends Sunday"
                       onChange={(e) => setBrief(e.target.value)} />
                <Button variant="secondary" className="shrink-0 whitespace-nowrap" disabled={drafting || brief.trim().length < 3} onClick={writeWithAi}>
                  {drafting ? "Writing..." : "Write with AI"}
                </Button>
              </div>
            </Field>
            <Field label="Subject">
              <Input value={subject} maxLength={150} onChange={(e) => setSubject(e.target.value)} />
            </Field>
            <Field label="Message" hint="{name} is replaced with each person's name. An unsubscribe link is added at the end.">
              <Textarea rows={7} value={body} maxLength={5000} placeholder={"Hi {name},\n\n..."} onChange={(e) => setBody(e.target.value)} />
            </Field>
            <Button disabled={!pickedList || !subject.trim() || !body.trim()} onClick={saveToOutbox}>Save to Outbox</Button>
          </>
        )}
        {composeNote && <p className="mt-3 text-sm text-gray-600">{composeNote}</p>}
      </section>

      <section className="card p-5">
        <h2 className="mb-3 text-lg font-semibold">Outbox — waiting for you ({waiting.length})</h2>
        {waiting.length === 0 ? (
          <p className="text-sm text-gray-500">Nothing waiting. Emails you save or agents write appear here.</p>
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
          <label className="mb-3 inline-block">
            <input type="file" accept=".csv,.txt" className="hidden" onChange={loadFile} />
            <span className="inline-block cursor-pointer rounded-xl bg-gray-100 px-4 py-2 text-sm font-medium text-gray-800 hover:bg-gray-200">
              Upload a CSV file
            </span>
            <span className="ml-2 text-xs text-gray-500">From Excel or Sheets: a column of emails, names optional.</span>
          </label>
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
