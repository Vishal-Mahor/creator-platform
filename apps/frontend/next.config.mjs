import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: "standalone",
  // The repo is a pnpm workspace, so trace files from the repository root.
  outputFileTracingRoot: path.join(here, "../../"),
  // The browser only talks to this origin. Next.js forwards API calls to FastAPI, so session
  // cookies stay same-site and no CORS setup is needed.
  async rewrites() {
    const backend = process.env.BACKEND_INTERNAL_URL ?? "http://localhost:8000";
    return [{ source: "/api/v1/:path*", destination: `${backend}/api/v1/:path*` }];
  },
};

export default nextConfig;
