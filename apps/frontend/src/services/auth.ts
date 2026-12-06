import { API_BASE_URL, SESSION_COOKIE, USE_MOCKS } from "@/lib/config";
import { ApiError } from "@/lib/errors";

/**
 * Placeholder auth. In mock mode it only sets a cookie so the route guard works.
 * Real mode calls the backend directly for now; ticket CP-025 replaces this with a
 * Next.js BFF so tokens live in httpOnly cookies and never reach JavaScript.
 */
export async function signIn(email: string, password: string): Promise<void> {
  if (USE_MOCKS) {
    document.cookie = `${SESSION_COOKIE}=mock; path=/; SameSite=Lax`;
    return;
  }
  const res = await fetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw new ApiError("Invalid email or password", res.status);
  document.cookie = `${SESSION_COOKIE}=1; path=/; SameSite=Lax`;
}

export async function signOut(): Promise<void> {
  if (!USE_MOCKS) {
    await fetch(`${API_BASE_URL}/auth/logout`, { method: "POST", credentials: "include" }).catch(
      () => undefined,
    );
  }
  document.cookie = `${SESSION_COOKIE}=; path=/; max-age=0`;
}
