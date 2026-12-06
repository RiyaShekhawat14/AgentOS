import { parseUtc } from "@/lib/runs";

export type AuditLevel = "info" | "success" | "warning" | "error";
export type AuditKind = "run" | "plan" | "tool" | "approval" | "result";

export type AuditEvent = {
  id: string;
  at: string | null;
  approx: boolean; // step times are worked out from the run's start, so they are close, not exact
  kind: AuditKind;
  level: AuditLevel;
  title: string;
  detail: string;
  run_id: number;
  task: string;
  agent_id: number;
  agent: string;
  step_id: number | null;
  tool: string | null;
  input: unknown;
  output: unknown;
  ms: number | null;
};

/** Things worth interrupting you for: anything that failed or was blocked, and approval requests. */
export const isAlert = (e: AuditEvent) =>
  e.level === "error" || (e.kind === "tool" && e.level === "warning") || e.id.endsWith("-ask");

export function timeAgo(iso: string | null, now = Date.now()): string {
  if (!iso) return "";
  const s = Math.max(0, Math.round((now - parseUtc(iso).getTime()) / 1000));
  if (s < 45) return "just now";
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  return parseUtc(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

export const LEVEL_STYLE: Record<AuditLevel, { dot: string; badge: string; label: string }> = {
  info: { dot: "bg-butter-400", badge: "bg-butter-50 text-butter-800 ring-butter-200", label: "Info" },
  success: { dot: "bg-leaf-500", badge: "bg-leaf-50 text-leaf-800 ring-leaf-200", label: "Done" },
  warning: { dot: "bg-blush-400", badge: "bg-blush-50 text-blush-800 ring-blush-200", label: "Attention" },
  error: { dot: "bg-clay-400", badge: "bg-clay-50 text-clay-800 ring-clay-200", label: "Failed" },
};
