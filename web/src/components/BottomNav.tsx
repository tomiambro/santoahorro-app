import { ListChecks, MapPin, Percent } from "lucide-react";

import type { TabId } from "../lib/router";

interface BottomNavProps {
  activeTab: TabId;
  onSelectTab: (tab: TabId) => void;
  uncheckedListCount: number;
}

const NAV_ITEMS: ReadonlyArray<{ id: TabId; label: string; icon: typeof Percent }> = [
  { id: "hoy", label: "Hoy", icon: Percent },
  { id: "mapa", label: "Mapa", icon: MapPin },
  { id: "lista", label: "Lista", icon: ListChecks },
];

export function BottomNav({ activeTab, onSelectTab, uncheckedListCount }: BottomNavProps) {
  return (
    <nav
      aria-label="Navegación principal"
      className="fixed inset-x-0 bottom-0 z-30 border-t border-[var(--border-subtle)] bg-[var(--bg-surface)]/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-md"
    >
      <div className="mx-auto grid w-full max-w-3xl grid-cols-3">
        {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
          const isActive = activeTab === id;
          return (
            <button
              key={id}
              type="button"
              onClick={() => onSelectTab(id)}
              aria-current={isActive ? "page" : undefined}
              className="relative flex min-h-[56px] min-w-[44px] cursor-pointer flex-col items-center justify-center gap-1 border-0 bg-transparent text-xs font-medium transition-colors"
              style={{
                color: isActive ? "var(--text-primary)" : "var(--text-secondary)",
              }}
            >
              {isActive && (
                <span
                  aria-hidden="true"
                  className="absolute top-0 h-[2px] w-10 rounded-full bg-[var(--highlight-accent)]"
                />
              )}
              <span className="relative inline-flex items-center justify-center">
                <Icon className="h-5 w-5" aria-hidden="true" />
                {id === "lista" && uncheckedListCount > 0 && (
                  <span
                    aria-label={`${uncheckedListCount} productos pendientes`}
                    className="tabular-nums absolute -top-1.5 -right-2.5 inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-[var(--highlight-accent)] px-1 text-[10px] font-bold text-[#0A0A0C]"
                  >
                    {uncheckedListCount > 9 ? "9+" : uncheckedListCount}
                  </span>
                )}
              </span>
              <span>{label}</span>
            </button>
          );
        })}
      </div>
    </nav>
  );
}
