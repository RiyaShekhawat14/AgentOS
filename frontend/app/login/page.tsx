"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { api, errorMessage, setToken } from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const body = mode === "login" ? { email, password } : { email, name, password };
      const res = await api<{ token: string }>(`/auth/${mode}`, { method: "POST", body: JSON.stringify(body) });
      setToken(res.token);
      router.replace("/dashboard");
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex items-center gap-2">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/logo.svg" alt="" width={32} height={32} />
          <span className="text-lg font-semibold tracking-tight">AgentOS</span>
        </div>
        <h1 className="text-2xl font-semibold tracking-tight">
          {mode === "login" ? "Log in" : "Create your account"}
        </h1>
        <p className="mb-6 mt-1 text-sm text-gray-500">
          {mode === "login" ? "Welcome back." : "It takes less than a minute."}
        </p>

        <form onSubmit={submit} className="rounded-lg border border-gray-200 bg-white p-6">
          {mode === "register" && (
            <Field label="Name">
              <Input value={name} onChange={(e) => setName(e.target.value)} required autoComplete="name" />
            </Field>
          )}
          <Field label="Email">
            <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
          </Field>
          <Field label="Password" hint={mode === "register" ? "At least 6 characters." : undefined}>
            <Input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required
                   autoComplete={mode === "login" ? "current-password" : "new-password"} />
          </Field>
          {error && <p className="mb-4 text-sm text-clay-700">{error}</p>}
          <Button type="submit" disabled={busy} className="w-full">
            {busy ? "Please wait..." : mode === "login" ? "Log in" : "Create account"}
          </Button>
        </form>

        <p className="mt-4 text-sm text-gray-600">
          {mode === "login" ? "New here? " : "Already have an account? "}
          <button type="button" className="font-medium text-leaf-700 underline underline-offset-2"
                  onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
            {mode === "login" ? "Create an account" : "Log in"}
          </button>
        </p>
      </div>
    </div>
  );
}
