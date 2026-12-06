/** The API speaks snake_case; the UI uses camelCase. These convert request and response bodies. */
const toCamelKey = (k: string) => k.replace(/_([a-z0-9])/g, (_, c: string) => c.toUpperCase());
const toSnakeKey = (k: string) => k.replace(/[A-Z]/g, (c) => `_${c.toLowerCase()}`);

function convert(value: unknown, fn: (k: string) => string): unknown {
  if (Array.isArray(value)) return value.map((v) => convert(v, fn));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value as Record<string, unknown>).map(([k, v]) => [fn(k), convert(v, fn)]),
    );
  }
  return value;
}

export const toCamel = <T = unknown>(value: unknown): T => convert(value, toCamelKey) as T;
export const toSnake = <T = unknown>(value: unknown): T => convert(value, toSnakeKey) as T;
