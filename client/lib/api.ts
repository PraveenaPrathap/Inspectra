import type { TokenResponse } from "@/lib/types";

// In local development, use Next.js as a same-origin proxy for FastAPI. This
// works from localhost, 127.0.0.1, and a LAN URL without browser CORS issues;
// it also preserves the existing /api/v1/auth refresh-cookie path.
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "/api/v1";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: string | { msg?: string }[] };
    if (typeof payload.detail === "string") return payload.detail;
    if (Array.isArray(payload.detail)) {
      return payload.detail.map((item) => item.msg ?? "Invalid value").join(". ");
    }
  } catch {
    // Use the HTTP status below when a response has no JSON body.
  }
  return `Request failed with status ${response.status}`;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  accessToken?: string | null,
  allowRefresh = true,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !(options.body instanceof URLSearchParams) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);

  const doFetch = (hdrs: Headers) =>
    fetch(`${API_URL}${path}`, {
      ...options,
      headers: hdrs,
      credentials: "include",
    });

  const response = await doFetch(headers);
  if (response.ok) {
    if (response.status === 204) return undefined as T;
    return response.json() as Promise<T>;
  }

  // Login, registration, logout, and refresh have their own authentication
  // behaviour. Retrying a failed login with a missing refresh cookie hides the
  // useful "Invalid credentials" response behind "Refresh token required".
  if (response.status === 401 && allowRefresh && !path.startsWith("/auth/")) {
    // Use a global shared promise to avoid parallel refresh requests
    const REFRESH_KEY = "__inspectra_refresh_promise__";
    // @ts-ignore
    let refreshPromise: Promise<TokenResponse> | null = (globalThis as any)[REFRESH_KEY] ?? null;
    if (!refreshPromise) {
      refreshPromise = (async () => {
        try {
          const r = await fetch(`${API_URL}/auth/refresh`, {
            method: "POST",
            headers: new Headers({ "Content-Type": "application/json" }),
            body: JSON.stringify({}),
            credentials: "include",
          });
          if (!r.ok) throw new ApiError(r.status, await errorMessage(r));
          const payload = (await r.json()) as TokenResponse;
          try {
            window.dispatchEvent(new CustomEvent("inspectra:session", { detail: payload }));
          } catch {}
          return payload;
        } finally {
          // clear the promise slot
          // @ts-ignore
          (globalThis as any)[REFRESH_KEY] = null;
        }
      })();
      // @ts-ignore
      (globalThis as any)[REFRESH_KEY] = refreshPromise;
    }

    const newSession = await refreshPromise.catch((err) => {
      try {
        window.dispatchEvent(new CustomEvent("inspectra:session-lost", { detail: { reason: "refresh_failed" } }));
      } catch {}
      throw err;
    });

    if (newSession && newSession.access_token) {
      const retryHeaders = new Headers(options.headers);
      if (options.body && !(options.body instanceof URLSearchParams) && !retryHeaders.has("Content-Type")) {
        retryHeaders.set("Content-Type", "application/json");
      }
      retryHeaders.set("Authorization", `Bearer ${newSession.access_token}`);
      const retryResp = await doFetch(retryHeaders);
      if (!retryResp.ok) throw new ApiError(retryResp.status, await errorMessage(retryResp));
      if (retryResp.status === 204) return undefined as T;
      return retryResp.json() as Promise<T>;
    }
  }

  throw new ApiError(response.status, await errorMessage(response));
}

export async function downloadFile(path: string, accessToken?: string | null): Promise<Blob> {
  const headers = new Headers();
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  const response = await fetch(`${API_URL}${path}`, { headers, credentials: "include" });
  if (!response.ok) throw new ApiError(response.status, await errorMessage(response));
  return response.blob();
}

export function loginRequest(email: string, password: string) {
  const body = new URLSearchParams({ username: email, password });
  return apiRequest<TokenResponse>("/auth/login", { method: "POST", body });
}
