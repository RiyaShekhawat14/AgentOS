"use client";
import Image, { type StaticImageData } from "next/image";
import Link from "next/link";
import { useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { api, clearToken, getToken } from "@/lib/api";
import dawn from "@/public/photos/sky-1-dawn.webp";
import morning from "@/public/photos/sky-2-morning.webp";
import noon from "@/public/photos/sky-3-noon.webp";
import golden from "@/public/photos/sky-4-golden.webp";
import sunset from "@/public/photos/sky-5-sunset.webp";
import night from "@/public/photos/sky-6-night.webp";
import workBuild from "@/public/photos/work-build.webp";
import workRun from "@/public/photos/work-run.webp";
import workApprove from "@/public/photos/work-approve.webp";
import workAutomate from "@/public/photos/work-automate.webp";
import workReview from "@/public/photos/work-review.webp";
import workTeam from "@/public/photos/work-team.webp";

// The page is one day in New York: scrolling from top to bottom moves the city from sunrise to night.
const SKY: { img: StaticImageData; label: string }[] = [
  { img: dawn, label: "Sunrise" },
  { img: morning, label: "Morning" },
  { img: noon, label: "Midday" },
  { img: golden, label: "Golden hour" },
  { img: sunset, label: "Sunset" },
  { img: night, label: "Night" },
];
// How the light changes through the day, at sunrise, morning, midday, golden hour, sunset and night.
// The page blends between these points as you scroll.
const LIGHT = {
  brightness: [0.72, 0.98, 1.14, 1.02, 0.82, 0.5],
  saturate: [1.15, 1.05, 1.08, 1.28, 1.35, 1.1],
  shade: [0.8, 0.5, 0.3, 0.45, 0.7, 0.95], // how dark the overlay is that keeps text readable
  tint: [
    [255, 110, 170, 0.22], // rosy sunrise
    [255, 205, 150, 0.08], // warm morning
    [140, 190, 255, 0.05], // clear midday
    [255, 160, 50, 0.22], // golden
    [255, 80, 50, 0.26], // red sunset
    [25, 35, 110, 0.38], // blue night
  ],
  sun: [0.8, 0.9, 1, 0.95, 0.75, 0],
};

// Value at position `pos` (0..5) along a list of six points.
function blend(points: number[], pos: number) {
  const i = Math.min(points.length - 2, Math.floor(pos));
  const t = pos - i;
  return points[i] + (points[i + 1] - points[i]) * t;
}

const DAY_START = 6 * 60; // 06:00
const DAY_END = 22 * 60; // 22:00

const CHAPTERS = [
  {
    time: "06:00", tag: "Build", img: workBuild, alt: "Laptop with code open on a bright desk in the morning",
    title: "Describe the job once.",
    text: "Give the agent a name, a goal and the tools it may use. For each tool you decide: allowed, ask me first, or blocked.",
    points: ["Pick tools from a list", "Permissions per tool", "Attach files and notes"],
  },
  {
    time: "09:00", tag: "Run", img: workRun, alt: "Close-up of colourful code on a screen",
    title: "Watch it think, step by step.",
    text: "Start a task and see every step arrive live: the plan, each tool it uses, what went in and what came out.",
    points: ["Live steps as they happen", "Inputs and outputs for every tool", "Stop a run at any time"],
  },
  {
    time: "13:00", tag: "Approve", img: workApprove, alt: "Hands on a laptop reviewing a dashboard",
    title: "Nothing risky without your yes.",
    text: "When a step needs permission, the run pauses and waits for you. Approve it and the agent carries on; reject it and it finds another way.",
    points: ["Approve or reject in one click", "Clear view of what will happen", "Every answer is recorded"],
  },
  {
    time: "17:00", tag: "Automate", img: workAutomate, alt: "Glowing circuit board",
    title: "Let the routine run itself.",
    text: "Put repeating work on a schedule. Agents read your knowledge base, remember what matters, and run on a model on your own machine.",
    points: ["Daily and weekly schedules", "Knowledge base search", "Local model, private by default"],
  },
  {
    time: "19:00", tag: "Review", img: workReview, alt: "Analytics charts on a monitor",
    title: "See the whole day on one page.",
    text: "The dashboard shows how many tasks ran, how many finished, how long they took and which tools did the work.",
    points: ["Success rate and timing", "Runs per day", "Most used tools"],
  },
];

const FEATURES = [
  { title: "Live run monitor", text: "Steps stream in while the agent works, with details for each one.", icon: "M3 12h4l3-8 4 16 3-8h4" },
  { title: "Permissions per tool", text: "Allowed, ask first or blocked. You choose for every tool.", icon: "M12 3l8 4v5c0 5-3.5 8-8 9-4.5-1-8-4-8-9V7z" },
  { title: "Knowledge base", text: "Upload documents; agents search them and use what they find.", icon: "M4 5a2 2 0 0 1 2-2h12v16H6a2 2 0 0 0-2 2zm0 0v16M8 7h6" },
  { title: "Agent memory", text: "Useful facts are kept between runs, and you can see or delete them.", icon: "M12 3a7 7 0 0 0-4 12.7V19h8v-3.3A7 7 0 0 0 12 3zM9 22h6" },
  { title: "Schedules", text: "Run an agent every morning, every Monday, or whenever you like.", icon: "M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z" },
  { title: "Runs on your machine", text: "A local model through Ollama, so your data stays with you.", icon: "M4 6h16v10H4zM8 20h8M12 16v4" },
];

const STACK = ["FastAPI", "LangGraph", "Ollama", "PostgreSQL + pgvector", "Redis", "Next.js"];

// Lets the page notice when someone logs out here or in another tab.
const AUTH_EVENT = "agentos-auth";
function subscribeAuth(onChange: () => void) {
  window.addEventListener(AUTH_EVENT, onChange);
  window.addEventListener("storage", onChange);
  return () => {
    window.removeEventListener(AUTH_EVENT, onChange);
    window.removeEventListener("storage", onChange);
  };
}

const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));

