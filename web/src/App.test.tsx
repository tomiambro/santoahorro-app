import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import { LOCATION_STORAGE_KEY } from "./lib/locationStorage";
import { PAYMENT_PREFS_STORAGE_KEY } from "./lib/paymentFilters";
import {
  buildPreviewMapDeals,
  buildPreviewStoreDetail,
  buildPreviewTodayDeals,
  PREVIEW_CATALOG_META,
} from "./lib/previewFixtures";
import { SHOPPING_LIST_STORAGE_KEY } from "./lib/shoppingListStorage";

function createJsonResponse(payload: unknown): Response {
  return new Response(JSON.stringify(payload), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

function mockBackendApi() {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const rawUrl = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    const url = new URL(rawUrl, "http://localhost");

    if (url.pathname === "/api/catalog/meta") {
      return createJsonResponse(PREVIEW_CATALOG_META);
    }

    if (url.pathname === "/api/deals/today") {
      const lat = Number(url.searchParams.get("lat") ?? -34.5889);
      const lng = Number(url.searchParams.get("lng") ?? -58.4106);
      const barrio = url.searchParams.get("barrio");
      const radius_m = Number(url.searchParams.get("radius_m") ?? 2500);
      const pairs = url.searchParams.get("pairs") ?? undefined;
      const limit = Number(url.searchParams.get("limit") ?? 6);
      return createJsonResponse(
        buildPreviewTodayDeals({ lat, lng, barrio, radius_m, pairs, limit }),
      );
    }

    if (url.pathname === "/api/deals/map") {
      const pairs = url.searchParams.get("pairs") ?? undefined;
      return createJsonResponse(buildPreviewMapDeals({ pairs }));
    }

    if (url.pathname.startsWith("/api/stores/")) {
      const storeId = url.pathname.replace("/api/stores/", "");
      const lat = Number(url.searchParams.get("lat") ?? -34.5889);
      const lng = Number(url.searchParams.get("lng") ?? -58.4106);
      return createJsonResponse(buildPreviewStoreDetail({ storeId, lat, lng }));
    }

    return new Response(JSON.stringify({ detail: "Not found" }), {
      status: 404,
      headers: { "Content-Type": "application/json" },
    });
  });
}

