import { describe, expect, it } from "vitest";

import {
  formatArs,
  formatBenefitHeadline,
  formatBenefitPin,
  formatCapCompact,
  formatCapFull,
  formatDistance,
  formatMinPurchase,
  getCategoryHeading,
  getContrastInk,
} from "./formatters";

describe("formatters", () => {
  it("formats ARS amounts with es-AR thousands separator", () => {
    expect(formatArs(10000)).toBe("$10.000");
    expect(formatArs(50000)).toBe("$50.000");
  });

  it("formats distances in meters and kilometers", () => {
    expect(formatDistance(354)).toBe("350 m");
    expect(formatDistance(1420)).toBe("1,4 km");
    expect(formatDistance(null)).toBe("");
  });

  it("formats caps and minimum purchase thresholds cleanly", () => {
    expect(formatCapCompact(15000, "semanal")).toBe("Tope $15.000/sem.");
    expect(formatCapCompact(null, "sin_tope")).toBe("Sin tope");
    expect(formatCapFull(10000, "mensual")).toBe("Tope $10.000 por mes");
    expect(formatMinPurchase(50000, true)).toBe("Mín. $50.000");
    expect(formatMinPurchase(50000, false)).toBe("Compra mínima $50.000");
    expect(formatMinPurchase(null, true)).toBeNull();
  });

  it("never renders null% for installments benefits", () => {
    expect(formatBenefitHeadline("installments", null, 3)).toBe("3 cuotas");
    expect(formatBenefitPin("installments", null, 3)).toBe("3c");
    expect(formatBenefitHeadline("cashback", 25, null)).toBe("25%");
    expect(formatBenefitPin("cashback", 25, null)).toBe("25%");
    expect(formatBenefitHeadline("instant_discount", null, null)).toBe("Promo");
  });

  it("produces authentic category headings", () => {
    expect(getCategoryHeading("carnes", "Carnes")).toBe("Comprá carnes en:");
    expect(getCategoryHeading("frutas_verduras", "Frutas y verduras")).toBe(
      "Comprá frutas y verduras en:",
    );
    expect(getCategoryHeading("almacen", "Almacén y despensa")).toBe("Comprá almacén en:");
  });

  it("picks WCAG-friendly foreground ink for Section 7 payment accents", () => {
    expect(getContrastInk("#00B87C")).toBe("#0A0A0C"); // MODO
    expect(getContrastInk("#009EE3")).toBe("#0A0A0C"); // MP dinero en cuenta
    expect(getContrastInk("#F59E0B")).toBe("#0A0A0C"); // Efectivo
    expect(getContrastInk("#E11D48")).toBe("#FFFFFF"); // Crédito
    expect(getContrastInk("#6366F1")).toBe("#FFFFFF"); // Transferencia
  });
});
