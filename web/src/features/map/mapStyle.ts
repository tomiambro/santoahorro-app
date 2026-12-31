import type { Map as MapLibreMap } from "maplibre-gl";

import type { ResolvedTheme } from "../../lib/theme";

const DEFAULT_DARK_STYLE_URL = "https://tiles.openfreemap.org/styles/dark";
const DEFAULT_LIGHT_STYLE_URL = "https://tiles.openfreemap.org/styles/positron";

export function getMapStyleUrl(theme: ResolvedTheme): string {
  const custom = import.meta.env.VITE_MAP_STYLE_URL?.trim();
  if (custom) return custom;
  return theme === "light" ? DEFAULT_LIGHT_STYLE_URL : DEFAULT_DARK_STYLE_URL;
}

/**
 * Strip noisy commercial POI symbol layers so santoahorro.ar discount pins remain
 * the only vibrant, high-signal layer on the base map (North Star Section 7.4).
 */
export function desaturateMapLayers(map: MapLibreMap): void {
  try {
    const layers = map.getStyle()?.layers ?? [];
    for (const layer of layers) {
      if (layer.type !== "symbol") continue;
      const id = layer.id.toLowerCase();
      if (
        id.includes("poi") ||
        id.includes("shop") ||
        id.includes("store") ||
        id.includes("amenity")
      ) {
        if (map.getLayer(layer.id)) {
          map.setLayoutProperty(layer.id, "visibility", "none");
        }
      }
    }
  } catch {
    // Ignore style mutation errors on custom tile providers.
  }
}

export interface SimpleBounds {
  west: number;
  south: number;
  east: number;
  north: number;
}

/**
 * Clamp a map viewport bounding box to <= maxSpanDeg so GET /api/deals/map
 * never exceeds the backend's 2.0-degree span guardrail.
 */
export function clampBboxToMaxSpan(bounds: SimpleBounds, maxSpanDeg = 1.9): string {
  const centerLng = (bounds.west + bounds.east) / 2;
  const centerLat = (bounds.south + bounds.north) / 2;
  const lngSpan = Math.min(Math.max(bounds.east - bounds.west, 0.01), maxSpanDeg);
  const latSpan = Math.min(Math.max(bounds.north - bounds.south, 0.01), maxSpanDeg);

  const west = Math.max(-180, centerLng - lngSpan / 2);
  const east = Math.min(180, centerLng + lngSpan / 2);
  const south = Math.max(-90, centerLat - latSpan / 2);
  const north = Math.min(90, centerLat + latSpan / 2);

  return [west, south, east, north].map((n) => n.toFixed(4)).join(",");
}

export function isWebGLAvailable(): boolean {
  if (typeof document === "undefined") return false;
  try {
    const canvas = document.createElement("canvas");
    return Boolean(canvas.getContext("webgl2") || canvas.getContext("webgl"));
  } catch {
    return false;
  }
}
