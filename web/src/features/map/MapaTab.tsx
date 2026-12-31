import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  setWorkerUrl,
  type GeoJSONSource,
} from "maplibre-gl";
import maplibreWorkerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { AlertCircle, LocateFixed, MapPin, RefreshCw } from "lucide-react";

setWorkerUrl(maplibreWorkerUrl);

import type { MapStorePin } from "../../api/client";
import { useMapDeals } from "../../api/hooks";
import { trackEvent } from "../../lib/analytics";
import {
  formatBenefitHeadline,
  formatBenefitPin,
  formatPaymentLabel,
  getContrastInk,
} from "../../lib/formatters";
import { requestBrowserLocation, type StoredLocation } from "../../lib/locationStorage";
import type { ResolvedTheme } from "../../lib/theme";
import { BenefitBadge } from "../../components/BenefitBadge";
import { ProvenanceBadge } from "../../components/ProvenanceBadge";
import { clampBboxToMaxSpan, desaturateMapLayers, getMapStyleUrl, isWebGLAvailable } from "./mapStyle";

interface MapaTabProps {
  location: StoredLocation;
  pairs: string | undefined;
  resolvedTheme: ResolvedTheme;
  previewMode: boolean;
  onSelectStore: (storeId: string) => void;
  onUpdateLocation: (next: StoredLocation) => void;
}

const SOURCE_ID = "santoahorro-deals";
const ANCHOR_LAYER_ID = "santoahorro-deals-anchor";

function pinsToGeoJson(pins: MapStorePin[]) {
  return {
    type: "FeatureCollection" as const,
    features: pins.map((pin) => ({
      type: "Feature" as const,
      id: pin.store_id,
      geometry: {
        type: "Point" as const,
        coordinates: [pin.lng, pin.lat] as [number, number],
      },
      properties: {
        store_id: pin.store_id,
        name: pin.name,
        benefit_type: pin.benefit_type,
        percent_off: pin.percent_off ?? -1,
        installments_count: pin.installments_count ?? 0,
        accent_hex: pin.accent_hex,
        payment_method_name: pin.payment_method_name,
        bank_issuer_name: pin.bank_issuer_name ?? "",
        extra_discounts_count: pin.extra_discounts_count,
      },
    })),
  };
}

function buildInitialBbox(lat: number, lng: number): string {
  return clampBboxToMaxSpan({
    west: lng - 0.035,
    south: lat - 0.025,
    east: lng + 0.035,
    north: lat + 0.025,
  });
}