describe("PER-165 App shell, Hoy feed, filters & StoreDetailSheet", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.history.replaceState({}, "", "/");
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders Hoy Sections 1-3 directly with 6 rows, Ver todos toggle, 8 categories, and Lista dots", async () => {
    window.localStorage.setItem(
      SHOPPING_LIST_STORAGE_KEY,
      JSON.stringify([
        { id: "1", text: "Asado", category: "carnes", checked: false },
        { id: "2", text: "Ibuprofeno", category: "farmacia", checked: false },
      ]),
    );
    mockBackendApi();

    render(<App />);

    expect(await screen.findByRole("heading", { name: "Mejores descuentos hoy" })).toBeInTheDocument();

    // Section 1 caps at 6 rows initially and shows Ver todos toggle for 8 total fixtures
    const initialRows = await screen.findAllByTestId("hoy-deal-row");
    expect(initialRows).toHaveLength(6);
    expect(screen.getByTestId("hoy-show-all-toggle")).toHaveTextContent("Ver todos");

    // Expand to see all rows including installments benefit (Jumbo 3 cuotas, never null%)
    fireEvent.click(screen.getByTestId("hoy-show-all-toggle"));
    await waitFor(() => {
      expect(screen.getAllByTestId("hoy-deal-row")).toHaveLength(8);
    });
    expect(screen.getByText("3 cuotas")).toBeInTheDocument();
    expect(screen.queryByText(/null%/i)).not.toBeInTheDocument();
    expect(screen.getByText(/Mín\. \$50\.000/)).toBeInTheDocument();

    // Section 2 renders all 8 categories and highlights Lista categories
    expect(screen.getByTestId("category-card-carnes")).toHaveAttribute("data-in-list", "true");
    expect(screen.getByTestId("category-list-badge-carnes")).toHaveTextContent("En tu lista");
    expect(screen.getByTestId("category-card-farmacia")).toHaveAttribute("data-in-list", "true");
    expect(screen.getByTestId("category-card-panaderia")).toHaveAttribute("data-in-list", "false");

    // Section 3 renders full-basket one-stop recommendation
    expect(screen.getByRole("heading", { name: "Comprá en un solo lugar:" })).toBeInTheDocument();
    expect(screen.getByTestId("one-stop-card")).toHaveTextContent("Carrefour");
  });

  it("persists standalone and 2-level bank payment filters across remount", async () => {
    const fetchSpy = mockBackendApi();
    const { unmount } = render(<App />);

    await screen.findByTestId("filter-chip-mercado_pago");
    fireEvent.click(screen.getByTestId("filter-chip-mercado_pago"));

    await waitFor(() => {
      expect(window.localStorage.getItem(PAYMENT_PREFS_STORAGE_KEY)).toContain("mercado_pago");
    });

    // Open MODO 2-level bank issuer dialog and choose Galicia
    fireEvent.click(screen.getByTestId("filter-chip-modo"));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Banco Galicia" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Listo" }));

    await waitFor(() => {
      expect(screen.getByTestId("filter-chip-modo")).toHaveTextContent("MODO · Galicia");
    });

    unmount();

    // Remount simulates anonymous page reload
    render(<App />);
    await waitFor(() => {
      expect(screen.getByTestId("filter-chip-modo")).toHaveTextContent("MODO · Galicia");
      expect(screen.getByTestId("filter-chip-mercado_pago")).toHaveAttribute("aria-pressed", "true");
    });

    const todayCalls = fetchSpy.mock.calls.filter(([input]) => {
      const rawUrl = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
      return rawUrl.includes("/api/deals/today");
    });
    const lastUrl = todayCalls[todayCalls.length - 1]?.[0];
    const urlStr =
      typeof lastUrl === "string" ? lastUrl : lastUrl instanceof URL ? lastUrl.href : lastUrl?.url ?? "";
    expect(decodeURIComponent(urlStr)).toContain("pairs=mercado_pago,modo:galicia");
  });

  it("updates location via AMBA barrio picker and persists to localStorage", async () => {
    mockBackendApi();
    render(<App />);

    const trigger = await screen.findByTestId("location-picker-trigger");
    expect(trigger).toHaveTextContent("Palermo");

    fireEvent.click(trigger);
    const dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Buscar barrio o partido"), {
      target: { value: "san martin" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "San Martín" }));

    await waitFor(() => {
      expect(screen.getByTestId("location-picker-trigger")).toHaveTextContent("San Martín");
    });
    expect(window.localStorage.getItem(LOCATION_STORAGE_KEY)).toContain("san-martin");
  });

  it("opens shared StoreDetailSheet with Cómo llegar, provenance badges & validation hook", async () => {
    mockBackendApi();
    render(<App />);

    const rows = await screen.findAllByTestId("hoy-deal-row");
    fireEvent.click(rows[0]);

    const sheet = await screen.findByRole("dialog");
    expect(await within(sheet).findByText("Carnicería Don Julio")).toBeInTheDocument();
    const mapsLink = within(sheet).getByRole("link", { name: /Cómo llegar/i });
    expect(mapsLink).toHaveAttribute("href", expect.stringContaining("google.com/maps"));
    expect(within(sheet).getByText("Vecinos")).toBeInTheDocument();
    expect(within(sheet).getByText("¿Está disponible este descuento?")).toBeInTheDocument();

    fireEvent.click(within(sheet).getByRole("button", { name: "Sí" }));
    expect(
      await within(sheet).findByText(/Iniciá sesión con Google para registrar tu voto/i),
    ).toBeInTheDocument();
  });

  it("switches cleanly between Hoy (/), Mapa (/mapa) and Lista (/lista) and toggles theme", async () => {
    mockBackendApi();
    render(<App />);

    await screen.findByRole("heading", { name: "Mejores descuentos hoy" });

    fireEvent.click(screen.getByRole("button", { name: "Mapa" }));
    expect(window.location.pathname).toBe("/mapa");
    expect(await screen.findByRole("heading", { name: /Mapa de descuentos/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Lista" }));
    expect(window.location.pathname).toBe("/lista");
    expect(screen.getByRole("heading", { name: "Lista de compras" })).toBeInTheDocument();

    // Toggle theme dark -> light
    fireEvent.click(screen.getByTestId("theme-toggle"));
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(window.localStorage.getItem("santoahorro:theme:v1")).toBe("light");
  });
});
