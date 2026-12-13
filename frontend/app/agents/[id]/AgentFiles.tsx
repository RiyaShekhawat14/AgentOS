"use client";
import { ChangeEvent, useEffect, useState } from "react";
import { API_BASE, api, getToken } from "@/lib/api";
import { Button } from "@/components/ui/Button";

type AgentFile = { name: string; size: number };

const formatSize = (bytes: number) =>
  bytes < 1024 ? `${bytes} B` : bytes < 1024 * 1024 ? `${(bytes / 1024).toFixed(1)} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;

/** Files the agent's tools can read: CSV data, resumes, job descriptions, notes (max 5 MB each).
 *  `embedded` fits it inside another form (Schedule); `onUse` adds a "Use in task" button. */
export function AgentFiles({ agentId, embedded = false, onUse }: {
  agentId: number; embedded?: boolean; onUse?: (name: string) => void;
}) {
  const [files, setFiles] = useState<AgentFile[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () =>
    api<AgentFile[]>(`/agents/${agentId}/files`)
      .then(setFiles)
      .catch((e: Error) => setError(e.message));

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [agentId]);

  async function upload(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      const form = new FormData();
      form.append("file", file);
      await api(`/agents/${agentId}/files`, { method: "POST", body: form });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  }

  async function download(name: string) {
    setError("");
    try {
      const token = getToken();
      const res = await fetch(`${API_BASE}/agents/${agentId}/files/${encodeURIComponent(name)}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) throw new Error(res.status === 404 ? "File not found" : `Error ${res.status}`);
      const url = URL.createObjectURL(await res.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = name;
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Download failed");
    }
  }

  async function remove(name: string) {
    if (!confirm(`Delete ${name}?`)) return;
    setError("");
    try {
      await api(`/agents/${agentId}/files/${encodeURIComponent(name)}`, { method: "DELETE" });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  return (
    <section className={embedded ? "rounded-xl border border-gray-200 p-4" : "mt-8 max-w-2xl card p-6"}>
      <h2 className={embedded ? "text-sm font-semibold" : "font-semibold"}>{embedded ? "This agent's files" : "Files"}</h2>
      <p className="mb-4 mt-1 text-sm text-gray-500">
        {embedded
          ? "Upload a CSV or document here, then name it in the task. Each scheduled run can read these files."
          : `CSV files for the CSV reader, and resumes, job descriptions or notes (.pdf, .docx, .txt, .md) for the
        resume and interview tools. Up to 5 MB each. Resumes made by Resume Export appear here too.`}
      </p>

      {error && <p className="mb-3 text-sm text-clay-600">{error}</p>}
      {!files && !error && <p className="text-sm text-gray-500">Loading...</p>}
      {files && files.length === 0 && <p className="mb-3 text-sm text-gray-500">No files uploaded yet.</p>}
      {files && files.length > 0 && (
        <ul className="mb-4 divide-y divide-gray-100">
          {files.map((f) => (
            <li key={f.name} className="flex items-center justify-between py-2 text-sm">
              <span className="min-w-0 truncate">
                {f.name} <span className="text-gray-400">({formatSize(f.size)})</span>
              </span>
              <span className="flex shrink-0 gap-2">
                {onUse && <Button variant="secondary" onClick={() => onUse(f.name)}>Use in task</Button>}
                <Button variant="secondary" onClick={() => download(f.name)}>Download</Button>
                <Button variant="danger" onClick={() => remove(f.name)}>Delete</Button>
              </span>
            </li>
          ))}
        </ul>
      )}

      <label className="inline-block">
        <input type="file" accept=".csv,.pdf,.docx,.txt,.md" className="hidden" onChange={upload} disabled={busy} />
        <span
          className={`inline-block cursor-pointer rounded bg-gray-100 px-4 py-2 text-sm font-medium text-gray-800 hover:bg-gray-200 ${
            busy ? "opacity-50" : ""
          }`}
        >
          {busy ? "Uploading..." : "Upload file"}
        </span>
      </label>
    </section>
  );
}
