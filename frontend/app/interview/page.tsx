"use client";
import { useEffect, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Field, Input, Select, Textarea } from "@/components/ui/Field";

type Question = { question: string; key_points: string[]; type: "hr" | "technical" };
type Result = {
  score: number;
  out_of: number;
  verdict: string;
  feedback: string[];
  key_points: string[] | null;
  covered_points?: string[];
  missed_points?: string[];
  model_answer: string | null;
  tip: string | null;
  note?: string;
};
type Topic = { id: string; count: number };

const TOPIC_NAMES: Record<string, string> = {
  dsa: "Data structures and algorithms", dbms: "DBMS", os: "Operating systems", networks: "Computer networks",
  oops: "OOP", python: "Python", sql: "SQL", ml: "Machine learning and AI", system_design: "System design",
  web: "Web development", hr: "HR and behavioural",
};

const tone = (score: number) => (score >= 7.5 ? "green" : score >= 5 ? "amber" : "red");

export default function InterviewPage() {
  const [topics, setTopics] = useState<Topic[]>([]);
  const [mode, setMode] = useState<"topic" | "jd">("topic");
  const [topic, setTopic] = useState("dbms");
  const [jd, setJd] = useState("");
  const [count, setCount] = useState(5);

  const [questions, setQuestions] = useState<Question[] | null>(null);
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState("");
  const [results, setResults] = useState<Result[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Topic[]>("/career/interview/topics").then(setTopics).catch((e) => setError(errorMessage(e)));
  }, []);

  async function start() {
    setBusy(true);
    setError("");
    try {
      const body = mode === "jd" ? { jd_text: jd, count } : { topic, count };
      const qs = await api<Question[]>("/career/interview/questions", { method: "POST", body: JSON.stringify(body) });
      setQuestions(qs);
      setIndex(0);
      setResults([]);
      setAnswer("");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  async function submit() {
    if (!questions) return;
    const q = questions[index];
    setBusy(true);
    setError("");
    try {
      const r = await api<Result>("/career/interview/answer", {
        method: "POST",
        body: JSON.stringify({ question: q.question, answer, key_points: q.key_points, type: q.type }),
      });
      setResults((prev) => [...prev, r]);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  function next() {
    setIndex((i) => i + 1);
    setAnswer("");
  }

  const current = questions?.[index];
  const answered = results.length > index;
  const finished = questions !== null && results.length === questions.length;
  const average = results.length ? results.reduce((s, r) => s + r.score, 0) / results.length : 0;
  const weak = [...new Set(results.flatMap((r) => r.missed_points ?? []))].slice(0, 8);

  return (
    <div className="max-w-3xl">
      <h1 className="mb-1 text-3xl font-bold tracking-tight">Interview coach</h1>
      <p className="mb-6 text-sm text-gray-500">
        Practise one question at a time. Each answer gets a score out of 10 from a fixed rubric (key points,
        structure, clarity), the points you missed, and a sample answer.
      </p>
      {error && <p className="mb-4 text-clay-700" role="alert">{error}</p>}

      {(!questions || finished) && (
        <section className="mb-6 card p-5">
          <div className="mb-4 flex gap-2">
            <Button variant={mode === "topic" ? "primary" : "secondary"} onClick={() => setMode("topic")}>By topic</Button>
            <Button variant={mode === "jd" ? "primary" : "secondary"} onClick={() => setMode("jd")}>From a job description</Button>
          </div>
          {mode === "topic" ? (
            <Field label="Topic">
              <Select value={topic} onChange={(e) => setTopic(e.target.value)}>
                {topics.map((t) => (
                  <option key={t.id} value={t.id}>{TOPIC_NAMES[t.id] ?? t.id} ({t.count} questions)</option>
                ))}
              </Select>
            </Field>
          ) : (
            <Field label="Job description" hint="Questions are written by the AI model for this job.">
              <Textarea rows={6} value={jd} onChange={(e) => setJd(e.target.value)} placeholder="Paste the job post here" />
            </Field>
          )}
          <Field label="Number of questions">
            <Input type="number" min={1} max={10} value={count} onChange={(e) => setCount(Number(e.target.value) || 1)} />
          </Field>
          <Button disabled={busy || (mode === "jd" && !jd.trim())} onClick={start}>
            {busy ? "Preparing..." : finished ? "Start a new session" : "Start"}
          </Button>
        </section>
      )}

      {questions && current && !finished && (
        <section className="mb-6 card p-5">
          <div className="mb-3 flex items-center gap-2">
            <Badge>Question {index + 1} of {questions.length}</Badge>
            <Badge tone="blue">{current.type === "hr" ? "HR" : "Technical"}</Badge>
          </div>
          <h2 className="mb-4 text-lg font-semibold">{current.question}</h2>
          <Textarea rows={7} value={answer} disabled={answered} onChange={(e) => setAnswer(e.target.value)}
                    placeholder={current.type === "hr" ? "Use STAR: situation, task, action, result." : "Explain in your own words, with an example."} />
          {!answered && (
            <div className="mt-4">
              <Button disabled={busy || !answer.trim()} onClick={submit}>{busy ? "Scoring..." : "Submit answer"}</Button>
            </div>
          )}
        </section>
      )}

      {questions && answered && results[index] && (
        <section className="mb-6 card p-5">
          <div className="mb-3 flex items-center gap-3">
            <p className="text-2xl font-bold">{results[index].score}<span className="text-base text-gray-400">/10</span></p>
            <Badge tone={tone(results[index].score)}>{results[index].verdict}</Badge>
          </div>
          {results[index].covered_points && (
            <div className="mb-3 flex flex-wrap gap-1.5">
              {results[index].covered_points!.map((p) => <Badge key={p} tone="green">{p}</Badge>)}
              {results[index].missed_points!.map((p) => <Badge key={p} tone="red">{p}</Badge>)}
            </div>
          )}
          <ul className="mb-3 list-disc space-y-1 pl-5 text-sm text-gray-700">
            {results[index].feedback.map((f) => <li key={f}>{f}</li>)}
            {results[index].tip && <li>{results[index].tip}</li>}
          </ul>
          {results[index].model_answer && (
            <details className="rounded-xl bg-gray-50 p-3 text-sm text-gray-700" open>
              <summary className="cursor-pointer font-medium">Sample answer</summary>
              <p className="mt-2 whitespace-pre-line">{results[index].model_answer}</p>
            </details>
          )}
          {results[index].note && <p className="mt-2 text-xs text-gray-500">{results[index].note}</p>}
          {!finished && (
            <div className="mt-4"><Button onClick={next}>Next question</Button></div>
          )}
        </section>
      )}

      {finished && questions && (
        <section className="card p-5">
          <h2 className="mb-1 text-lg font-semibold">Session summary</h2>
          <p className="mb-4 text-sm text-gray-600">
            Average score <b>{average.toFixed(1)}/10</b> over {results.length} questions.
          </p>
          <table className="mb-4 w-full text-left text-sm">
            <thead><tr className="text-gray-500"><th className="py-1 pr-3">#</th><th className="py-1 pr-3">Question</th><th className="py-1">Score</th></tr></thead>
            <tbody>
              {questions.map((q, i) => (
                <tr key={i} className="border-t border-gray-100">
                  <td className="py-2 pr-3 align-top">{i + 1}</td>
                  <td className="py-2 pr-3">{q.question}</td>
                  <td className="py-2 align-top"><Badge tone={tone(results[i].score)}>{results[i].score}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
          {weak.length > 0 && (
            <>
              <p className="mb-2 text-sm font-medium text-gray-700">Revise these points</p>
              <div className="flex flex-wrap gap-1.5">{weak.map((p) => <Badge key={p} tone="red">{p}</Badge>)}</div>
            </>
          )}
        </section>
      )}
    </div>
  );
}
