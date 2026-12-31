import createClient from "openapi-fetch";

import type { components, paths } from "./schema";

export type CatalogMetaResponse = components["schemas"]["CatalogMetaResponse"];
export type PaymentMethodOut = components["schemas"]["PaymentMethodOut"];
export type BankIssuerOut = components["schemas"]["BankIssuerOut"];
export type AmbaBarrioOut = components["schemas"]["AmbaBarrioOut"];
export type CategoryOut = components["schemas"]["CategoryOut"];
export type TodayDealsResponse = components["schemas"]["TodayDealsResponse"];
export type TodayDealItem = components["schemas"]["TodayDealItem"];
export type CategoryWinnerItem = components["schemas"]["CategoryWinnerItem"];
export type MapDealsResponse = components["schemas"]["MapDealsResponse"];
export type MapStorePin = components["schemas"]["MapStorePin"];
export type StoreDetailResponse = components["schemas"]["StoreDetailResponse"];
export type StoreDiscountDetail = components["schemas"]["StoreDiscountDetail"];
export type NearbyBranchItem = components["schemas"]["NearbyBranchItem"];
export type HealthResponse = components["schemas"]["HealthResponse"];

const rawBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim() ?? "";
export const API_BASE_URL = rawBaseUrl.replace(/\/+$/, "");

/**
 * Cloudflare Pages PR previews (`*.pages.dev`) do not run a proxied Django backend
 * unless `VITE_API_BASE_URL` is explicitly configured. Using preview fixtures avoids
 * 404/HTML parse errors on static PR preview links while keeping localhost and production
 * strictly wired to the live API.
 */
export function isDefaultPreviewHost(): boolean {
  if (API_BASE_URL) return false;
  if (typeof window === "undefined") return false;
  return window.location.hostname.endsWith(".pages.dev");
}

function assertJsonResponse(response: Response): void {
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json")) {
    throw new Error(`Expected JSON response from API, got "${contentType || "unknown"}".`);
  }
}

const effectiveBaseUrl =
  API_BASE_URL ||
  (typeof window !== "undefined" && window.location?.origin && window.location.origin !== "null"
    ? window.location.origin
    : "http://localhost");

export const apiClient = createClient<paths>({
  baseUrl: effectiveBaseUrl,
  credentials: "include",
  headers: {
    Accept: "application/json",
  },
  fetch: (input: Request) => globalThis.fetch(input),
});

export interface FetchTodayDealsParams {
  lat: number;
  lng: number;
  barrio?: string | null;
  radius_m: number;
  pairs?: string;
  limit: number;
}

export interface FetchMapDealsParams {
  bbox: string;
  pairs?: string;
  limit?: number;
}

export interface FetchStoreDetailParams {
  storeId: string;
  lat: number;
  lng: number;
  pairs?: string;
}

export async function fetchApiHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const { data, response, error } = await apiClient.GET("/api/health", { signal });
  if (!response.ok || error || !data) {
    throw new Error(`API healthcheck failed with status ${response.status}`);
  }
  assertJsonResponse(response);
  return data;
}

export async function fetchCatalogMeta(signal?: AbortSignal): Promise<CatalogMetaResponse> {
  const { data, response, error } = await apiClient.GET("/api/catalog/meta", { signal });
  if (!response.ok || error || !data) {
    throw new Error(`Failed to fetch catalog meta (${response.status})`);
  }
  assertJsonResponse(response);
  return data;
}

export async function fetchTodayDeals(
  params: FetchTodayDealsParams,
  signal?: AbortSignal,
): Promise<TodayDealsResponse> {
  const { data, response, error } = await apiClient.GET("/api/deals/today", {
    params: {
      query: {
        lat: params.lat,
        lng: params.lng,
        barrio: params.barrio ?? undefined,
        radius_m: params.radius_m,
        pairs: params.pairs,
        limit: params.limit,
      },
    },
    signal,
  });
  if (!response.ok || error || !data) {
    throw new Error(`Failed to fetch today's deals (${response.status})`);
  }
  assertJsonResponse(response);
  return data;
}

export async function fetchMapDeals(
  params: FetchMapDealsParams,
  signal?: AbortSignal,
): Promise<MapDealsResponse> {
  const { data, response, error } = await apiClient.GET("/api/deals/map", {
    params: {
      query: {
        bbox: params.bbox,
        pairs: params.pairs,
        limit: params.limit ?? 500,
      },
    },
    signal,
  });
  if (!response.ok || error || !data) {
    throw new Error(`Failed to fetch map deals (${response.status})`);
  }
  assertJsonResponse(response);
  return data;
}

export async function fetchStoreDetail(
  params: FetchStoreDetailParams,
  signal?: AbortSignal,
): Promise<StoreDetailResponse> {
  const { data, response, error } = await apiClient.GET("/api/stores/{store_id}", {
    params: {
      path: { store_id: params.storeId },
      query: {
        lat: params.lat,
        lng: params.lng,
        pairs: params.pairs,
      },
    },
    signal,
  });
  if (!response.ok || error || !data) {
    throw new Error(`Failed to fetch store detail (${response.status})`);
  }
  assertJsonResponse(response);
  return data;
}
