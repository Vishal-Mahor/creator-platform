import { API_BASE_URL, CSRF_COOKIE, SESSION_COOKIE } from "@/lib/config";
import { toCamel, toSnake } from "@/lib/case";
import { ApiError } from "@/lib/errors";

interface Problem {
  title?: string;
  detail?: string;
  code?: string;
}

function readCookie(name: string): string {
  if (typeof document === "undefined") return "";
  const match = document.cookie.split("; ").find((c) => c.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.slice(name.length + 1)) : "";
}

function endSession(): void {
  document.cookie = `${SESSION_COOKIE}=; path=/; max-age=0`;
  if (typeof window !== "undefined" && window.location.pathname !== "/login") window.location.href = "/login";
}

async function send(method: string, path: string, body?: unknown): Promise<Response> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["X-CSRF-Token"] = readCookie(CSRF_COOKIE); // double-submit CSRF token
  return fetch(`${API_BASE_URL}${path}`, {
    method,
    credentials: "include",
    headers,
    body: body === undefined ? undefined : JSON.stringify(toSnake(body)),
  });
}

async function toError(res: Response): Promise<ApiError> {
  let problem: Problem = {};
  try {
    problem = toCamel<Problem>(await res.json());
  } catch {
    /* body was not JSON */
  }
  return new ApiError(problem.detail ?? problem.title ?? res.statusText, res.status, problem.code);
}

let refreshing: Promise<boolean> | null = null;

/** One refresh at a time, shared by every request that hit an expired session. */
function refreshSession(): Promise<boolean> {
  refreshing ??= send("POST", "/auth/refresh")
    .then((r) => r.ok)
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

export async function req<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res = await send(method, path, body);
  if (res.status === 401 && !path.startsWith("/auth/")) {
    if (await refreshSession()) {
      res = await send(method, path, body);
    }
    if (res.status === 401) {
      endSession();
      throw await toError(res);
    }
  }
  if (!res.ok) throw await toError(res);
  if (res.status === 204) return undefined as T;
  return toCamel<T>(await res.json());
}

/** List endpoints return { items, next_cursor }; older shapes may return a bare array. */
export async function list<T>(path: string): Promise<T[]> {
  const data = await req<T[] | { items: T[] }>("GET", path);
  return Array.isArray(data) ? data : data.items;
}
