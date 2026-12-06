import { USE_MOCKS } from "@/lib/config";
import type { Api } from "./contract";
import { httpApi } from "./http-api";
import { mockApi } from "./mock-api";

/** Single entry point for data. Flip NEXT_PUBLIC_USE_MOCKS=false to use the real backend. */
export const api: Api = USE_MOCKS ? mockApi : httpApi;
