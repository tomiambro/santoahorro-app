import { ChevronDown, MapPin, Moon, Sun } from "lucide-react";

import type { StoredLocation } from "../lib/locationStorage";
import type { ResolvedTheme } from "../lib/theme";

interface AppHeaderProps {
  location: StoredLocation;
  resolvedTheme: ResolvedTheme;
  previewMode: boolean;
  onOpenLocationPicker: () => void;
  onToggleTheme: () => void;
}

function formatShortRadius(meters: number): string {
  if (meters === 1000) return "1 km";
  if (meters === 2500) return "2,5 km";
  if (meters === 5000) return "5 km";
  return `${Math.round(meters / 1000)} km`;
}

export function AppHeader({
  location,
  resolvedTheme,
  previewMode,
  onOpenLocationPicker,
  onToggleTheme,
}: AppHeaderProps) {
  return (
    <header className="sticky top-0 z-20 border-b border-[var(--border-subtle)] bg-[var(--bg-canvas)]/92 backdrop-blur-md">
      <div className="mx-auto flex w-full max-w-3xl items-center justify-between gap-2 px-3 py-2 sm:px-4">
        <div className="flex min-w-0 items-center gap-2">
          <img
            src="/favicon.svg"
            alt=""
            width={28}
            height={28}
            className="h-7 w-7 shrink-0 rounded-lg"
          />
          <span className="hidden text-sm font-semibold tracking-tight text-[var(--text-primary)] sm:inline">
            santoahorro.ar
          </span>
          {previewMode && (
            <span
              data-testid="preview-mode-pill"
              className="hidden shrink-0 rounded-full border border-[var(--prov-vecinos-border)] bg-[var(--prov-vecinos-bg)] px-2 py-0.5 text-[11px] font-medium text-[var(--prov-vecinos-text)] md:inline-flex"
            >
              Vista previa
            </span>
          )}
        </div>

        <button
          type="button"
          onClick={onOpenLocationPicker}
          data-testid="location-picker-trigger"
          aria-label={`Cambiar ubicación actual: ${location.label}, radio ${formatShortRadius(location.radiusM)}`}
          className="flex min-h-[44px] max-w-[65vw] min-w-0 flex-1 items-center justify-center gap-1.5 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 text-sm font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--border-strong)] hover:bg-[var(--bg-elevated)] sm:max-w-xs sm:flex-initial"
        >
          <MapPin
            className="h-4 w-4 shrink-0 text-[var(--highlight-accent)]"
            aria-hidden="true"
          />
          <span className="truncate">{location.label}</span>
          {location.radiusM !== 2500 && (
            <span className="tabular-nums shrink-0 rounded bg-[var(--bg-elevated)] px-1.5 py-0.5 text-[11px] font-medium text-[var(--text-secondary)]">
              {formatShortRadius(location.radiusM)}
            </span>
          )}
          <ChevronDown
            className="h-3.5 w-3.5 shrink-0 text-[var(--text-secondary)]"
            aria-hidden="true"
          />
        </button>

        <button
          type="button"
          onClick={onToggleTheme}
          data-testid="theme-toggle"
          aria-label={resolvedTheme === "dark" ? "Cambiar a modo claro" : "Cambiar a modo oscuro"}
          title={resolvedTheme === "dark" ? "Modo claro" : "Modo oscuro"}
          className="inline-flex h-[44px] w-[44px] shrink-0 items-center justify-center rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)] transition-colors hover:border-[var(--border-strong)] hover:bg-[var(--bg-elevated)]"
        >
          {resolvedTheme === "dark" ? (
            <Sun className="h-[18px] w-[18px]" aria-hidden="true" />
          ) : (
            <Moon className="h-[18px] w-[18px]" aria-hidden="true" />
          )}
        </button>
      </div>
    </header>
  );
}
