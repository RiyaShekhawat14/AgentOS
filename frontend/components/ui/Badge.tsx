import type { ReactNode } from "react";

export type Tone = "gray" | "green" | "amber" | "red" | "blue";

const tones: Record<Tone, string> = {
  gray: "bg-gray-100 text-gray-700 ring-gray-200",
  green: "bg-leaf-50 text-leaf-800 ring-leaf-200",
  amber: "bg-blush-50 text-blush-800 ring-blush-200", // waiting for you
  red: "bg-clay-50 text-clay-800 ring-clay-200",
  blue: "bg-butter-50 text-butter-800 ring-butter-200", // running
};

export function Badge({ tone = "gray", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${tones[tone]}`}>
      {children}
    </span>
  );
}
