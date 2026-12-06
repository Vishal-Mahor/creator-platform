# Frontend

Next.js 15 (App Router), TypeScript, Tailwind CSS, TanStack Query.

```bash
pnpm install
pnpm dev          # http://localhost:3000
pnpm lint && pnpm typecheck && pnpm test && pnpm build
```

## Data layer
All screens call `src/hooks/use-api.ts`, which calls one `Api` object (`src/services/api.ts`).
- `NEXT_PUBLIC_USE_MOCKS=true` (default): `services/mock-api.ts`, in-memory data with realistic rules
  (approval is bound to content, publishing blocked while paused, duplicate publish refused).
- `NEXT_PUBLIC_USE_MOCKS=false`: `services/http-api.ts`, which follows the backend blueprint endpoints
  and converts snake_case to camelCase. Endpoints marked `TODO(contract)` must be added to the backend.

## Known placeholders
- Sign-in only sets a cookie in mock mode. Real httpOnly-cookie BFF auth is ticket CP-025.
- The generated OpenAPI client replaces the hand-written `http-api.ts` later.
- Video preview is a placeholder in mock mode; real mode streams `/videos/{id}/stream`.
