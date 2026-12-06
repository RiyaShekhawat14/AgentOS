"use client";
import { useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import sunset from "@/public/photos/sky-5-sunset.webp";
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
  const [showPassword, setShowPassword] = useState(false);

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
    <div className="grid min-h-screen bg-white lg:grid-cols-2">
      {/* Left: a real sunset, with a short promise on top of it. */}
      <div className="relative hidden overflow-hidden lg:block">
        <Image src={sunset} alt="Sunset over a calm lake" fill priority placeholder="blur"
               sizes="50vw" className="animate-[fade_1.2s_ease-out_both] scale-105 object-cover" />
        <div className="absolute inset-0 bg-gradient-to-t from-ink via-ink/40 to-transparent" />
        <div className="absolute inset-x-0 bottom-0 p-12 text-white">
          <p className="font-display max-w-md text-4xl font-bold leading-tight">
            Hand off the task. <span className="text-sunset">Come back to it done.</span>
          </p>
          <p className="mt-4 max-w-sm text-white/70">
            Your agents plan, use tools and ask before anything risky, from the first light to the last.
          </p>
        </div>
      </div>

      {/* Right: the form. */}
      <div className="relative flex items-center justify-center overflow-hidden px-6 py-12">
        <div className="pointer-events-none absolute -right-32 -top-32 h-96 w-96 rounded-full bg-brand-100 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-32 -left-24 h-80 w-80 rounded-full bg-blush-100 blur-3xl" />
        <Link href="/" className="group absolute left-6 top-6 inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-sm font-medium text-gray-500 transition-colors hover:bg-gray-100 hover:text-gray-900">
          <span className="transition-transform group-hover:-translate-x-0.5">&larr;</span> Back to home
        </Link>
        <div className="animate-rise relative w-full max-w-sm">
          <Link href="/" className="mb-10 flex items-center gap-2.5">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/logo.svg" alt="" width={34} height={34} />
            <span className="font-display text-xl font-bold tracking-tight">AgentOS</span>
          </Link>
          <h1 className="text-3xl font-bold tracking-tight">
            {mode === "login" ? "Welcome back" : "Create your account"}
          </h1>
          <p className="mb-7 mt-1.5 text-gray-500">
            {mode === "login" ? "Log in to see what your agents did today." : "It takes less than a minute."}
          </p>

          <form onSubmit={submit} className="card p-6">
            {mode === "register" && (
              <Field label="Name">
                <Input value={name} onChange={(e) => setName(e.target.value)} required autoComplete="name" />
              </Field>
            )}
            <Field label="Email">
              <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
            </Field>
            <Field label="Password" hint={mode === "register" ? "At least 6 characters." : undefined}>
              <div className="relative">
                <Input type={showPassword ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} required
                       autoComplete={mode === "login" ? "current-password" : "new-password"} className="pr-16" />
                <button type="button" onClick={() => setShowPassword((v) => !v)}
                        className="absolute inset-y-0 right-2 my-auto h-7 rounded-md px-2 text-xs font-semibold text-gray-500 transition-colors hover:bg-gray-100 hover:text-gray-900">
                  {showPassword ? "Hide" : "Show"}
                </button>
              </div>
            </Field>
            {error && <p className="mb-4 rounded-lg bg-clay-50 px-3 py-2 text-sm text-clay-700">{error}</p>}
            <Button type="submit" disabled={busy} className="w-full py-2.5">
              {busy ? "Please wait..." : mode === "login" ? "Log in" : "Create account"}
            </Button>
          </form>

          <p className="mt-5 text-sm text-gray-600">
            {mode === "login" ? "New here? " : "Already have an account? "}
            <button type="button" className="font-semibold text-brand-600 underline underline-offset-2"
                    onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
              {mode === "login" ? "Create an account" : "Log in"}
            </button>
          </p>
        </div>
      </div>
    </div>
  );
}
