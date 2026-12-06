"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { AuditEvent, isAlert, timeAgo } from "@/lib/audit";

const POLL_MS = 8000;
const READ_KEY = "agentos.alerts.read";
const icon = {
  bell: "M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10.3 21a1.94 1.94 0 0 0 3.4 0",
  error: "M12 9v4m0 4h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0",
  ask: "M12 3l8 4v5c0 5-3.5 8-8 9-4.5-1-8-4-8-9V7z",
};

function Svg({ d, className = "h-5 w-5" }: { d: string; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth={1.8}
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={d} /></svg>
  );
}

function readIds(): Set<string> {
  if (typeof window === "undefined") return new Set();
  try { return new Set(JSON.parse(localStorage.getItem(READ_KEY) || "[]")); } catch { return new Set(); }
}
function saveReadIds(ids: Set<string>) {
  try { localStorage.setItem(READ_KEY, JSON.stringify([...ids].slice(-300))); } catch { /* storage full or blocked */ }
}

const tone = (e: AuditEvent) =>
  e.level === "error"
    ? { ring: "border-clay-200", bg: "bg-clay-50 text-clay-600", d: icon.error }
    : { ring: "border-blush-200", bg: "bg-blush-50 text-blush-600", d: icon.ask };

/**
 * Alert system: checks the audit log every few seconds. A failed step, a failed run or an
 * approval request shows up as a pop-up, counts on the bell, and (if allowed) as a desktop
 * notification, so you notice it even in another tab.
 */
