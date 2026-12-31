import { Suspense, lazy, useCallback, useEffect, useMemo, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { isDefaultPreviewHost } from "./api/client";
import { useCatalogMeta } from "./api/hooks";
import { AppHeader } from "./components/AppHeader";
import { BottomNav } from "./components/BottomNav";
import { LocationPickerDialog } from "./components/LocationPickerDialog";
import { PaymentFilterBar } from "./components/PaymentFilterBar";
import { StoreDetailSheet } from "./components/StoreDetailSheet";
import { ListaTab } from "./features/lista/ListaTab";
import { HoyTab } from "./features/today/HoyTab";
import { trackEvent } from "./lib/analytics";
import {
  readStoredLocation,
  saveStoredLocation,
  type StoredLocation,
} from "./lib/locationStorage";
import {
  EMPTY_PAYMENT_FILTERS,
  hasActivePaymentFilters,
  readStoredPaymentFilters,
  savePaymentFilters,
  serializePaymentPairs,
  type PaymentFilterState,
} from "./lib/paymentFilters";
import { PREVIEW_CATALOG_META } from "./lib/previewFixtures";
import { getTabTitle, navigateToTab, parseTabFromPath, type TabId } from "./lib/router";
import { getUncheckedListCategories, readShoppingListItems } from "./lib/shoppingListStorage";
import {
  applyTheme,
  getSystemTheme,
  readStoredTheme,
  saveThemePreference,
  type ResolvedTheme,
  type ThemePreference,
} from "./lib/theme";

const LazyMapaTab = lazy(() =>
  import("./features/map/MapaTab").then((mod) => ({ default: mod.MapaTab })),
);

function AppShell() {
  const [activeTab, setActiveTab] = useState<TabId>(() =>
    typeof window === "undefined" ? "hoy" : parseTabFromPath(window.location.pathname),
  );
  const [location, setLocation] = useState<StoredLocation>(() => readStoredLocation());
  const [locationDialogOpen, setLocationDialogOpen] = useState(false);
  const [paymentFilters, setPaymentFilters] = useState<PaymentFilterState>(() =>
    readStoredPaymentFilters(),
  );
  const [themePref, setThemePref] = useState<ThemePreference>(() => readStoredTheme());
  const [resolvedTheme, setResolvedTheme] = useState<ResolvedTheme>(() =>
    applyTheme(readStoredTheme()),
  );
  const [selectedStoreId, setSelectedStoreId] = useState<string | null>(null);
  const [previewMode, setPreviewMode] = useState<boolean>(() => isDefaultPreviewHost());

  const [listCategories, setListCategories] = useState<Set<string>>(() =>
    getUncheckedListCategories(),
  );
  const [uncheckedListCount, setUncheckedListCount] = useState<number>(
    () => readShoppingListItems().filter((i) => !i.checked).length,
  );

  // Sync URL back/forward navigation & tab document titles.
  useEffect(() => {
    document.title = getTabTitle(activeTab);
    const onPopState = () => {
      setActiveTab(parseTabFromPath(window.location.pathname));
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, [activeTab]);

  // Keep resolvedTheme synchronized with system appearance when no explicit override is set.
  useEffect(() => {
    setResolvedTheme(applyTheme(themePref));
    if (themePref !== "system" || !window.matchMedia) return;
    const mq = window.matchMedia("(prefers-color-scheme: light)");
    const handleChange = () => setResolvedTheme(applyTheme("system"));
    mq.addEventListener("change", handleChange);
    return () => mq.removeEventListener("change", handleChange);
  }, [themePref]);

  // Re-read shopping list storage when switching tabs or focusing the window.
  useEffect(() => {
    const syncList = () => {
      setListCategories(getUncheckedListCategories());
      setUncheckedListCount(readShoppingListItems().filter((i) => !i.checked).length);
    };
    syncList();
    window.addEventListener("storage", syncList);
    window.addEventListener("focus", syncList);
    return () => {
      window.removeEventListener("storage", syncList);
      window.removeEventListener("focus", syncList);
    };
  }, [activeTab]);

  const catalogQuery = useCatalogMeta(previewMode);
  const catalogMeta = catalogQuery.data ?? PREVIEW_CATALOG_META;

  const categoryLabelMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const cat of catalogMeta.categories) {
      map.set(cat.slug, cat.label);
    }
    return map;
  }, [catalogMeta.categories]);

  const pairs = useMemo(() => serializePaymentPairs(paymentFilters), [paymentFilters]);

  const handleSelectTab = useCallback((tab: TabId) => {
    setActiveTab(tab);
    navigateToTab(tab);
  }, []);

  const handleUpdateLocation = useCallback((next: StoredLocation) => {
    setLocation(next);
    saveStoredLocation(next);
  }, []);

  const handleChangePaymentFilters = useCallback(
    (next: PaymentFilterState, toggledKey: string) => {
      setPaymentFilters(next);
      savePaymentFilters(next);
      trackEvent("filter_toggled", {
        method: toggledKey,
        active_count: next.banks.length + next.methods.length,
      });
    },
    [],
  );

  const handleClearFilters = useCallback(() => {
    setPaymentFilters(EMPTY_PAYMENT_FILTERS);
    savePaymentFilters(EMPTY_PAYMENT_FILTERS);
    trackEvent("filter_toggled", { method: "all", active_count: 0 });
  }, []);

  const handleExpandRadius = useCallback(() => {
    const nextRadius =
      location.radiusM === 1000 ? 2500 : location.radiusM === 2500 ? 5000 : 10000;
    const next: StoredLocation = { ...location, radiusM: nextRadius };
    setLocation(next);
    saveStoredLocation(next);
  }, [location]);

  const handleToggleTheme = useCallback(() => {
    const current = themePref === "system" ? getSystemTheme() : themePref;
    const next: ThemePreference = current === "dark" ? "light" : "dark";
    setThemePref(next);
    saveThemePreference(next);
    setResolvedTheme(applyTheme(next));
  }, [themePref]);

  const handleOpenStore = useCallback(
    (storeId: string, source: "hoy_top" | "hoy_category" | "hoy_onestop" | "mapa_pin") => {
      setSelectedStoreId(storeId);
      trackEvent("store_sheet_opened", { store_id: storeId, source });
    },
    [],
  );

  const isMapTab = activeTab === "mapa";

  return (
    <div
      className={`flex flex-col bg-[var(--bg-canvas)] text-[var(--text-primary)] ${
        isMapTab ? "h-[100dvh] overflow-hidden" : "min-h-[100dvh]"
      }`}
    >
      <div className="sticky top-0 z-20 shrink-0">
        <AppHeader
          location={location}
          resolvedTheme={resolvedTheme}
          previewMode={previewMode}
          onOpenLocationPicker={() => setLocationDialogOpen(true)}
          onToggleTheme={handleToggleTheme}
        />
        {(activeTab === "hoy" || activeTab === "mapa") && (
          <PaymentFilterBar
            paymentMethods={catalogMeta.payment_methods}
            bankIssuers={catalogMeta.bank_issuers}
            filters={paymentFilters}
            onChangeFilters={handleChangePaymentFilters}
          />
        )}
      </div>

      {isMapTab ? (
        <main className="relative flex min-h-0 flex-1 flex-col pb-[calc(56px+env(safe-area-inset-bottom))]">
          <Suspense
            fallback={
              <div className="flex flex-1 items-center justify-center p-6 text-sm text-[var(--text-secondary)]">
                Cargando mapa...
              </div>
            }
          >
            <LazyMapaTab
              location={location}
              pairs={pairs}
              resolvedTheme={resolvedTheme}
              previewMode={previewMode}
              onSelectStore={(storeId) => handleOpenStore(storeId, "mapa_pin")}
              onUpdateLocation={handleUpdateLocation}
            />
          </Suspense>
        </main>
      ) : (
        <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col px-3 pt-5 pb-[calc(88px+env(safe-area-inset-bottom))] sm:px-4">
          {activeTab === "hoy" && (
            <HoyTab
              location={location}
              pairs={pairs}
              hasActiveFilters={hasActivePaymentFilters(paymentFilters)}
              highlightedCategories={listCategories}
              previewMode={previewMode}
              onSelectStore={handleOpenStore}
              onClearFilters={handleClearFilters}
              onExpandRadius={handleExpandRadius}
              onEnablePreviewMode={() => setPreviewMode(true)}
            />
          )}

          {activeTab === "lista" && <ListaTab onGoToHoy={() => handleSelectTab("hoy")} />}
        </main>
      )}

      <BottomNav
        activeTab={activeTab}
        onSelectTab={handleSelectTab}
        uncheckedListCount={uncheckedListCount}
      />

      <LocationPickerDialog
        open={locationDialogOpen}
        onOpenChange={setLocationDialogOpen}
        barrios={catalogMeta.barrios}
        location={location}
        onSelectLocation={handleUpdateLocation}
      />

      <StoreDetailSheet
        storeId={selectedStoreId}
        lat={location.lat}
        lng={location.lng}
        pairs={pairs}
        previewMode={previewMode}
        categoryLabelMap={categoryLabelMap}
        onClose={() => setSelectedStoreId(null)}
        onSelectStoreId={(nextId) => setSelectedStoreId(nextId)}
      />
    </div>
  );
}

export default function App() {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            retry: 1,
            refetchOnWindowFocus: false,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      <AppShell />
    </QueryClientProvider>
  );
}
