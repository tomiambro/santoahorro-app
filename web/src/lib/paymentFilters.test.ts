import { beforeEach, describe, expect, it } from "vitest";

import {
  clearMethodSelections,
  PAYMENT_PREFS_STORAGE_KEY,
  readStoredPaymentSelections,
  savePaymentSelections,
  serializePaymentPairs,
  toggleMethodAllBanks,
  toggleMethodBankPair,
  toggleStandaloneMethod,
} from "./paymentFilters";

describe("paymentFilters", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("persists and reloads selections from localStorage", () => {
    const initial = [
      { payment_method_id: "mercado_pago", bank_issuer_id: null },
      { payment_method_id: "modo", bank_issuer_id: "galicia" },
    ];
    savePaymentSelections(initial);
    expect(window.localStorage.getItem(PAYMENT_PREFS_STORAGE_KEY)).toBeTruthy();
    expect(readStoredPaymentSelections()).toEqual(initial);
  });

  it("serializes sorted comma-separated pairs matching backend format", () => {
    expect(
      serializePaymentPairs([
        { payment_method_id: "credito", bank_issuer_id: "mercado_pago" },
        { payment_method_id: "mercado_pago", bank_issuer_id: null },
        { payment_method_id: "modo", bank_issuer_id: "galicia" },
      ]),
    ).toBe("credito:mercado_pago,mercado_pago,modo:galicia");
    expect(serializePaymentPairs([])).toBeUndefined();
  });

  it("replaces wildcard when choosing a specific bank and clears method cleanly", () => {
    let next = toggleMethodAllBanks([], "modo");
    expect(next).toEqual([{ payment_method_id: "modo", bank_issuer_id: null }]);

    next = toggleMethodBankPair(next, "modo", "galicia");
    expect(next).toEqual([{ payment_method_id: "modo", bank_issuer_id: "galicia" }]);

    next = toggleStandaloneMethod(next, "efectivo");
    expect(next).toHaveLength(2);

    next = clearMethodSelections(next, "modo");
    expect(next).toEqual([{ payment_method_id: "efectivo", bank_issuer_id: null }]);
  });
});