export default function Alerts() {
  const [alerts, setAlerts] = useState<AuditEvent[]>([]);
  const router = useRouter();
  const [read, setRead] = useState<Set<string>>(readIds);
  const [toasts, setToasts] = useState<AuditEvent[]>([]);
  const [open, setOpen] = useState(false);
  const [permission, setPermission] = useState<NotificationPermission | "unsupported">(() =>
    typeof Notification === "undefined" ? "unsupported" : Notification.permission);
  const seen = useRef<Set<string> | null>(null);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const show = (events: AuditEvent[]) => {
      setAlerts(events);
      if (seen.current === null) {
        seen.current = new Set(events.map((e) => e.id)); // first look: no pop-ups for old news
        return;
      }
      const fresh = events.filter((e) => !seen.current!.has(e.id)).reverse();
      fresh.forEach((e) => seen.current!.add(e.id));
      if (!fresh.length) return;
      setToasts((t) => [...t, ...fresh].slice(-4));
      fresh.forEach((e) => window.setTimeout(() => setToasts((t) => t.filter((x) => x.id !== e.id)), 7000));
      if (typeof Notification !== "undefined" && Notification.permission === "granted") {
        for (const e of fresh) {
          const n = new Notification(`AgentOS: ${e.title}`, { body: `${e.agent} · ${e.task}`, icon: "/logo.svg", tag: e.id });
          n.onclick = () => { window.focus(); router.push(`/runs/${e.run_id}`); };
        }
      }
    };
    const poll = () =>
      api<AuditEvent[]>("/audit?level=warning,error&limit=40")
        .then((events) => show(events.filter(isAlert)))
        .catch(() => {}); // server busy or restarting; try again next time
    poll();
    const t = window.setInterval(poll, POLL_MS);
    return () => window.clearInterval(t);
  }, [router]);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", esc); };
  }, [open]);

  const unread = alerts.filter((e) => !read.has(e.id)).length;
  const markAllRead = () => {
    const next = new Set([...read, ...alerts.map((e) => e.id)]);
    setRead(next);
    saveReadIds(next);
  };
  const askPermission = async () => {
    if (typeof Notification === "undefined") return;
    setPermission(await Notification.requestPermission());
  };

  return (
    <>
      <div ref={box} className="relative">
        <button onClick={() => setOpen((o) => !o)} aria-label={`Alerts${unread ? `, ${unread} new` : ""}`}
                className="relative rounded-xl p-2 text-white transition-colors hover:bg-white/10 lg:border lg:border-gray-200 lg:bg-white/80 lg:text-gray-700 lg:shadow-sm lg:hover:bg-white">
          <Svg d={icon.bell} />
          {unread > 0 && (
            <span className="bg-sunset absolute -right-1 -top-1 flex h-5 min-w-5 items-center justify-center rounded-full px-1 text-[11px] font-bold text-white ring-2 ring-white">
              {unread > 9 ? "9+" : unread}
            </span>
          )}
        </button>
        {open && (
          <div className="animate-rise absolute right-0 top-12 z-50 w-[22rem] max-w-[calc(100vw-2rem)] overflow-hidden rounded-2xl border border-gray-200 bg-white text-gray-900 shadow-2xl">
            <div className="flex items-center justify-between border-b border-gray-100 px-4 py-3">
              <div className="font-display font-semibold">Alerts</div>
              {unread > 0 && (
                <button onClick={markAllRead} className="text-xs font-semibold text-brand-600 hover:underline">Mark all read</button>
              )}
            </div>
            {permission === "default" && (
              <button onClick={askPermission}
                      className="flex w-full items-center gap-2 border-b border-gray-100 bg-brand-50/60 px-4 py-2.5 text-left text-xs font-semibold text-brand-700 hover:bg-brand-50">
                <Svg d={icon.bell} className="h-4 w-4" /> Turn on desktop alerts for failures and approvals
              </button>
            )}
            <ul className="max-h-96 overflow-y-auto">
              {alerts.length === 0 && (
                <li className="px-4 py-8 text-center text-sm text-gray-500">Nothing needs your attention.</li>
              )}
              {alerts.slice(0, 12).map((e) => {
                const t = tone(e);
                return (
                  <li key={e.id}>
                    <Link href={`/runs/${e.run_id}`} onClick={() => setOpen(false)}
                          className="flex gap-3 px-4 py-3 transition-colors hover:bg-gray-50">
                      <span className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${t.bg}`}>
                        <Svg d={t.d} className="h-4 w-4" />
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="flex items-center gap-2 text-sm font-semibold">
                          <span className="truncate">{e.title}</span>
                          {!read.has(e.id) && <span className="h-2 w-2 shrink-0 rounded-full bg-brand-500" />}
                        </span>
                        <span className="block truncate text-xs text-gray-500">{e.agent} · {e.task}</span>
                        {e.detail && <span className="mt-0.5 block truncate text-xs text-gray-600">{e.detail}</span>}
                        <span className="text-[11px] text-gray-400">Run #{e.run_id} · {timeAgo(e.at)}</span>
                      </span>
                    </Link>
                  </li>
                );
              })}
            </ul>
            <Link href="/audit" onClick={() => setOpen(false)}
                  className="block border-t border-gray-100 px-4 py-2.5 text-center text-sm font-semibold text-brand-600 hover:bg-gray-50">
              Open audit log
            </Link>
          </div>
        )}
      </div>

      {/* Pop-ups, bottom right. */}
      <div className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-[22rem] max-w-[calc(100vw-2rem)] flex-col gap-2" aria-live="polite">
        {toasts.map((e) => {
          const t = tone(e);
          return (
            <Link key={e.id} href={`/runs/${e.run_id}`}
                  className={`animate-rise pointer-events-auto flex gap-3 rounded-2xl border ${t.ring} bg-white p-3.5 text-gray-900 shadow-2xl transition-transform hover:-translate-y-0.5`}>
              <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full ${t.bg}`}>
                <Svg d={t.d} className="h-4 w-4" />
              </span>
              <span className="min-w-0">
                <span className="block text-sm font-semibold">{e.title}</span>
                <span className="block truncate text-xs text-gray-500">{e.agent} · {e.task}</span>
                {e.detail && <span className="block truncate text-xs text-gray-600">{e.detail}</span>}
              </span>
            </Link>
          );
        })}
      </div>
    </>
  );
}
