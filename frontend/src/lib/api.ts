import { API_BASE } from "./msalConfig";

export type GetToken = () => Promise<string | null>;

/**
 * How the app talks to the backend: signed in with Microsoft 365 (real mailbox)
 * or demo mode (fictional sample inbox, no sign-in).
 */
export interface ApiSession {
  demo: boolean;
  getToken: GetToken;
}

/**
 * Call the backend. `path` is relative to the API root, e.g. "/emails/enriched".
 * Throws an Error carrying the backend's `detail` message when the request fails.
 */
export async function apiFetch<T>(path: string, session: ApiSession, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    ...(init.body ? { "Content-Type": "application/json" } : {}),
    ...(init.headers as Record<string, string> | undefined),
  };

  if (!session.demo) {
    const token = await session.getToken();
    if (!token) throw new Error("You're signed out. Please sign in again.");
    headers.Authorization = `Bearer ${token}`;
  }

  const prefix = session.demo ? "/api/demo" : "/api";
  const res = await fetch(`${API_BASE}${prefix}${path}`, { ...init, headers });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      /* non-JSON error body */
    }
    if (session.demo && res.status === 404) {
      detail = "Demo mode is turned off on this server (ENABLE_DEMO=false).";
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}
