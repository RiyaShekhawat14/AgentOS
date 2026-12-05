"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, clearToken, getToken } from "@/lib/api";

const NAV = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/agents", label: "Agents" },
  { href: "/runs", label: "Runs" },
  { href: "/knowledge", label: "Knowledge" },
  { href: "/memory", label: "Memory" },
  { href: "/schedule", label: "Schedule" },
];

export default function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<{ name: string; email: string } | null>(null);
  const isPublic = pathname === "/login";

  // Browser tab shows the current section, e.g. "Runs · AgentOS".
  useEffect(() => {
    const section = isPublic ? "Log in" : NAV.find((n) => pathname.startsWith(n.href))?.label;
    document.title = section ? `${section} · AgentOS` : "AgentOS";
  }, [pathname, isPublic]);

  useEffect(() => {
    if (isPublic) return;
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    api<{ name: string; email: string }>("/auth/me").then(setUser).catch(() => {});
  }, [pathname, isPublic, router]);

  if (isPublic) return <>{children}</>;
  if (!user) return <div className="p-8 text-sm text-gray-500">Loading...</div>;

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-56 shrink-0 flex-col border-r border-gray-200 bg-white px-3 py-5">
        <Link href="/dashboard" className="mb-8 flex items-center gap-2 px-2">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/logo.svg" alt="" width={28} height={28} />
          <span className="text-base font-semibold tracking-tight">AgentOS</span>
        </Link>
        <nav className="flex-1 space-y-0.5 text-sm">
          {NAV.map((n) => {
            const active = pathname.startsWith(n.href);
            return (
              <Link
                key={n.href}
                href={n.href}
                className={`block rounded-md px-3 py-2 ${
                  active ? "bg-leaf-100 font-medium text-leaf-900" : "text-gray-600 hover:bg-gray-100 hover:text-gray-900"
                }`}
              >
                {n.label}
              </Link>
            );
          })}
        </nav>
        <div className="border-t border-gray-200 px-2 pt-4 text-sm">
          <div className="truncate font-medium">{user.name}</div>
          <div className="mb-2 truncate text-xs text-gray-500">{user.email}</div>
          <button
            onClick={() => { clearToken(); router.replace("/login"); }}
            className="text-xs text-gray-600 underline underline-offset-2 hover:text-gray-900"
          >
            Log out
          </button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 px-10 py-8">{children}</main>
    </div>
  );
}
