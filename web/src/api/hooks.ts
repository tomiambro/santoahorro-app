import { keepPreviousData, useQuery } from "@tanstack/react-query";

import {
  fetchCatalogMeta,
  fetchMapDeals,
  fetchStoreDetail,
  fetchTodayDeals,
  type CatalogMetaResponse,
  type MapDealsResponse,
  type StoreDetailResponse,
  type TodayDealsResponse,
} from "./client";
import {
  buildPreviewMapDeals,
  buildPreviewStoreDetail,
  buildPreviewTodayDeals,
  PREVIEW_CATALOG_META,
} from "../lib/previewFixtures";

export function useCatalogMeta(previewMode: boolean) {
  return useQuery<CatalogMetaResponse>({
    queryKey: ["catalog", "meta", previewMode],
    queryFn: ({ signal }) =>
      previewMode ? Promise.resolve(PREVIEW_CATALOG_META) : fetchCatalogMeta(signal),
    staleTime: 5 * 60_000,
  });
}

export interface UseTodayDealsArgs {
  lat: number;
  lng: number;
  barrio: string | null;
  radiusM: number;
  pairs: string | undefined;
  limit: number;
  previewMode: boolean;
}

export function useTodayDeals(args: UseTodayDealsArgs) {
  const { lat, lng, barrio, radiusM, pairs, limit, previewMode } = args;
  return useQuery<TodayDealsResponse>({
    queryKey: ["deals", "today", previewMode, lat, lng, barrio, radiusM, pairs ?? "", limit],
    queryFn: ({ signal }) =>
      previewMode
        ? Promise.resolve(
            buildPreviewTodayDeals({
              lat,
              lng,
              barrio,
              radius_m: radiusM,
              pairs,
              limit,
            }),
          )
        : fetchTodayDeals(
            {
              lat,
              lng,
              barrio,
              radius_m: radiusM,
              pairs,
              limit,
            },
            signal,
          ),
    placeholderData: keepPreviousData,
    staleTime: 60_000,
  });
}

export interface UseMapDealsArgs {
  bbox: string | null;
  pairs: string | undefined;
  previewMode: boolean;
  enabled: boolean;
}

export function useMapDeals(args: UseMapDealsArgs) {
  const { bbox, pairs, previewMode, enabled } = args;
  return useQuery<MapDealsResponse>({
    queryKey: ["deals", "map", previewMode, bbox ?? "", pairs ?? ""],
    queryFn: ({ signal }) => {
      if (previewMode) {
        return Promise.resolve(buildPreviewMapDeals({ pairs }));
      }
      if (!bbox) {
        throw new Error("Missing map bounding box");
      }
      return fetchMapDeals({ bbox, pairs, limit: 500 }, signal);
    },
    enabled: enabled && (previewMode || Boolean(bbox)),
    placeholderData: keepPreviousData,
    staleTime: 30_000,
  });
}

export interface UseStoreDetailArgs {
  storeId: string | null;
  lat: number;
  lng: number;
  pairs: string | undefined;
  previewMode: boolean;
}

export function useStoreDetail(args: UseStoreDetailArgs) {
  const { storeId, lat, lng, pairs, previewMode } = args;
  return useQuery<StoreDetailResponse>({
    queryKey: ["stores", storeId, previewMode, lat, lng, pairs ?? ""],
    queryFn: ({ signal }) => {
      if (!storeId) throw new Error("Missing storeId");
      if (previewMode) {
        const fixture = buildPreviewStoreDetail({ storeId, lat, lng });
        if (!fixture) throw new Error("Store not found");
        return Promise.resolve(fixture);
      }
      return fetchStoreDetail({ storeId, lat, lng, pairs }, signal);
    },
    enabled: Boolean(storeId),
    staleTime: 60_000,
  });
}
