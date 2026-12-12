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
type Tailored = {
  name: string;
  contact: string;
  sections: { heading: string; lines: string[] }[];
  before: number;
  after: number;
  missing_skills: string[];
  removed_skills: string[];
  removed_lines: string[];
  file_name: string;
  docx_base64: string;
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

  function download() {
    if (!tailored) return;
    const bytes = Uint8Array.from(atob(tailored.docx_base64), (c) => c.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], {
      type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }));
    const link = document.createElement("a");
    link.href = url;
    link.download = tailored.file_name;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="max-w-4xl">
      <h1 className="mb-1 text-3xl font-bold tracking-tight">Resume tailor</h1>
      <p className="mb-6 text-sm text-gray-500">
        Check how well your resume matches a job, then get a version rewritten for that job. Only facts from
        your resume are used: skills you do not have are listed as missing, never added.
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
          {busy === "tailor" ? "Rewriting... (about 10 seconds)" : "Tailor my resume"}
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
          {(tailored.removed_skills.length > 0 || tailored.removed_lines.length > 0) && (
            <div className="mb-4 rounded-xl border border-blush-200 bg-blush-50 p-4 text-sm text-blush-800">
              <p className="font-medium">Removed because they were not in your resume:</p>
              <ul className="mt-1 list-disc pl-5">
                {tailored.removed_skills.map((s) => <li key={s}>Skill: {s}</li>)}
                {tailored.removed_lines.map((l) => <li key={l}>{l}</li>)}
              </ul>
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
                <p className="text-sm text-gray-500">{tailored.contact}</p>
              </div>
              <Button onClick={download}>Download .docx</Button>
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
              Read it before you send it: the rewrite is done by an AI model and checked by AgentOS, but you know
              your own work best.
            </p>
          </div>
        </section>
      )}
    </div>
  );
}