// Fades and lifts its children in the first time they scroll into view.
function Reveal({ children, delay = 0, className = "" }: { children: ReactNode; delay?: number; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) { setShown(true); io.disconnect(); }
    }, { threshold: 0.15 });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return (
    <div ref={ref} style={{ transitionDelay: `${delay}ms` }}
         className={`transition-all duration-700 ease-out ${shown ? "translate-y-0 opacity-100" : "translate-y-10 opacity-0"} ${className}`}>
      {children}
    </div>
  );
}

// Tilts toward the mouse a little, like a photo held in the hand.
function Tilt({ children, className = "" }: { children: ReactNode; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const move = (e: React.MouseEvent) => {
    const el = ref.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - 0.5;
    const y = (e.clientY - r.top) / r.height - 0.5;
    el.style.transform = `perspective(900px) rotateY(${x * 10}deg) rotateX(${-y * 10}deg) scale(1.02)`;
    el.style.setProperty("--gx", `${(x + 0.5) * 100}%`);
    el.style.setProperty("--gy", `${(y + 0.5) * 100}%`);
  };
  const leave = () => { if (ref.current) ref.current.style.transform = ""; };
  return (
    <div ref={ref} onMouseMove={move} onMouseLeave={leave}
         className={`transition-transform duration-300 ease-out will-change-transform ${className}`}>
      {children}
    </div>
  );
}

// Cards light up where the mouse is.
function spotlight(e: React.MouseEvent<HTMLElement>) {
  const r = e.currentTarget.getBoundingClientRect();
  e.currentTarget.style.setProperty("--mx", `${e.clientX - r.left}px`);
  e.currentTarget.style.setProperty("--my", `${e.clientY - r.top}px`);
}

const WORDS = ["from sunrise", "through lunch", "past sunset", "while you sleep"];

function RotatingWord() {
  const [i, setI] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setI((n) => (n + 1) % WORDS.length), 2200);
    return () => clearInterval(t);
  }, []);
  return (
    <span className="relative inline-grid overflow-hidden align-bottom">
      {WORDS.map((w, n) => (
        <span key={w} className={`text-sunset col-start-1 row-start-1 whitespace-nowrap pb-2 transition-all duration-700 ease-[cubic-bezier(.22,1,.36,1)] ${
          n === i ? "translate-y-0 opacity-100 blur-0" : n === (i + WORDS.length - 1) % WORDS.length ? "-translate-y-full opacity-0 blur-sm" : "translate-y-full opacity-0 blur-sm"}`}>
          {w}.
        </span>
      ))}
    </span>
  );
}

