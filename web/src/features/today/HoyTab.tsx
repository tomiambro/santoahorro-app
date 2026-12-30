import { useEffect, useRef, useState } from "react";
import { AlertCircle, ChevronDown, ChevronUp, RefreshCw, SlidersHorizontal } from "lucide-react";

import { useTodayDeals } from "../../api/hooks";
import { trackEvent } from "../../lib/analytics";
import { formatTodayDateAr } from "../../lib/formatters";
import type { StoredLocation } from "../../lib/locationStorage";
import { CategoryWinnersSection } from "./CategoryWinnersSection";
import { DealRowCard } from "./DealRowCard";
import { OneStopSection } from "./OneStopSection";

interface HoyTabProps {
  location: StoredLocation;
  pairs: string | undefined;
  hasActiveFilters: boolean;
  highlightedCategories: Set<string>;
  previewMode: boolean;
  onSelectStore: (storeId: string, source: "hoy_top" | "hoy_category" | "hoy_onestop") => void;
  onClearFilters: () => void;
  onExpandRadius: () => void;
  onEnablePreviewMode: () => void;
}

const INITIAL_LIMIT = 6;
const EXPANDED_LIMIT = 50;

export function HoyTab({
  location,
  pairs,
  hasActiveFilters,
  highlightedCategories,
  previewMode,
  onSelectStore,
  onClearFilters,
  onExpandRadius,
  onEnablePreviewMode,
}: HoyTabProps) {
  const [showAll, setShowAll] = useState(false);
  const lastTrackedKeyRef = useRef<string>("");

  const queryLimit = showAll ? EXPANDED_LIMIT : INITIAL_LIMIT;

  const dealsQuery = useTodayDeals({
    lat: location.lat,
    lng: location.lng,
    barrio: location.mode === "barrio" ? location.barrioSlug : null,
    radiusM: location.radiusM,
    pairs,
    limit: queryLimit,
    previewMode,
  });

  const data = dealsQuery.data;

  useEffect(() => {
    if (!data) return;
    const key = `${location.lat},${location.lng}:${location.radiusM}:${pairs ?? ""}:${previewMode}`;
    if (lastTrackedKeyRef.current === key) return;
    lastTrackedKeyRef.current = key;
    trackEvent("hoy_loaded", {
      barrio: data.barrio ?? "gps",
      total_count: data.total_count,
      has_filters: hasActiveFilters,
      radius_m: location.radiusM,
      preview_mode: previewMode,
    });
  }, [data, hasActiveFilters, location.lat, location.lng, location.radiusM, pairs, previewMode]);

  const handleToggleShowAll = () => {
    const next = !showAll;
    setShowAll(next);
    if (next && data) {
      trackEvent("show_all_clicked", { total_count: data.total_count });
    }
  };

  if (dealsQuery.isLoading && !data) {
    return (
      <div className="flex flex-col gap-5" aria-busy="true" aria-label="Cargando descuentos de hoy">
        <div className="flex flex-col gap-1.5">
          <div className="sh-skeleton h-7 w-64 rounded-lg" />
          <div className="sh-skeleton h-4 w-48 rounded-md" />
        </div>
        <div className="flex flex-col gap-2.5">
          {Array.from({ length: 6 }).map((_, idx) => (
            <div key={idx} className="sh-skeleton h-[76px] w-full rounded-2xl" />
          ))}
        </div>
      </div>
    );
  }

  if (dealsQuery.isError && !data) {
    return (
      <section
        aria-labelledby="hoy-error-heading"
        className="flex flex-col items-center gap-3 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-5 py-8 text-center"
      >
        <span className="inline-flex h-11 w-11 items-center justify-center rounded-full bg-[var(--prov-vecinos-bg)] text-[var(--prov-vecinos-text)]">
          <AlertCircle className="h-5 w-5" aria-hidden="true" />
        </span>
        <h1
          id="hoy-error-heading"
          className="m-0 text-lg font-semibold tracking-tight text-[var(--text-primary)]"
        >
          No pudimos conectar con el catálogo
        </h1>
        <p className="m-0 max-w-sm text-sm leading-relaxed text-[var(--text-secondary)]">
          Verificá que el backend esté disponible o reintentá en unos segundos.
        </p>
        <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
          <button
            type="button"
            onClick={() => void dealsQuery.refetch()}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-[var(--text-primary)] px-4 text-sm font-semibold text-[var(--bg-canvas)] transition-opacity hover:opacity-90"
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Reintentar
          </button>
          <button
            type="button"
            onClick={onEnablePreviewMode}
            className="inline-flex min-h-[44px] items-center rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-4 text-sm font-medium text-[var(--text-primary)] hover:border-[var(--border-strong)]"
          >
            Ver vista de ejemplo
          </button>
        </div>
      </section>
    );
  }

  const topDeals = data?.top_deals ?? [];
  const totalCount = data?.total_count ?? 0;
  const remainingCount = Math.max(0, totalCount - INITIAL_LIMIT);
  const categoryWinners = data?.category_winners ?? [];
  const oneStopBest = data?.one_stop_best ?? null;
  const dateLabel = formatTodayDateAr(data?.effective_date);

  return (
    <div
      className={`flex flex-col gap-7 transition-opacity ${
        dealsQuery.isFetching ? "opacity-80" : "opacity-100"
      }`}
    >
      {/* Section 1: Mejores descuentos hoy */}
      <section aria-labelledby="hoy-heading" className="flex flex-col gap-3">
        <div className="flex flex-col gap-1">
          <div className="flex items-baseline justify-between gap-2">
            <h1
              id="hoy-heading"
              className="m-0 text-xl font-semibold tracking-tight text-[var(--text-primary)] sm:text-2xl"
            >
              Mejores descuentos hoy
            </h1>
            {totalCount > 0 && (
              <span className="tabular-nums shrink-0 text-xs font-medium text-[var(--text-secondary)]">
                {totalCount} {totalCount === 1 ? "comercio" : "comercios"}
              </span>
            )}
          </div>
          <p className="m-0 text-xs text-[var(--text-secondary)] sm:text-sm">
            {dateLabel} · Ordenados por porcentaje en {location.label}.
          </p>
        </div>

        {topDeals.length === 0 ? (
          <div
            data-testid="hoy-empty-state"
            className="flex flex-col items-center gap-3 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-5 py-8 text-center"
          >
            <span className="inline-flex h-11 w-11 items-center justify-center rounded-full bg-[var(--bg-elevated)] text-[var(--text-secondary)]">
              <SlidersHorizontal className="h-5 w-5" aria-hidden="true" />
            </span>
            <p className="m-0 text-sm font-medium text-[var(--text-primary)]">
              No encontramos descuentos hoy con estos filtros
            </p>
            <p className="m-0 max-w-sm text-xs leading-relaxed text-[var(--text-secondary)]">
              Probá limpiar tus medios de pago o ampliar el radio de búsqueda alrededor de{" "}
              {location.label}.
            </p>
            <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
              {hasActiveFilters && (
                <button
                  type="button"
                  onClick={onClearFilters}
                  className="inline-flex min-h-[44px] items-center rounded-xl bg-[var(--text-primary)] px-4 text-sm font-semibold text-[var(--bg-canvas)]"
                >
                  Limpiar filtros
                </button>
              )}
              {location.radiusM < 10000 && (
                <button
                  type="button"
                  onClick={onExpandRadius}
                  className="inline-flex min-h-[44px] items-center rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-4 text-sm font-medium text-[var(--text-primary)]"
                >
                  Ampliar radio
                </button>
              )}
            </div>
          </div>
        ) : (
          <div className="flex flex-col gap-2.5">
            {topDeals.map((deal) => (
              <DealRowCard
                key={deal.chain_id}
                deal={deal}
                onSelect={(storeId) => onSelectStore(storeId, "hoy_top")}
              />
            ))}

            {totalCount > INITIAL_LIMIT && (
              <button
                type="button"
                onClick={handleToggleShowAll}
                data-testid="hoy-show-all-toggle"
                className="inline-flex min-h-[44px] w-full items-center justify-center gap-1.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 text-sm font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--border-strong)] hover:bg-[var(--bg-elevated)]"
              >
                {showAll ? (
                  <>
                    <span>Mostrar menos</span>
                    <ChevronUp className="h-4 w-4" aria-hidden="true" />
                  </>
                ) : (
                  <>
                    <span className="tabular-nums">
                      Ver todos ({totalCount} · +{remainingCount})
                    </span>
                    <ChevronDown className="h-4 w-4" aria-hidden="true" />
                  </>
                )}
              </button>
            )}
          </div>
        )}
      </section>

      {/* Section 2: Comprá [categoría] en: */}
      {categoryWinners.length > 0 && (
        <CategoryWinnersSection
          winners={categoryWinners}
          highlightedCategories={highlightedCategories}
          onSelectStore={(storeId) => onSelectStore(storeId, "hoy_category")}
        />
      )}

      {/* Section 3: Comprá en un solo lugar: */}
      <OneStopSection
        deal={oneStopBest}
        onSelectStore={(storeId) => onSelectStore(storeId, "hoy_onestop")}
      />
    </div>
  );
}
