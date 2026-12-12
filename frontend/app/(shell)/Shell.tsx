"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, clearToken, getToken } from "@/lib/api";
import Alerts from "@/components/alerts/Alerts";

// Small line icons (stroke only) so the menu reads at a glance without emoji.
const ICON: Record<string, string> = {
  "/overview": "M3 11l9-7 9 7M5 10v10h5v-6h4v6h5V10",
  "/dashboard": "M4 13h6V4H4zm10 7h6V11h-6zM4 20h6v-4H4zm10-11h6V4h-6z",
  "/agents": "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zm-7 8a7 7 0 0 1 14 0",
  "/runs": "M5 4l14 8-14 8z",
  "/knowledge": "M4 5a2 2 0 0 1 2-2h12v16H6a2 2 0 0 0-2 2zm0 0v16M8 7h6",
  "/memory": "M12 3a7 7 0 0 0-4 12.7V19h8v-3.3A7 7 0 0 0 12 3zM9 22h6",
  "/schedule": "M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z",
  "/audit": "M9 5h11M9 12h11M9 19h11M4 5h.01M4 12h.01M4 19h.01",
  "/resume": "M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6",
  "/interview": "M4 5h16v11H9l-5 4zM8 9h8M8 12h5",
  "/chat": "M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z",
  "/marketing": "M3 6h18v12H3zM3 7l9 6 9-6",
};

// Menu order: daily work first, then what agents know, the ready-made apps, and monitoring last.
const NAV_GROUPS = [
  {
    title: "",
    items: [
      { href: "/overview", label: "Overview" },
      { href: "/chat", label: "Chat" },
      { href: "/agents", label: "Agents" },
      { href: "/runs", label: "Runs" },
      { href: "/schedule", label: "Schedule" },
    ],
  },
  {
    title: "Agent data",
    items: [
      { href: "/knowledge", label: "Knowledge" },
      { href: "/memory", label: "Memory" },
    ],
  },
  {
    title: "Apps",
    items: [
      { href: "/resume", label: "Resume" },
      { href: "/interview", label: "Interview" },
      { href: "/marketing", label: "Marketing" },
    ],
  },
  {
    title: "Monitor",
    items: [
      { href: "/dashboard", label: "Dashboard" },
      { href: "/audit", label: "Audit log" },
    ],
  },
];
const NAV = NAV_GROUPS.flatMap((g) => g.items);

function Icon({ path }: { path: string }) {
  return (
    <svg viewBox="0 0 24 24" className="h-[18px] w-[18px] shrink-0" fill="none" stroke="currentColor"
         strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={path} />
    </svg>
  );
}

