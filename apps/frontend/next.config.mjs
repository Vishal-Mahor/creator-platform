import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: "standalone",
  // The repo is a pnpm workspace, so trace files from the repository root.
  outputFileTracingRoot: path.join(here, "../../"),
};

export default nextConfig;