const MARQUEE = ["Plan", "Search", "Write", "Approve", "Schedule", "Remember", "Report"];

function Marquee() {
  const row = [...MARQUEE, ...MARQUEE];
  return (
    <div className="relative -rotate-2 overflow-hidden border-y border-white/15 bg-ink/50 py-5 backdrop-blur-md">
      <div className="flex w-max animate-[marquee_28s_linear_infinite] gap-10 pr-10">
        {[...row, ...row].map((w, i) => (
          <span key={i} className={`font-display text-4xl font-extrabold uppercase tracking-tight sm:text-6xl ${
            i % 2 ? "text-transparent [-webkit-text-stroke:1.5px_rgba(255,255,255,.55)]" : "text-sunset"}`}>
            {w} <span className="text-white/30">/</span>
          </span>
        ))}
      </div>
    </div>
  );
}

function Icon({ path, className = "h-5 w-5" }: { path: string; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth={1.8}
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={path} />
    </svg>
  );
}

// A small, looping example of a run, the same shape as the real run page.
const DEMO_STEPS = [
  { name: "Plan", note: "3 steps to summarise the report" },
  { name: "Search knowledge", note: "Found 4 matching passages" },
  { name: "Write file", note: "Needs your approval", ask: true },
  { name: "Final answer", note: "Summary saved to notes.md" },
];