export default function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<{ name: string; email: string } | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  // Mobile menu: Esc closes it, and the page behind it does not scroll while it is open.
  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setMenuOpen(false); };
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [menuOpen]);
  const isPublic = pathname === "/login" || pathname === "/";

  // Browser tab shows the current section, e.g. "Runs · AgentOS".
  useEffect(() => {
    const section = pathname === "/login" ? "Log in" : NAV.find((n) => pathname.startsWith(n.href))?.label;
    document.title = section ? `${section} · AgentOS` : "AgentOS";
  }, [pathname]);

  useEffect(() => {
    if (isPublic) return;
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    api<{ name: string; email: string }>("/auth/me").then(setUser).catch(() => {});
  }, [pathname, isPublic, router]);

  if (isPublic) return <>{children}</>;
  if (!user) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-brand-200 border-t-brand-500" aria-label="Loading" />
      </div>
    );
  }

  const nav = (
    <nav className="flex-1 space-y-4 overflow-y-auto text-sm">
      {NAV_GROUPS.map((group) => (
        <div key={group.title || "main"} className="space-y-1">
          {group.title && (
            <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-white/35">{group.title}</p>
          )}
          {group.items.map((n) => {
            const active = pathname.startsWith(n.href);
            return (
              <Link
                key={n.href}
                href={n.href}
                onClick={() => setMenuOpen(false)}
                className={`group relative flex items-center gap-3 rounded-xl px-3 py-2 transition-all duration-200 ${
                  active
                    ? "bg-white/10 font-semibold text-white"
                    : "text-white/60 hover:translate-x-0.5 hover:bg-white/5 hover:text-white"
                }`}
              >
                {active && <span className="bg-sunset absolute inset-y-2 left-0 w-1 rounded-full" />}
                <span className={active ? "text-brand-300" : "text-white/50 group-hover:text-white/80"}>
                  <Icon path={ICON[n.href]} />
                </span>
                {n.label}
              </Link>
            );
          })}
        </div>
      ))}
    </nav>
  );

  // End the session on the server too; log out locally even if that call fails. Then show the home page.
  const logout = () => {
    setMenuOpen(false);
    api("/auth/logout", { method: "POST" }).catch(() => {}).finally(() => {
      clearToken();
      router.replace("/");
    });
  };

  const initials = user.name.split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase();

  const sidebar = (
    <div className="relative flex h-full flex-col overflow-hidden bg-ink px-3 py-5 text-white">
      {/* A warm glow low in the sidebar, like the last light of the day. */}
      <div className="pointer-events-none absolute -bottom-24 -left-16 h-72 w-72 rounded-full bg-brand-500/30 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-10 right-[-60px] h-56 w-56 rounded-full bg-blush-400/20 blur-3xl" />
      <Link href="/" title="Home page" className="relative mb-8 flex items-center gap-2.5 px-2 transition-opacity hover:opacity-80">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/logo.svg" alt="" width={30} height={30} />
        <span className="font-display text-lg font-bold tracking-tight">AgentOS</span>
      </Link>
      <div className="relative flex flex-1 flex-col">{nav}</div>
      <div className="relative mt-4 flex items-center gap-3 rounded-2xl border border-white/10 bg-white/5 p-3 text-sm">
        <div className="bg-sunset flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-xs font-bold">
          {initials}
        </div>
        <div className="min-w-0 flex-1">
          <div className="truncate font-semibold">{user.name}</div>
          <div className="truncate text-xs text-white/50">{user.email}</div>
        </div>
      </div>
      <button onClick={logout}
              className="group relative mt-2 flex items-center gap-3 rounded-xl px-3 py-2 text-left text-sm text-white/60 transition-colors hover:bg-white/5 hover:text-white">
        <Icon path="M15 4h4v16h-4M10 8l-4 4 4 4M6 12h11" />
        Log out
      </button>
    </div>
  );

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 lg:block">{sidebar}</aside>

      {/* Phones and small tablets: a top bar with a slide-in menu. */}
      <div className="fixed inset-x-0 top-0 z-30 flex items-center justify-between bg-ink/95 px-4 py-3 text-white backdrop-blur lg:hidden">
        <Link href="/" className="flex items-center gap-2">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/logo.svg" alt="" width={26} height={26} />
          <span className="font-display font-bold">AgentOS</span>
        </Link>
        <button onClick={() => setMenuOpen(true)} className="rounded-lg p-2 hover:bg-white/10" aria-label="Open menu">
          <Icon path="M4 7h16M4 12h16M4 17h16" />
        </button>
      </div>
      {menuOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button className="animate-fade absolute inset-0 bg-ink/50" aria-label="Close menu" onClick={() => setMenuOpen(false)} />
          <div className="animate-rise absolute inset-y-0 left-0 w-64" role="dialog" aria-label="Menu">{sidebar}</div>
        </div>
      )}

      <main className="relative min-w-0 flex-1 overflow-x-hidden">
        {/* Alerts bell: in the top bar on phones, above the page on larger screens. */}
        <div className="fixed right-16 top-2 z-40 lg:absolute lg:right-10 lg:top-5">
          <Alerts />
        </div>
        {/* Soft sunrise colour behind every page. */}
        <div className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-80 bg-gradient-to-b from-brand-50 via-blush-50/50 to-transparent" />
        <div className="pointer-events-none absolute -right-24 -top-24 -z-10 h-80 w-80 rounded-full bg-blush-200/40 blur-3xl" />
        <div key={pathname} className="animate-rise px-4 pb-10 pt-20 sm:px-8 lg:px-10 lg:pt-[4.5rem]">
          {children}
        </div>
      </main>
    </div>
  );
}
