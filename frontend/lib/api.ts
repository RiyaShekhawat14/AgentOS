// Same-address /api by default (forwarded to the backend, see next.config.ts).
// Set NEXT_PUBLIC_API_URL only to call a backend on another address directly.
export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api";

export const getToken = () =>
  typeof window === "undefined" ? null : localStorage.getItem("token");
export const setToken = (t: string) => localStorage.setItem("token", t);
export const clearToken = () => localStorage.removeItem("token");

export const errorMessage = (e: unknown): string =>
  e instanceof Error ? e.message : "Something went wrong";

// FastAPI sends either a sentence or, for invalid input, a list of field errors.
function readableError(detail: unknown, status: number): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((d) => (typeof d?.msg === "string" ? d.msg.replace(/^Value error, /, "") : ""))
      .filter(Boolean);
    if (messages.length) return messages.join(". ");
  }
  return `Error ${status}`;
}

export async function api<T = unknown>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  } catch {
    throw new Error("Cannot reach the AgentOS server. Check that the backend is running.");
  }
  if (res.status === 401 && !path.startsWith("/auth/login")) {
    clearToken();
    if (typeof window !== "undefined") window.location.replace("/login");
    throw new Error("Not logged in");
  }
  if (!res.ok) {
    const err = await res.json().catch(() => null);
    if (!err && res.status >= 500) {
      throw new Error("The AgentOS server is not answering yet. Please try again in a moment.");
    }
    throw new Error(readableError(err?.detail, res.status));
  }
  return res.json();
}
