import { SESSION_COOKIE, USE_MOCKS } from "@/lib/config";
import { req } from "./http-client";

/**
 * Mock mode only sets a cookie so the route guard works. Real mode calls the backend, which sets
 * httpOnly session cookies itself (the UI never sees the tokens) plus a readable cp_session flag.
 */
export async function signIn(email: string, password: string): Promise<void> {
  if (USE_MOCKS) {
    document.cookie = `${SESSION_COOKIE}=mock; path=/; SameSite=Lax`;
    return;
  }
  await req("POST", "/auth/login", { email, password });
}

export async function signOut(): Promise<void> {
  if (!USE_MOCKS) {
    await req("POST", "/auth/logout").catch(() => undefined);
  }
  document.cookie = `${SESSION_COOKIE}=; path=/; max-age=0`;
}
