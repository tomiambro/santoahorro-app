export type TabId = "hoy" | "mapa" | "lista";

const TAB_PATHS: Record<TabId, string> = {
  hoy: "/",
  mapa: "/mapa",
  lista: "/lista",
};

const TAB_TITLES: Record<TabId, string> = {
  hoy: "santoahorro.ar — Descuentos hoy en AMBA",
  mapa: "Mapa de descuentos — santoahorro.ar",
  lista: "Lista de compras — santoahorro.ar",
};

export function parseTabFromPath(pathname: string): TabId {
  const clean = pathname.replace(/\/+$/, "").toLowerCase();
  if (clean === "/mapa") return "mapa";
  if (clean === "/lista") return "lista";
  return "hoy";
}

export function getTabPath(tab: TabId): string {
  return TAB_PATHS[tab];
}

export function getTabTitle(tab: TabId): string {
  return TAB_TITLES[tab];
}

export function navigateToTab(tab: TabId, replace = false): void {
  if (typeof window === "undefined") return;
  const targetPath = getTabPath(tab);
  if (window.location.pathname !== targetPath) {
    if (replace) {
      window.history.replaceState({ tab }, "", targetPath);
    } else {
      window.history.pushState({ tab }, "", targetPath);
    }
  }
  document.title = getTabTitle(tab);
}
