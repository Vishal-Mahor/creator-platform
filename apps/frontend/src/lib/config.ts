/** Mock mode is ON unless NEXT_PUBLIC_USE_MOCKS is exactly "false". */
export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS !== "false";
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";
export const SESSION_COOKIE = "cp_session";
