/** Mock mode is ON unless NEXT_PUBLIC_USE_MOCKS is exactly "false". */
export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS !== "false";
/** Same-origin by default: Next.js proxies /api/v1 to the backend, so cookies need no CORS. */
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "/api/v1";
export const SESSION_COOKIE = "cp_session";
export const CSRF_COOKIE = "cp_csrf";
