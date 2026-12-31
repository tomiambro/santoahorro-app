import { useMemo, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { Check, Loader2, LocateFixed, Search, X } from "lucide-react";

import type { AmbaBarrioOut } from "../api/client";
import { formatZonaAmba, normalizeSearchText } from "../lib/formatters";
import {
  RADIUS_OPTIONS,
  requestBrowserLocation,
  type RadiusOption,
  type StoredLocation,
} from "../lib/locationStorage";

interface LocationPickerDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  barrios: AmbaBarrioOut[];
  location: StoredLocation;
  onSelectLocation: (next: StoredLocation) => void;
}

const ZONA_ORDER = ["caba", "gba_norte", "gba_oeste", "gba_sur"];

export function LocationPickerDialog({
  open,
  onOpenChange,
  barrios,
  location,
  onSelectLocation,
}: LocationPickerDialogProps) {
  const [query, setQuery] = useState("");
  const [gpsStatus, setGpsStatus] = useState<"idle" | "loading" | "error">("idle");
  const [gpsError, setGpsError] = useState<string | null>(null);

  const grouped = useMemo(() => {
    const normalizedQuery = normalizeSearchText(query);
    const filtered = normalizedQuery
      ? barrios.filter(
          (b) =>
            normalizeSearchText(b.label).includes(normalizedQuery) ||
            normalizeSearchText(formatZonaAmba(b.zona_amba)).includes(normalizedQuery),
        )
      : barrios;

    const groups = new Map<string, AmbaBarrioOut[]>();
    for (const zona of ZONA_ORDER) {
      groups.set(zona, []);
    }
    for (const barrio of filtered) {
      const list = groups.get(barrio.zona_amba) ?? [];
      list.push(barrio);
      groups.set(barrio.zona_amba, list);
    }
    return Array.from(groups.entries()).filter(([, items]) => items.length > 0);
  }, [barrios, query]);

  const handleUseGps = async () => {
    setGpsStatus("loading");
    setGpsError(null);
    try {
      const gpsLocation = await requestBrowserLocation(location.radiusM);
      onSelectLocation(gpsLocation);
      setGpsStatus("idle");
      onOpenChange(false);
    } catch (err) {
      setGpsStatus("error");
      setGpsError(
        err instanceof Error
          ? err.message
          : "No pudimos obtener tu ubicación. Elegí tu barrio en la lista.",
      );
    }
  };

  const handleRadiusChange = (radiusM: RadiusOption) => {
    onSelectLocation({ ...location, radiusM });
  };

  const handleSelectBarrio = (barrio: AmbaBarrioOut) => {
    onSelectLocation({
      mode: "barrio",
      barrioSlug: barrio.slug,
      label: barrio.label,
      zonaAmba: barrio.zona_amba,
      lat: barrio.lat,
      lng: barrio.lng,
      radiusM: location.radiusM,
    });
    setQuery("");
    setGpsError(null);
    setGpsStatus("idle");
    onOpenChange(false);
  };

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="sh-overlay fixed inset-0 z-40 bg-[var(--bg-backdrop)] backdrop-blur-[2px]" />
        <Dialog.Content
          aria-describedby="location-dialog-desc"
          className="sh-dialog fixed top-1/2 left-1/2 z-50 flex max-h-[88dvh] w-[calc(100vw-24px)] max-w-md -translate-x-1/2 -translate-y-1/2 flex-col rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-[var(--shadow-dialog)]"
        >
          <div className="flex items-center justify-between gap-2 border-b border-[var(--border-subtle)] px-4 py-3">
            <div>
              <Dialog.Title className="m-0 text-base font-semibold tracking-tight">
                Tu ubicación en AMBA
              </Dialog.Title>
              <Dialog.Description
                id="location-dialog-desc"
                className="m-0 text-xs text-[var(--text-secondary)]"
              >
                Usá GPS o elegí tu barrio o partido para ordenar por cercanía.
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Cerrar selector de ubicación"
                className="inline-flex h-[44px] w-[44px] shrink-0 items-center justify-center rounded-full border border-transparent bg-transparent text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)]"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>

          <div className="flex flex-col gap-3 border-b border-[var(--border-subtle)] p-4">
            <button
              type="button"
              onClick={handleUseGps}
              disabled={gpsStatus === "loading"}
              className="flex min-h-[44px] w-full items-center justify-center gap-2 rounded-xl border border-[var(--highlight-border)] bg-[var(--highlight-bg)] px-4 text-sm font-medium text-[var(--highlight-accent)] transition-opacity hover:opacity-90 disabled:opacity-60"
            >
              {gpsStatus === "loading" ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <LocateFixed className="h-4 w-4" aria-hidden="true" />
              )}
              <span>Usar mi ubicación actual (GPS)</span>
            </button>

            {gpsError && (
              <p role="alert" className="m-0 rounded-lg bg-[var(--prov-vecinos-bg)] px-3 py-2 text-xs text-[var(--prov-vecinos-text)]">
                {gpsError}
              </p>
            )}

            <div className="flex flex-col gap-1.5">
              <span className="text-xs font-medium text-[var(--text-secondary)]">
                Radio de búsqueda
              </span>
              <div className="grid grid-cols-4 gap-1.5" role="group" aria-label="Radio de búsqueda">
                {RADIUS_OPTIONS.map((opt) => {
                  const active = location.radiusM === opt.value;
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() => handleRadiusChange(opt.value)}
                      aria-pressed={active}
                      className={`tabular-nums min-h-[44px] rounded-lg border text-xs font-medium transition-colors ${
                        active
                          ? "border-[var(--highlight-border)] bg-[var(--highlight-bg)] text-[var(--highlight-accent)]"
                          : "border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                      }`}
                    >
                      {opt.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="relative">
              <Search
                className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[var(--text-secondary)]"
                aria-hidden="true"
              />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Buscar barrio o partido (ej. Belgrano, San Martín)"
                aria-label="Buscar barrio o partido"
                className="min-h-[44px] w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)] pr-3 pl-9 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-secondary)] focus:border-[var(--highlight-border)] focus:outline-none"
              />
            </div>
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto px-2 py-2">
            {grouped.length === 0 ? (
              <p className="px-3 py-6 text-center text-sm text-[var(--text-secondary)]">
                No encontramos barrios para &ldquo;{query}&rdquo;.
              </p>
            ) : (
              grouped.map(([zona, items]) => (
                <div key={zona} className="mb-3 last:mb-0">
                  <p className="m-0 px-3 py-1.5 text-[11px] font-semibold tracking-wider text-[var(--text-secondary)] uppercase">
                    {formatZonaAmba(zona)}
                  </p>
                  <div className="flex flex-col gap-0.5">
                    {items.map((barrio) => {
                      const isSelected =
                        location.mode === "barrio" && location.barrioSlug === barrio.slug;
                      return (
                        <button
                          key={barrio.slug}
                          type="button"
                          onClick={() => handleSelectBarrio(barrio)}
                          className={`flex min-h-[44px] w-full items-center justify-between gap-2 rounded-xl px-3 text-left text-sm transition-colors ${
                            isSelected
                              ? "bg-[var(--bg-elevated)] font-semibold text-[var(--text-primary)]"
                              : "bg-transparent font-normal text-[var(--text-primary)] hover:bg-[var(--bg-elevated)]"
                          }`}
                        >
                          <span className="truncate">{barrio.label}</span>
                          {isSelected && (
                            <Check
                              className="h-4 w-4 shrink-0 text-[var(--highlight-accent)]"
                              aria-hidden="true"
                            />
                          )}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))
            )}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
