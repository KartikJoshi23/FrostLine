// The read-only API (plan 7.1, P9), with types made from its frozen OpenAPI file
// (src/frostline/serve/openapi.json; regenerate them with `pnpm api-types`). The dashboard only
// reads: every route is GET, and none scores a wallet.

import createClient from "openapi-fetch";
import type { components, paths } from "./api-schema";

export type Schemas = components["schemas"];

export const api = createClient<paths>({ baseUrl: "" });

/** A result's data when the API says it is ready; null while it is not, or if the API is off. */
export async function ready<T>(
  call: () => Promise<{ data?: { ready: boolean; data?: T | null } }>,
): Promise<T | null> {
  try {
    const { data } = await call();
    return data?.ready && data.data != null ? data.data : null;
  } catch {
    return null;
  }
}

export const results = {
  leadTimes: () => ready(() => api.GET("/api/results/lead-times")),
  replay: () => ready(() => api.GET("/api/results/replay")),
  honestCounts: () => ready(() => api.GET("/api/results/honest-counts")),
  sets: () => ready(() => api.GET("/api/results/sets")),
  typeGrid: () => ready(() => api.GET("/api/results/type-grid")),
  starMap: () => ready(() => api.GET("/api/results/star-map")),
  framing: () => ready(() => api.GET("/api/results/framing")),
  verdict: () => ready(() => api.GET("/api/results/verdict")),
};

export async function trial(): Promise<Schemas["Trial"] | null> {
  try {
    const { data } = await api.GET("/api/trial");
    return data ?? null;
  } catch {
    return null;
  }
}

export async function health(): Promise<Schemas["Health"] | null> {
  try {
    const { data } = await api.GET("/api/health");
    return data ?? null;
  } catch {
    return null;
  }
}

/** The as-of graph around one wallet Tether froze, which the API picks, so the page never sends
 * an address; null until the API has one. */
export const evidence = () => ready(() => api.GET("/api/evidence"));
