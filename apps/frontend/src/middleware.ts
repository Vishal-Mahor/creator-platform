import { NextResponse, type NextRequest } from "next/server";

const SESSION_COOKIE = "cp_session";

/** Route guard: no session cookie means redirect to /login. Real validation happens on the API. */
export function middleware(req: NextRequest) {
  const hasSession = req.cookies.has(SESSION_COOKIE);
  const { pathname } = req.nextUrl;
  if (!hasSession && pathname !== "/login") return NextResponse.redirect(new URL("/login", req.url));
  if (hasSession && pathname === "/login") return NextResponse.redirect(new URL("/dashboard", req.url));
  return NextResponse.next();
}

export const config = { matcher: ["/((?!_next|favicon.ico|api).*)"] };
