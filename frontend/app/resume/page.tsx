"use client";
import { useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Field, Textarea } from "@/components/ui/Field";

type Match = {
  match_score: number;
  verdict: string;
  matched_skills: string[];
  missing_skills: string[];
  tips: string[];
};
type Analysis = { match: Match; resume: { name: string | null; missing_sections: string[] } };
type Change = { section?: string; before: string; after: string; reason?: string };
type Tailored = {
  name: string;
  contact_lines: string[];
  sections: { heading: string; lines: string[] }[];
  changes: Change[];
  added_summary: string | null;
  rejected: Change[];
  before: number;
  after: number;
  missing_skills: string[];
  file_name: string;
  docx_base64: string;
  pdf_name: string;
  pdf_base64: string;
};

function Chips({ items, tone }: { items: string[]; tone: "green" | "red" }) {
  if (!items.length) return <p className="text-sm text-gray-500">None</p>;
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((s) => <Badge key={s} tone={tone}>{s}</Badge>)}
    </div>
  );
}

function Score({ label, value }: { label: string; value: number }) {
  return (
    <div className="card p-4 text-center">
      <p className="text-xs font-medium uppercase tracking-wide text-gray-500">{label}</p>
      <p className="mt-1 text-3xl font-bold">{value}<span className="text-base text-gray-400">/100</span></p>
    </div>
  );
}

