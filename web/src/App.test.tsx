import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "./App";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("App shell", () => {
  it("renders Hoy tab by default with Argentine Spanish copy and payment tokens", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({ status: "ok", db: "ok", postgis: "3.5.0", cache: "ok" }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );

    render(<App />);

    expect(screen.getByRole("heading", { name: "Mejores descuentos hoy" })).toBeInTheDocument();
    expect(screen.getByText("MODO")).toBeInTheDocument();
    expect(screen.getByText("Mercado Pago")).toBeInTheDocument();
    expect(screen.getByText("Cuenta DNI")).toBeInTheDocument();
    expect(screen.getByText("Efectivo")).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByTestId("api-health-pill")).toHaveTextContent("API conectada");
    });
  });

  it("switches cleanly between Hoy, Mapa, and Lista tabs", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("offline"));

    render(<App />);

    await waitFor(() => {
      expect(screen.getByTestId("api-health-pill")).toHaveTextContent("Modo vista previa");
    });

    fireEvent.click(screen.getByRole("button", { name: "Mapa" }));
    expect(screen.getByRole("heading", { name: "Mapa de descuentos" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Lista" }));
    expect(screen.getByRole("heading", { name: "Lista de compras" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Hoy" }));
    expect(screen.getByRole("heading", { name: "Mejores descuentos hoy" })).toBeInTheDocument();
  });
});
