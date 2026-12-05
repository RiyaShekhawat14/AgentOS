import type { ReactNode } from "react";

export type Tone = "gray" | "green" | "amber" | "red" | "blue";

const tones: Record<Tone, string> = {
  gray: "bg-gray-100 text-gray-700",
  green: "bg-leaf-100 text-leaf-800",
  amber: "bg-blush-100 text-blush-800", // waiting for you
  red: "bg-clay-100 text-clay-800",
  blue: "bg-butter-100 text-butter-800", // running
};

export function Badge({ tone = "gray", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${tones[tone]}`}>
      {children}
    </span>
  );
}
