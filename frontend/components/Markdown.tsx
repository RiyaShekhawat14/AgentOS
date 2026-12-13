import { Fragment, ReactNode } from "react";

// The model often answers in Markdown (**bold**, lists, tables). This shows the common parts
// as real formatting. It builds React elements only (never HTML strings), so model text can't
// inject markup.

const INLINE = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*)/g;

function inline(text: string): ReactNode[] {
  return text.split(INLINE).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2)
      return <code key={i} className="rounded bg-gray-100 px-1 font-mono text-[0.9em]">{part.slice(1, -1)}</code>;
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) return <em key={i}>{part.slice(1, -1)}</em>;
    return <Fragment key={i}>{part}</Fragment>;
  });
}

const cells = (row: string) => row.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
const isTableRule = (line: string) => /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(line);

export function Markdown({ text, className = "" }: { text: string; className?: string }) {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim() || /^\s*(-{3,}|\*{3,})\s*$/.test(line)) { i++; continue; }
    if (line.trim().startsWith("|") && isTableRule(lines[i + 1] ?? "")) {
      const head = cells(line);
      const body: string[][] = [];
      i += 2;
      while (i < lines.length && lines[i].trim().startsWith("|")) body.push(cells(lines[i++]));
      blocks.push(
        <div key={blocks.length} className="overflow-x-auto">
          <table className="my-1 border-collapse text-left">
            <thead><tr>{head.map((c, j) => <th key={j} className="border-b border-gray-200 px-2 py-1 font-semibold">{inline(c)}</th>)}</tr></thead>
            <tbody>{body.map((r, k) => <tr key={k}>{r.map((c, j) => <td key={j} className="border-b border-gray-100 px-2 py-1 align-top">{inline(c)}</td>)}</tr>)}</tbody>
          </table>
        </div>,
      );
      continue;
    }
    const heading = line.match(/^\s*#{1,6}\s+(.*)$/);
    if (heading) { blocks.push(<p key={blocks.length} className="font-semibold">{inline(heading[1])}</p>); i++; continue; }
    const listType = /^\s*\d+[.)]\s+/.test(line) ? "ol" : /^\s*[-*•]\s+/.test(line) ? "ul" : null;
    if (listType) {
      const items: string[] = [];
      const marker = listType === "ol" ? /^\s*\d+[.)]\s+/ : /^\s*[-*•]\s+/;
      while (i < lines.length && marker.test(lines[i])) items.push(lines[i++].replace(marker, ""));
      const List = listType;
      blocks.push(
        <List key={blocks.length} className={`${listType === "ol" ? "list-decimal" : "list-disc"} space-y-0.5 pl-5`}>
          {items.map((it, k) => <li key={k}>{inline(it)}</li>)}
        </List>,
      );
      continue;
    }
    const para: string[] = [];
    while (i < lines.length && lines[i].trim() && !lines[i].trim().startsWith("|") && !/^\s*(#{1,6}\s|[-*•]\s|\d+[.)]\s)/.test(lines[i]))
      para.push(lines[i++]);
    if (!para.length) para.push(lines[i++]);  // a line no rule above took: show it as text
    blocks.push(<p key={blocks.length}>{para.map((p, k) => <Fragment key={k}>{k > 0 && <br />}{inline(p)}</Fragment>)}</p>);
  }
  return <div className={`space-y-2 break-words ${className}`}>{blocks}</div>;
}

/** The same text without Markdown marks, for one-line previews. */
export function plainText(text: string): string {
  return text.replace(/\*\*([^*]+)\*\*/g, "$1").replace(/`([^`]+)`/g, "$1").replace(/^\s*#{1,6}\s+/gm, "");
}