export default function ResumePage() {
  const [file, setFile] = useState<File | null>(null);
  const [resumeText, setResumeText] = useState("");
  const [jd, setJd] = useState("");
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [tailored, setTailored] = useState<Tailored | null>(null);
  const [busy, setBusy] = useState<"" | "analyze" | "tailor">("");
  const [error, setError] = useState("");

  const ready = (file !== null || resumeText.trim() !== "") && jd.trim() !== "";

  function form() {
    const data = new FormData();
    if (file) data.append("file", file);
    data.append("resume_text", file ? "" : resumeText);
    data.append("jd_text", jd);
    return data;
  }

  async function run(kind: "analyze" | "tailor") {
    setBusy(kind);
    setError("");
    try {
      if (kind === "analyze") {
        setAnalysis(await api<Analysis>("/career/resume/analyze", { method: "POST", body: form() }));
      } else {
        setTailored(await api<Tailored>("/career/resume/tailor", { method: "POST", body: form() }));
      }
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }

  function download(kind: "pdf" | "docx") {
    if (!tailored) return;
    const pdf = kind === "pdf";
    const bytes = Uint8Array.from(atob(pdf ? tailored.pdf_base64 : tailored.docx_base64), (c) => c.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], {
      type: pdf ? "application/pdf" : "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }));
    const link = document.createElement("a");
    link.href = url;
    link.download = pdf ? tailored.pdf_name : tailored.file_name;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="max-w-4xl">
      <h1 className="mb-1 text-3xl font-bold tracking-tight">Resume tailor</h1>
      <p className="mb-6 text-sm text-gray-500">
        Check how well your resume matches a job, then improve your own resume for it: same sections and order,
        with a few lines made stronger for the job, and an ATS-friendly PDF. Only facts from your resume are used:
        skills you do not have are listed as missing, never added.
      </p>

      <div className="mb-6 grid gap-6 md:grid-cols-2">
        <div className="card p-5">
          <Field label="Your resume" hint=".pdf, .docx, .txt or .md, up to 5 MB. Or paste the text below.">
            <input
              type="file"
              accept=".pdf,.docx,.txt,.md"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="block w-full text-sm text-gray-600 file:mr-3 file:rounded-lg file:border-0 file:bg-gray-100 file:px-3 file:py-2 file:text-sm file:font-medium"
            />
          </Field>
          {!file && (
            <Textarea
              rows={8}
              placeholder="...or paste your resume text"
              value={resumeText}
              onChange={(e) => setResumeText(e.target.value)}
            />
          )}
        </div>
        <div className="card p-5">
          <Field label="Job description">
            <Textarea rows={11} placeholder="Paste the job post here" value={jd} onChange={(e) => setJd(e.target.value)} />
          </Field>
        </div>
      </div>

      <div className="mb-6 flex flex-wrap gap-3">
        <Button variant="secondary" disabled={!ready || busy !== ""} onClick={() => run("analyze")}>
          {busy === "analyze" ? "Checking..." : "Check match"}
        </Button>
        <Button disabled={!ready || busy !== ""} onClick={() => run("tailor")}>
          {busy === "tailor" ? "Improving... (about 10 seconds)" : "Tailor my resume"}
        </Button>
      </div>
      {error && <p className="mb-4 text-clay-700" role="alert">{error}</p>}

      {analysis && (
        <section className="mb-8 card p-5">
          <div className="mb-4 flex items-center gap-3">
            <h2 className="text-lg font-semibold">Match: {analysis.match.match_score}/100</h2>
            <Badge tone={analysis.match.match_score >= 70 ? "green" : analysis.match.match_score >= 45 ? "amber" : "red"}>
              {analysis.match.verdict}
            </Badge>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <p className="mb-2 text-sm font-medium text-gray-700">Skills you have</p>
              <Chips items={analysis.match.matched_skills} tone="green" />
            </div>
            <div>
              <p className="mb-2 text-sm font-medium text-gray-700">Skills the job wants that are missing</p>
              <Chips items={analysis.match.missing_skills} tone="red" />
            </div>
          </div>
          {analysis.match.tips.length > 0 && (
            <ul className="mt-4 list-disc space-y-1 pl-5 text-sm text-gray-700">
              {analysis.match.tips.map((t) => <li key={t}>{t}</li>)}
            </ul>
          )}
          {analysis.resume.missing_sections.length > 0 && (
            <p className="mt-3 text-sm text-gray-500">
              Sections not found in your resume: {analysis.resume.missing_sections.join(", ")}.
            </p>
          )}
        </section>
      )}

      {tailored && (
        <section className="mb-8">
          <div className="mb-4 grid grid-cols-2 gap-4 sm:max-w-sm">
            <Score label="Before" value={tailored.before} />
            <Score label="After" value={tailored.after} />
          </div>
          <div className="mb-4 card p-5">
            <h2 className="mb-3 text-lg font-semibold">What changed in your resume</h2>
            {tailored.changes.length === 0 && !tailored.added_summary && (
              <p className="text-sm text-gray-500">No line needed a change for this job.</p>
            )}
            {tailored.added_summary && (
              <div className="mb-3 text-sm">
                <p className="text-xs font-medium uppercase text-gray-500">Summary (added at the top)</p>
                <p className="mt-1 rounded-lg bg-leaf-50 px-3 py-2 text-leaf-800">{tailored.added_summary}</p>
              </div>
            )}
            <ul className="space-y-3 text-sm">
              {tailored.changes.map((c, i) => (
                <li key={i}>
                  <p className="text-xs font-medium uppercase text-gray-500">{c.section}</p>
                  <p className="mt-1 rounded-lg bg-clay-50 px-3 py-1.5 text-gray-500 line-through">{c.before}</p>
                  <p className="mt-1 rounded-lg bg-leaf-50 px-3 py-1.5 text-leaf-800">{c.after}</p>
                </li>
              ))}
            </ul>
          </div>
          {tailored.rejected.length > 0 && (
            <div className="mb-4 rounded-xl border border-blush-200 bg-blush-50 p-4 text-sm text-blush-800">
              <p className="font-medium">Suggestions not used, because they are not backed by your resume:</p>
              <ul className="mt-1 list-disc space-y-1 pl-5">
                {tailored.rejected.map((r, i) => <li key={i}>&ldquo;{r.after}&rdquo; ({r.reason})</li>)}
              </ul>
              <p className="mt-2 text-xs">If one of them is true, add that fact to your resume yourself and tailor again.</p>
            </div>
          )}
          {tailored.missing_skills.length > 0 && (
            <div className="mb-4">
              <p className="mb-2 text-sm font-medium text-gray-700">Still missing (learn these or show them in a project)</p>
              <Chips items={tailored.missing_skills} tone="red" />
            </div>
          )}
          <div className="card p-6">
            <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-xl font-bold">{tailored.name}</h2>
                {tailored.contact_lines.map((c) => <p key={c} className="text-sm text-gray-500">{c}</p>)}
              </div>
              <div className="flex gap-2">
                <Button onClick={() => download("pdf")}>Download PDF</Button>
                <Button variant="secondary" onClick={() => download("docx")}>.docx</Button>
              </div>
            </div>
            {tailored.sections.map((s) => (
              <div key={s.heading} className="mb-4">
                <h3 className="mb-1 text-sm font-semibold uppercase tracking-wide text-gray-600">{s.heading}</h3>
                <ul className="list-disc space-y-1 pl-5 text-sm text-gray-800">
                  {s.lines.map((l, i) => <li key={i}>{l}</li>)}
                </ul>
              </div>
            ))}
            <p className="mt-2 text-xs text-gray-500">
              Read it before you send it: the edits are suggested by an AI model and checked by AgentOS, but you
              know your own work best. The PDF is one column with plain text and standard headings, so applicant
              tracking systems (ATS) can read it.
            </p>
          </div>
        </section>
      )}
    </div>
  );
}