export function MapaTab({
  location,
  pairs,
  resolvedTheme,
  previewMode,
  onSelectStore,
  onUpdateLocation,
}: MapaTabProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markersRef = useRef<globalThis.Map<string, Marker>>(new globalThis.Map());
  const userMarkerRef = useRef<Marker | null>(null);
  const debounceRef = useRef<number | null>(null);
  const lastThemeRef = useRef<ResolvedTheme>(resolvedTheme);
  const pinsRef = useRef<MapStorePin[]>([]);
  const onSelectStoreRef = useRef(onSelectStore);
  onSelectStoreRef.current = onSelectStore;

  const webglSupported = useMemo(() => isWebGLAvailable(), []);
  const [mapFailed, setMapFailed] = useState(false);
  const [mapReady, setMapReady] = useState(false);
  const [gpsLoading, setGpsLoading] = useState(false);
  const [gpsError, setGpsError] = useState<string | null>(null);
  const [bbox, setBbox] = useState<string>(() => buildInitialBbox(location.lat, location.lng));

  const mapQuery = useMapDeals({
    bbox,
    pairs,
    previewMode,
    enabled: true,
  });

  const pins = useMemo(() => mapQuery.data?.pins ?? [], [mapQuery.data?.pins]);
  pinsRef.current = pins;

  useEffect(() => {
    trackEvent("map_tab_opened", {
      barrio: location.barrioSlug ?? "gps",
      preview_mode: previewMode,
    });
    // Track once per mount when the user enters Mapa tab.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const clearMarkers = useCallback(() => {
    for (const marker of markersRef.current.values()) {
      marker.remove();
    }
    markersRef.current.clear();
  }, []);

  const syncMarkers = useCallback(() => {
    const map = mapRef.current;
    if (!map || !map.getSource(SOURCE_ID)) return;

    const features = map.querySourceFeatures(SOURCE_ID);
    const activeKeys = new Set<string>();
    const nextMarkers = markersRef.current;

    for (const feature of features) {
      if (feature.geometry.type !== "Point") continue;
      const coords = feature.geometry.coordinates as [number, number];
      const props = (feature.properties ?? {}) as Record<string, unknown>;
      const isCluster = Boolean(props.cluster);

      if (isCluster) {
        const clusterId = Number(props.cluster_id);
        const pointCount = Number(props.point_count ?? 0);
        const key = `c:${clusterId}`;
        if (activeKeys.has(key)) continue;
        activeKeys.add(key);

        if (!nextMarkers.has(key)) {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "sh-map-cluster";
          btn.setAttribute("data-testid", "map-cluster");
          btn.setAttribute("aria-label", `Agrupación de ${pointCount} comercios. Tocá para acercar.`);
          btn.textContent = String(pointCount);
          btn.addEventListener("click", (e) => {
            e.stopPropagation();
            const source = map.getSource(SOURCE_ID) as GeoJSONSource | undefined;
            if (!source) return;
            source
              .getClusterExpansionZoom(clusterId)
              .then((zoom) => {
                map.easeTo({ center: coords, zoom: Math.min(zoom + 0.5, 17) });
              })
              .catch(() => {
                map.easeTo({ center: coords, zoom: Math.min(map.getZoom() + 2, 17) });
              });
          });
          const wrapper = document.createElement("div");
          wrapper.className = "sh-marker-root";
          wrapper.appendChild(btn);
          const marker = new Marker({ element: wrapper, anchor: "center" })
            .setLngLat(coords)
            .addTo(map);
          nextMarkers.set(key, marker);
        } else {
          nextMarkers.get(key)?.setLngLat(coords);
        }
      } else {
        const storeId = String(props.store_id ?? "");
        if (!storeId) continue;
        const key = `s:${storeId}`;
        if (activeKeys.has(key)) continue;
        activeKeys.add(key);

        if (!nextMarkers.has(key)) {
          const benefitType = String(props.benefit_type ?? "cashback");
          const rawPercent = Number(props.percent_off);
          const percentOff = Number.isFinite(rawPercent) && rawPercent > 0 ? rawPercent : null;
          const rawInst = Number(props.installments_count);
          const installmentsCount = Number.isFinite(rawInst) && rawInst > 0 ? rawInst : null;
          const accentHex = String(props.accent_hex ?? "#00B87C");
          const name = String(props.name ?? "Comercio");
          const pmName = String(props.payment_method_name ?? "");
          const bankName = String(props.bank_issuer_name ?? "") || null;
          const extraCount = Number(props.extra_discounts_count ?? 0);

          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "sh-map-pin";
          btn.setAttribute("data-testid", "map-pin");
          btn.style.backgroundColor = accentHex;
          btn.style.color = getContrastInk(accentHex);

          const labelSpan = document.createElement("span");
          labelSpan.textContent = formatBenefitPin(benefitType, percentOff, installmentsCount);
          btn.appendChild(labelSpan);

          if (extraCount > 0) {
            const badge = document.createElement("span");
            badge.className = "sh-map-pin-badge";
            badge.textContent = `+${extraCount}`;
            btn.appendChild(badge);
          }

          const headline = formatBenefitHeadline(benefitType, percentOff, installmentsCount);
          const paymentSummary = formatPaymentLabel(pmName, bankName);
          btn.setAttribute("aria-label", `${name}: ${headline} con ${paymentSummary}`);
          btn.addEventListener("click", (e) => {
            e.stopPropagation();
            onSelectStoreRef.current(storeId);
          });

          const wrapper = document.createElement("div");
          wrapper.className = "sh-marker-root";
          wrapper.appendChild(btn);
          const marker = new Marker({ element: wrapper, anchor: "bottom" })
            .setLngLat(coords)
            .addTo(map);
          nextMarkers.set(key, marker);
        } else {
          nextMarkers.get(key)?.setLngLat(coords);
        }
      }
    }

    for (const [key, marker] of nextMarkers.entries()) {
      if (!activeKeys.has(key)) {
        marker.remove();
        nextMarkers.delete(key);
      }
    }
  }, []);

  const ensureDealsSource = useCallback(
    (map: MapLibreMap) => {
      desaturateMapLayers(map);
      if (!map.getSource(SOURCE_ID)) {
        map.addSource(SOURCE_ID, {
          type: "geojson",
          data: pinsToGeoJson(pinsRef.current),
          cluster: true,
          clusterMaxZoom: 14,
          clusterRadius: 46,
        });
      }
      if (!map.getLayer(ANCHOR_LAYER_ID)) {
        // Invisible anchor layer ensures MapLibre computes clustered features for HTML markers.
        map.addLayer({
          id: ANCHOR_LAYER_ID,
          type: "circle",
          source: SOURCE_ID,
          paint: {
            "circle-radius": 1,
            "circle-opacity": 0,
          },
        });
      }
      syncMarkers();
    },
    [syncMarkers],
  );

  // Initialize MapLibre instance once when WebGL is available.
  useEffect(() => {
    if (!webglSupported || !containerRef.current || mapRef.current) return;

    let map: MapLibreMap;
    try {
      map = new MapLibreMap({
        container: containerRef.current,
        style: getMapStyleUrl(resolvedTheme),
        center: [location.lng, location.lat],
        zoom: 13.5,
        attributionControl: { compact: true },
        maxZoom: 18,
        minZoom: 9,
      });
    } catch {
      setMapFailed(true);
      return;
    }

    mapRef.current = map;
    lastThemeRef.current = resolvedTheme;
    map.addControl(new NavigationControl({ showCompass: false }), "bottom-right");

    const scheduleBboxUpdate = () => {
      if (debounceRef.current !== null) {
        window.clearTimeout(debounceRef.current);
      }
      debounceRef.current = window.setTimeout(() => {
        const bounds = map.getBounds();
        setBbox(
          clampBboxToMaxSpan({
            west: bounds.getWest(),
            south: bounds.getSouth(),
            east: bounds.getEast(),
            north: bounds.getNorth(),
          }),
        );
      }, 250);
    };

    map.on("style.load", () => {
      ensureDealsSource(map);
      setMapReady(true);
    });

    map.on("load", () => {
      ensureDealsSource(map);
      setMapReady(true);
      scheduleBboxUpdate();
    });

    map.on("moveend", () => {
      scheduleBboxUpdate();
      syncMarkers();
    });

    map.on("sourcedata", (event) => {
      if (event.sourceId === SOURCE_ID && event.isSourceLoaded) {
        syncMarkers();
      }
    });

    map.on("idle", () => {
      syncMarkers();
    });

    map.on("error", () => {
      // Do not tear down the map on transient tile errors; only mark failed if style never loaded.
      if (!map.isStyleLoaded()) {
        setMapReady(false);
      }
    });

    return () => {
      if (debounceRef.current !== null) {
        window.clearTimeout(debounceRef.current);
      }
      clearMarkers();
      userMarkerRef.current?.remove();
      userMarkerRef.current = null;
      map.remove();
      mapRef.current = null;
    };
    // Intentionally initialize MapLibre once per mount; theme/location updates handled below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [webglSupported, ensureDealsSource, clearMarkers, syncMarkers]);

  // Swap basemap style cleanly when Dark/Light mode changes.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || lastThemeRef.current === resolvedTheme) return;
    lastThemeRef.current = resolvedTheme;
    clearMarkers();
    map.setStyle(getMapStyleUrl(resolvedTheme));
  }, [resolvedTheme, clearMarkers]);

  // Push fresh pins into the GeoJSON source whenever query data changes.
  const pinsSignature = useMemo(
    () =>
      pins
        .map((p) => `${p.store_id}:${p.percent_off ?? ""}:${p.installments_count ?? ""}:${p.accent_hex}:${p.extra_discounts_count}`)
        .join("|"),
    [pins],
  );
  const lastPinsSignatureRef = useRef<string>("");

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const source = map.getSource(SOURCE_ID) as GeoJSONSource | undefined;
    if (!source) return;
    if (lastPinsSignatureRef.current === pinsSignature) return;
    lastPinsSignatureRef.current = pinsSignature;
    clearMarkers();
    source.setData(pinsToGeoJson(pins));
    window.requestAnimationFrame(() => syncMarkers());
  }, [pins, pinsSignature, mapReady, clearMarkers, syncMarkers]);

  // Recenter map and update user location dot whenever selected location changes.
  useEffect(() => {
    const map = mapRef.current;
    setBbox(buildInitialBbox(location.lat, location.lng));
    if (!map) return;

    map.flyTo({ center: [location.lng, location.lat], zoom: 13.5, duration: 500 });

    if (!userMarkerRef.current) {
      const wrapper = document.createElement("div");
      wrapper.className = "sh-marker-root";
      const dot = document.createElement("div");
      dot.className = "sh-user-dot";
      dot.setAttribute("aria-hidden", "true");
      wrapper.appendChild(dot);
      userMarkerRef.current = new Marker({ element: wrapper, anchor: "center" })
        .setLngLat([location.lng, location.lat])
        .addTo(map);
    } else {
      userMarkerRef.current.setLngLat([location.lng, location.lat]);
    }
  }, [location.lat, location.lng]);

  const handleRecenterGps = async () => {
    setGpsLoading(true);
    setGpsError(null);
    try {
      const nextLocation = await requestBrowserLocation(location.radiusM);
      onUpdateLocation(nextLocation);
    } catch (err) {
      setGpsError(err instanceof Error ? err.message : "No pudimos obtener tu ubicación.");
      mapRef.current?.flyTo({ center: [location.lng, location.lat], zoom: 14, duration: 400 });
    } finally {
      setGpsLoading(false);
    }
  };

  if (!webglSupported || mapFailed) {
    return (
      <section aria-labelledby="mapa-heading" className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-3 py-4 sm:px-4">
        <div className="flex flex-col gap-1">
          <h1
            id="mapa-heading"
            className="m-0 text-xl font-semibold tracking-tight text-[var(--text-primary)]"
          >
            Mapa de descuentos
          </h1>
          <p className="m-0 text-xs text-[var(--text-secondary)]">
            Tu dispositivo no habilitó WebGL para el mapa interactivo. Te mostramos los comercios
            cercanos en {location.label}.
          </p>
        </div>

        <div className="flex flex-col gap-2.5">
          {pins.length === 0 ? (
            <div className="flex flex-col items-center gap-2 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6 text-center">
              <MapPin className="h-5 w-5 text-[var(--text-secondary)]" aria-hidden="true" />
              <p className="m-0 text-sm text-[var(--text-secondary)]">
                No encontramos comercios para los filtros seleccionados en esta zona.
              </p>
            </div>
          ) : (
            pins.map((pin) => (
              <button
                key={pin.store_id}
                type="button"
                onClick={() => onSelectStore(pin.store_id)}
                className="flex min-h-[72px] w-full items-center gap-3 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3.5 py-3 text-left transition-colors hover:bg-[var(--bg-elevated)]"
              >
                <BenefitBadge
                  benefitType={pin.benefit_type}
                  percentOff={pin.percent_off}
                  installmentsCount={pin.installments_count}
                  accentHex={pin.accent_hex}
                  size="sm"
                />
                <div className="flex min-w-0 flex-1 flex-col gap-1">
                  <span className="truncate text-sm font-semibold text-[var(--text-primary)]">
                    {pin.name}
                  </span>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-xs text-[var(--text-secondary)]">
                      {formatPaymentLabel(pin.payment_method_name, pin.bank_issuer_name)}
                    </span>
                    <ProvenanceBadge source={pin.source} compact />
                  </div>
                </div>
              </button>
            ))
          )}
        </div>
      </section>
    );
  }

  return (
    <section aria-labelledby="mapa-heading" className="relative flex-1 w-full min-h-[420px]">
      <h1 id="mapa-heading" className="sr-only">
        Mapa de descuentos en AMBA
      </h1>

      <div
        ref={containerRef}
        data-testid="maplibre-container"
        className="absolute inset-0 h-full w-full"
      />

      {/* Top status pill inside map viewport */}
      <div className="pointer-events-none absolute inset-x-3 top-3 z-10 flex items-start justify-between gap-2">
        <div className="pointer-events-auto inline-flex items-center gap-2 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)]/92 px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] shadow-[var(--shadow-pin)] backdrop-blur-md">
          <span className="tabular-nums">
            {mapQuery.isFetching
              ? "Actualizando zona..."
              : mapQuery.data?.truncated
                ? `Mostrando ${pins.length} (acercá el mapa)`
                : `${pins.length} ${pins.length === 1 ? "comercio" : "comercios"}`}
          </span>
        </div>

        {mapQuery.isError && (
          <button
            type="button"
            onClick={() => void mapQuery.refetch()}
            className="pointer-events-auto inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-[var(--prov-vecinos-border)] bg-[var(--bg-surface)] px-3 text-xs font-medium text-[var(--prov-vecinos-text)] shadow-[var(--shadow-pin)]"
          >
            <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Reintentar
          </button>
        )}
      </div>

      {gpsError && (
        <div
          role="status"
          className="absolute right-16 bottom-12 left-3 z-10 rounded-xl border border-[var(--prov-vecinos-border)] bg-[var(--bg-surface)]/95 px-3 py-2 text-xs text-[var(--prov-vecinos-text)] shadow-[var(--shadow-pin)] backdrop-blur-md"
        >
          {gpsError}
        </div>
      )}

      {/* Floating GPS re-center button positioned above MapLibre zoom controls */}
      <button
        type="button"
        onClick={handleRecenterGps}
        disabled={gpsLoading}
        aria-label="Centrar en mi ubicación actual"
        title="Centrar en mi ubicación actual"
        className="absolute right-[10px] bottom-[152px] z-10 inline-flex h-[44px] w-[44px] items-center justify-center rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-[var(--shadow-pin)] transition-colors hover:bg-[var(--bg-elevated)] disabled:opacity-60"
      >
        <LocateFixed className={`h-5 w-5 ${gpsLoading ? "animate-pulse" : ""}`} aria-hidden="true" />
      </button>
    </section>
  );
}
