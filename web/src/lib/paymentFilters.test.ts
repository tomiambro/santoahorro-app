import { beforeEach, describe, expect, it } from "vitest";

import {
  clearBanks,
  clearMethods,
  EMPTY_PAYMENT_FILTERS,
  PAYMENT_PREFS_STORAGE_KEY,
  readStoredPaymentFilters,
  savePaymentFilters,
  serializePaymentPairs,
  toggleBank,
  toggleMethod,
} from "./paymentFilters";

describe("paymentFilters (banks-first)", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("persists and reloads banks-first state from localStorage", () => {
    const state = { banks: ["galicia"], methods: ["efectivo", "modo"] };
    savePaymentFilters(state);
    expect(window.localStorage.getItem(PAYMENT_PREFS_STORAGE_KEY)).toBeTruthy();
    expect(readStoredPaymentFilters()).toEqual(state);
  });

  it("migrates legacy array-of-pairs localStorage format cleanly", () => {
    window.localStorage.setItem(
      PAYMENT_PREFS_STORAGE_KEY,
      JSON.stringify([
        { payment_method_id: "modo", bank_issuer_id: "galicia" },
        { payment_method_id: "mercado_pago", bank_issuer_id: null },
      ]),
    );
    expect(readStoredPaymentFilters()).toEqual({
      banks: ["galicia"],
      methods: ["mercado_pago", "modo"],
    });
  });

  it("expands selected banks across MODO/Débito/Crédito (and Cuenta DNI for Provincia)", () => {
    expect(serializePaymentPairs({ banks: ["galicia"], methods: [] })).toBe(
      "credito:galicia,debito:galicia,modo:galicia",
    );
    expect(serializePaymentPairs({ banks: ["provincia"], methods: [] })).toBe(
      "credito:provincia,cuenta_dni:provincia,debito:provincia,modo:provincia",
    );
  });

  it("combines selected banks with narrowed payment methods cleanly", () => {
    let next = toggleBank(EMPTY_PAYMENT_FILTERS, "galicia");
    next = toggleBank(next, "bbva");
    next = toggleMethod(next, "modo");
    next = toggleMethod(next, "efectivo");
    expect(serializePaymentPairs(next)).toBe("efectivo,modo:bbva,modo:galicia");

    expect(clearMethods({ banks: ["galicia"], methods: ["efectivo", "modo"] })).toEqual({
      banks: ["galicia"],
      methods: [],
    });

    next = clearBanks(next);
    expect(serializePaymentPairs(next)).toBe("efectivo,modo");
  });

  it("serializes standalone methods without banks and returns undefined when empty", () => {
    expect(serializePaymentPairs({ banks: [], methods: ["mercado_pago", "efectivo"] })).toBe(
      "efectivo,mercado_pago",
    );
    expect(serializePaymentPairs(EMPTY_PAYMENT_FILTERS)).toBeUndefined();
  });
});
