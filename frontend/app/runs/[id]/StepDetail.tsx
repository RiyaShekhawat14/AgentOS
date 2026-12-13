import Link from "next/link";
import { toolLabel } from "@/lib/agents";
import { RunStep, STEP_STATUS_LABEL } from "@/lib/runs";
import { StatusBadge } from "@/components/runs/StatusBadge";

const pretty = (value: unknown) => JSON.stringify(value, null, 2);

export function StepDetail({ step }: { step: RunStep | null }) {
  if (!step) {
    return <p className="text-sm text-gray-500">Click a step in the graph to see what the agent sent and received.</p>;
  }
  const { thought, ...output } = step.output ?? {};
  const label = step.type === "tool" ? toolLabel(step.tool ?? "tool")
    : step.type === "plan" ? "Plan" : step.type === "verify" ? "Self-check" : "Final step";
  const helperRun = step.tool === "ask_agent" && typeof output.run_id === "number" ? output.run_id : null;
  return (
    <div className="space-y-3 text-sm">
      <div className="flex items-center gap-2">
        <span className="font-semibold">{label}</span>
        <StatusBadge status={step.status} />
        {step.ms > 0 && <span className="text-gray-500">{(step.ms / 1000).toFixed(1)}s</span>}
      </div>
      {helperRun !== null && (
        <Link href={`/runs/${helperRun}`} className="inline-block font-medium text-brand-600 underline">
          Open the run of {String(output.agent ?? "the teammate agent")}
        </Link>
      )}
      {typeof thought === "string" && thought && (
        <div>
          <div className="mb-1 text-xs font-medium uppercase text-gray-500">Why</div>
          <p>{thought}</p>
        </div>
      )}
      {step.input && (
        <div>
          <div className="mb-1 text-xs font-medium uppercase text-gray-500">Input</div>
          <pre className="max-h-48 overflow-auto rounded-xl border border-gray-200 bg-gray-50 p-3 text-xs text-gray-800">{pretty(step.input)}</pre>
        </div>
      )}
      {Object.keys(output).length > 0 && (
        <div>
          <div className="mb-1 text-xs font-medium uppercase text-gray-500">
            {step.type === "tool" ? "Output" : "Details"}
          </div>
          <pre className="max-h-72 overflow-auto rounded-xl border border-gray-200 bg-gray-50 p-3 text-xs text-gray-800">{pretty(output)}</pre>
        </div>
      )}
      {!step.input && Object.keys(output).length === 0 && (
        <p className="text-gray-500">{STEP_STATUS_LABEL[step.status] ?? step.status}... nothing to show yet.</p>
      )}
    </div>
  );
}