function DemoRun() {
  const [step, setStep] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setStep((s) => (s + 1) % (DEMO_STEPS.length + 2)), 1500);
    return () => clearInterval(t);
  }, []);
  return (
    <div className="w-full max-w-sm rounded-3xl border border-white/20 bg-ink/50 p-5 text-left text-white shadow-2xl backdrop-blur-xl">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <div className="text-xs uppercase tracking-widest text-white/50">Live run</div>
          <div className="font-display font-semibold">Summarise the weekly report</div>
        </div>
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
          step >= DEMO_STEPS.length ? "bg-leaf-400/20 text-leaf-200" : "bg-butter-400/20 text-butter-200"}`}>
          {step >= DEMO_STEPS.length ? "Done" : "Running"}
        </span>
      </div>
      <ol className="space-y-2.5">
        {DEMO_STEPS.map((s, i) => {
          const state = i < step ? "done" : i === step ? (s.ask ? "ask" : "now") : "later";
          return (
            <li key={s.name} className={`flex items-start gap-3 rounded-xl border px-3 py-2.5 transition-all duration-500 ${
              state === "later" ? "border-white/5 opacity-40" :
              state === "ask" ? "border-blush-300/60 bg-blush-400/15" : "border-white/10 bg-white/5"}`}>
              <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
                state === "done" ? "bg-leaf-400" : state === "ask" ? "animate-pulse bg-blush-300" :
                state === "now" ? "animate-pulse bg-butter-300" : "bg-white/30"}`} />
              <div className="min-w-0 flex-1">
                <div className="text-sm font-semibold">{s.name}</div>
                <div className="text-xs text-white/60">{s.note}</div>
              </div>
              {state === "ask" && (
                <span className="bg-sunset rounded-lg px-2 py-1 text-[11px] font-bold">Approve</span>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}

export default function Landing() {
  const layers = useRef<(HTMLDivElement | null)[]>([]);
  const sun = useRef<HTMLDivElement>(null);
  const photos = useRef<HTMLDivElement>(null);
  const shade = useRef<HTMLDivElement>(null);
  const tint = useRef<HTMLDivElement>(null);
  const clock = useRef<HTMLSpanElement>(null);
  const part = useRef<HTMLSpanElement>(null);
  const bar = useRef<HTMLDivElement>(null);
  const [solidNav, setSolidNav] = useState(false);
  // Signed-in visitors get a straight path to their dashboard (false while rendering on the server).
  const signedIn = useSyncExternalStore(subscribeAuth, () => Boolean(getToken()), () => false);

  function logOut() {
    api("/auth/logout", { method: "POST" }).catch(() => {}).finally(() => {
      clearToken();
      window.dispatchEvent(new Event(AUTH_EVENT));
    });
  }

  // Scroll drives the sky. DOM is updated directly so scrolling stays smooth.
  useEffect(() => {
    let frame = 0;
    const paint = () => {
      frame = 0;
      const max = document.documentElement.scrollHeight - window.innerHeight;
      const p = max > 0 ? clamp(window.scrollY / max) : 0;
      const pos = p * (SKY.length - 1);
      layers.current.forEach((el, i) => {
        if (!el) return;
        // Each photo fades in over the one before it, then slowly settles (a gentle zoom out).
        el.style.opacity = String(i === 0 ? 1 : clamp(pos - i + 1));
        el.style.transform = `scale(${1.1 - 0.06 * clamp(pos - i + 1, 0, 2) / 2})`;
      });
      // Light of the day: brighter towards midday, warmer at golden hour, dark and blue at night.
      if (photos.current) {
        photos.current.style.filter =
          `brightness(${blend(LIGHT.brightness, pos)}) saturate(${blend(LIGHT.saturate, pos)})`;
      }
      if (shade.current) shade.current.style.opacity = String(blend(LIGHT.shade, pos));
      if (tint.current) {
        const c = [0, 1, 2, 3].map((k) => blend(LIGHT.tint.map((t) => t[k]), pos));
        tint.current.style.backgroundColor = `rgba(${c[0]}, ${c[1]}, ${c[2]}, ${c[3]})`;
      }
      if (sun.current) {
        const x = 8 + p * 84;
        const y = 78 - Math.sin(p * Math.PI * 0.92) * 62;
        sun.current.style.left = `${x}%`;
        sun.current.style.top = `${y}%`;
        sun.current.style.opacity = String(blend(LIGHT.sun, pos));
      }
      const minutes = Math.round(DAY_START + p * (DAY_END - DAY_START));
      if (clock.current) {
        clock.current.textContent = `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
      }
      if (part.current) part.current.textContent = SKY[Math.round(pos)].label;
      if (bar.current) bar.current.style.transform = `scaleY(${p})`;
      setSolidNav(window.scrollY > 40);
    };
    const onScroll = () => { if (!frame) frame = requestAnimationFrame(paint); };
    paint();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (frame) cancelAnimationFrame(frame);
    };
  }, []);

  const primaryHref = signedIn ? "/dashboard" : "/login";
  const primaryText = signedIn ? "Open dashboard" : "Get started";

  return (
    <div className="relative min-h-screen text-white">
      {/* The sky: real photos from dawn to night, cross-fading as you scroll. */}
      <div className="fixed inset-0 -z-10 overflow-hidden bg-ink" aria-hidden="true">
        <div ref={photos} className="absolute inset-0 will-change-[filter]">
        {SKY.map((s, i) => (
          <div key={s.label} ref={(el) => { layers.current[i] = el; }}
               className="absolute inset-0 will-change-[opacity,transform]" style={{ opacity: i === 0 ? 1 : 0 }}>
            <Image src={s.img} alt="" fill sizes="100vw" quality={70} priority={i === 0}
                   loading={i === 0 ? undefined : "eager"} placeholder="blur" className="object-cover" />
          </div>
        ))}
        </div>
        <div ref={tint} className="absolute inset-0 mix-blend-soft-light" />
        <div ref={sun} className="absolute h-[42vmax] w-[42vmax] -translate-x-1/2 -translate-y-1/2 rounded-full mix-blend-screen"
             style={{ background: "radial-gradient(circle, rgba(255,214,150,.55) 0%, rgba(255,140,90,.18) 35%, transparent 65%)" }} />
        <div ref={shade} className="absolute inset-0 bg-gradient-to-b from-ink/70 via-ink/30 to-ink/80" />
      </div>

      {/* Time of day, follows the scroll. */}
      <div className="fixed right-5 top-1/2 z-20 hidden -translate-y-1/2 items-center gap-3 md:flex" aria-hidden="true">
        <div className="text-right">
          <span ref={clock} className="font-display block text-2xl font-bold tabular-nums">06:00</span>
          <span ref={part} className="block text-xs uppercase tracking-[0.2em] text-white/70">Dawn</span>
        </div>
        <div className="relative h-40 w-1 overflow-hidden rounded-full bg-white/20">
          <div ref={bar} className="bg-sunset absolute inset-0 origin-top" style={{ transform: "scaleY(0)" }} />
        </div>
      </div>

      {/* Navigation */}
      <header className={`fixed inset-x-0 top-0 z-30 transition-all duration-300 ${
        solidNav ? "border-b border-white/10 bg-ink/60 backdrop-blur-xl" : "bg-transparent"}`}>
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4">
          <Link href="/" className="flex items-center gap-2.5">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/logo.svg" alt="" width={32} height={32} />
            <span className="font-display text-lg font-bold tracking-tight">AgentOS</span>
          </Link>
          <nav className="hidden items-center gap-8 text-sm text-white/80 md:flex">
            <a href="#day" className="transition-colors hover:text-white">How it works</a>
            <a href="#features" className="transition-colors hover:text-white">Features</a>
            <a href="#stack" className="transition-colors hover:text-white">Built with</a>
          </nav>
          <div className="flex items-center gap-2">
            {!signedIn ? (
              <Link href="/login" className="hidden rounded-xl px-4 py-2 text-sm font-semibold text-white/90 transition-colors hover:bg-white/10 sm:inline-flex">
                Log in
              </Link>
            ) : (
              <button onClick={logOut} className="hidden rounded-xl px-4 py-2 text-sm font-semibold text-white/90 transition-colors hover:bg-white/10 sm:inline-flex">
                Log out
              </button>
            )}
            <Link href={primaryHref} className="bg-sunset rounded-xl px-4 py-2 text-sm font-semibold shadow-lg shadow-brand-500/30 transition-all hover:-translate-y-0.5 hover:brightness-110">
              {primaryText}
            </Link>
          </div>
        </div>
      </header>

      {/* Hero: dawn */}
      <section onMouseMove={spotlight}
               className="group/hero relative mx-auto grid min-h-screen max-w-6xl items-center gap-12 px-5 pb-16 pt-28 lg:grid-cols-[1.2fr_1fr]">
        <div className="pointer-events-none absolute inset-0 -z-0 opacity-0 transition-opacity duration-500 group-hover/hero:opacity-100"
             style={{ background: "radial-gradient(500px circle at var(--mx) var(--my), rgba(255,122,61,.18), transparent 60%)" }} />
        <div className="relative">
          <div className="animate-rise mb-6 inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em] backdrop-blur">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-blush-300" />
            AI agents for everyday work
          </div>
          <h1 className="animate-rise font-display text-[2.35rem] font-extrabold leading-[1.1] sm:leading-[1.04] tracking-tight drop-shadow-lg sm:text-6xl lg:text-7xl"
              style={{ animationDelay: "80ms" }}>
            <span className="whitespace-nowrap">Agents that work</span><br /><RotatingWord />
          </h1>
          <p className="animate-rise mt-6 max-w-xl text-lg leading-relaxed text-white/85 drop-shadow"
             style={{ animationDelay: "160ms" }}>
            Give a task to an AI agent. It makes a plan, uses your tools, asks before anything risky and
            reports back, while you get on with your day.
          </p>
          <div className="animate-rise mt-9 flex flex-wrap gap-3" style={{ animationDelay: "240ms" }}>
            <Link href={primaryHref} className="bg-sunset group inline-flex items-center gap-2 rounded-2xl px-6 py-3.5 font-semibold shadow-xl shadow-brand-600/30 transition-all hover:-translate-y-0.5 hover:brightness-110">
              {signedIn ? "Open dashboard" : "Start for free"}
              <span className="transition-transform group-hover:translate-x-1">&rarr;</span>
            </Link>
            <a href="#day" className="inline-flex items-center rounded-2xl border border-white/25 bg-white/10 px-6 py-3.5 font-semibold backdrop-blur transition-all hover:-translate-y-0.5 hover:bg-white/20">
              See a day with AgentOS
            </a>
          </div>
        </div>
        <div className="animate-rise relative flex justify-center lg:justify-end" style={{ animationDelay: "320ms" }}>
          <DemoRun />
        </div>
        <a href="#day" className="absolute bottom-6 left-1/2 hidden -translate-x-1/2 flex-col items-center gap-2 text-xs uppercase tracking-[0.2em] text-white/70 sm:flex">
          Scroll through the day
          <span className="flex h-9 w-5 justify-center rounded-full border border-white/40 pt-1.5">
            <span className="h-2 w-1 animate-bounce rounded-full bg-white/80" />
          </span>
        </a>
      </section>

      <div className="py-10"><Marquee /></div>

      {/* A day with AgentOS */}
      <section id="day" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-16">
        <Reveal className="mb-16 max-w-2xl">
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-blush-200">A day with AgentOS</p>
          <h2 className="font-display mt-3 text-4xl font-bold leading-tight drop-shadow sm:text-5xl">
            From the first task to the last report.
          </h2>
        </Reveal>

        <div className="space-y-24 sm:space-y-32">
          {CHAPTERS.map((c, i) => (
            <div key={c.time} className={`grid items-center gap-8 lg:grid-cols-2 lg:gap-14 ${i % 2 ? "lg:[&>*:first-child]:order-2" : ""}`}>
              <Reveal>
                <Tilt>
                <div className="group relative overflow-hidden rounded-3xl border border-white/15 shadow-2xl shadow-black/40">
                  <Image src={c.img} alt={c.alt} sizes="(min-width: 1024px) 50vw, 100vw" placeholder="blur"
                         className="aspect-[4/3] w-full object-cover transition-transform duration-700 ease-out group-hover:scale-105" />
                  <div className="absolute inset-0 bg-gradient-to-t from-ink/70 via-transparent to-transparent" />
                  <div className="absolute bottom-4 left-4 flex items-center gap-2 rounded-full border border-white/20 bg-ink/50 px-3 py-1.5 text-sm font-semibold backdrop-blur">
                    <span className="font-display tabular-nums">{c.time}</span>
                    <span className="text-white/50">&middot;</span>
                    <span className="text-blush-200">{c.tag}</span>
                  </div>
                  <div className="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-300 group-hover:opacity-100"
                       style={{ background: "radial-gradient(400px circle at var(--gx) var(--gy), rgba(255,255,255,.22), transparent 55%)" }} />
                </div>
                </Tilt>
              </Reveal>
              <Reveal delay={120}>
                <div className="rounded-3xl border border-white/15 bg-ink/45 p-7 shadow-2xl backdrop-blur-xl sm:p-9">
                  <div className="font-display text-5xl font-extrabold text-white/15">{String(i + 1).padStart(2, "0")}</div>
                  <h3 className="font-display -mt-4 text-3xl font-bold leading-tight">{c.title}</h3>
                  <p className="mt-4 leading-relaxed text-white/80">{c.text}</p>
                  <ul className="mt-6 space-y-2.5">
                    {c.points.map((p) => (
                      <li key={p} className="flex items-center gap-3 text-sm text-white/90">
                        <span className="bg-sunset flex h-5 w-5 shrink-0 items-center justify-center rounded-full">
                          <Icon path="M5 12l4 4 10-10" className="h-3 w-3" />
                        </span>
                        {p}
                      </li>
                    ))}
                  </ul>
                </div>
              </Reveal>
            </div>
          ))}
        </div>
      </section>

      {/* Features */}
      <section id="features" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-24">
        <Reveal className="mb-12 text-center">
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-blush-200">Everything in one place</p>
          <h2 className="font-display mx-auto mt-3 max-w-2xl text-4xl font-bold leading-tight drop-shadow sm:text-5xl">
            Built for work you can trust to an agent.
          </h2>
        </Reveal>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f, i) => (
            <Reveal key={f.title} delay={i * 80}>
              <div onMouseMove={spotlight} className="group relative h-full overflow-hidden rounded-3xl border border-white/15 bg-ink/45 p-6 backdrop-blur-xl transition-all duration-300 hover:-translate-y-1.5 hover:border-brand-300/50 hover:bg-ink/60 hover:shadow-2xl hover:shadow-brand-600/20">
                <div className="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-300 group-hover:opacity-100"
                     style={{ background: "radial-gradient(300px circle at var(--mx) var(--my), rgba(255,95,130,.28), transparent 60%)" }} />
                <div className="bg-sunset relative mb-5 flex h-11 w-11 items-center justify-center rounded-2xl shadow-lg shadow-brand-600/30 transition-transform duration-300 group-hover:-rotate-6 group-hover:scale-110">
                  <Icon path={f.icon} />
                </div>
                <h3 className="font-display relative text-xl font-bold">{f.title}</h3>
                <p className="relative mt-2 text-sm leading-relaxed text-white/75">{f.text}</p>
              </div>
            </Reveal>
          ))}
        </div>
      </section>

      {/* Stack */}
      <section id="stack" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-10">
        <Reveal className="text-center">
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-white/60">Built with</p>
          <div className="mt-5 flex flex-wrap justify-center gap-3">
            {STACK.map((s) => (
              <span key={s} className="rounded-full border border-white/20 bg-white/10 px-4 py-2 text-sm font-semibold backdrop-blur transition-all hover:-translate-y-0.5 hover:bg-white/20">
                {s}
              </span>
            ))}
          </div>
        </Reveal>
      </section>

      {/* Closing: night */}
      <section className="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-20 pt-32 lg:grid-cols-[1fr_1.1fr]">
        <Reveal>
          <Tilt>
            <div className="group relative -rotate-2 overflow-hidden rounded-3xl border border-white/20 shadow-2xl shadow-brand-900/40">
              <Image src={workTeam} alt="Three friends laughing while working on their laptops" placeholder="blur"
                     sizes="(min-width: 1024px) 45vw, 100vw" className="aspect-[4/3] w-full object-cover transition-transform duration-700 group-hover:scale-105" />
              <div className="absolute inset-0 bg-gradient-to-tr from-brand-700/40 via-transparent to-blush-400/20 mix-blend-overlay" />
            </div>
          </Tilt>
        </Reveal>
        <Reveal delay={120} className="text-center lg:text-left">
          <h2 className="font-display text-4xl font-extrabold leading-tight drop-shadow-lg sm:text-6xl">
            Tonight, let your agents <span className="text-sunset">take the late shift.</span>
          </h2>
          <p className="mx-auto mt-5 max-w-xl text-lg text-white/75 lg:mx-0">
            Set up your first agent in a few minutes and see what it gets done by morning.
          </p>
          <Link href={primaryHref} className="bg-sunset mt-9 inline-flex items-center gap-2 rounded-2xl px-8 py-4 text-lg font-semibold shadow-xl shadow-brand-600/40 transition-all hover:-translate-y-0.5 hover:brightness-110">
            {signedIn ? "Open dashboard" : "Create your first agent"} <span>&rarr;</span>
          </Link>
        </Reveal>
      </section>

      <footer className="border-t border-white/10 bg-ink/60 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-5 py-6 text-sm text-white/60 sm:flex-row">
          <span className="flex items-center gap-2">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/logo.svg" alt="" width={20} height={20} /> AgentOS
          </span>
          <button onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
                  className="group inline-flex items-center gap-1.5 rounded-lg px-2 py-1 transition-colors hover:bg-white/10 hover:text-white">
            Back to sunrise <span className="transition-transform group-hover:-translate-y-0.5">&uarr;</span>
          </button>
          <span>Photos from Unsplash</span>
        </div>
      </footer>
    </div>
  );
}
