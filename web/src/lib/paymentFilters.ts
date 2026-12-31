export interface StoredPaymentSelection {
  payment_method_id: string;
  bank_issuer_id: string | null;
}

export interface PaymentFilterState {
  banks: string[];
  methods: string[];
}

export const PAYMENT_PREFS_STORAGE_KEY = "santoahorro:payment-prefs:v1";
export const MAX_PAYMENT_FILTER_TOKENS = 60;

export const EMPTY_PAYMENT_FILTERS: PaymentFilterState = {
  banks: [],
  methods: [],
};

/**
 * Level-1 methods that commonly pair with a Level-2 BankIssuer (including Mercado Pago
 * as a card issuer for Débito/Crédito). Note that `mercado_pago` (MP dinero en cuenta)
 * stays standalone with `bank_issuer_id = null`.
 */
export const BANK_PAIRED_METHODS = new Set<string>(["modo", "debito", "credito"]);
const BANK_PAIRED_LIST: readonly string[] = ["modo", "debito", "credito"];

function normalizeIds(input: unknown): string[] {
  if (!Array.isArray(input)) return [];
  const seen = new Set<string>();
  const result: string[] = [];
  for (const item of input) {
    if (typeof item !== "string") continue;
    const slug = item.trim().toLowerCase();
    if (!slug || seen.has(slug)) continue;
    seen.add(slug);
    result.push(slug);
  }
  return result.sort();
}

export function normalizeFilterState(state: PaymentFilterState): PaymentFilterState {
  return {
    banks: normalizeIds(state.banks),
    methods: normalizeIds(state.methods),
  };
}

export function hasActivePaymentFilters(state: PaymentFilterState): boolean {
  return state.banks.length > 0 || state.methods.length > 0;
}

export function readStoredPaymentFilters(): PaymentFilterState {
  if (typeof window === "undefined") return EMPTY_PAYMENT_FILTERS;
  try {
    const raw = window.localStorage.getItem(PAYMENT_PREFS_STORAGE_KEY);
    if (!raw) return EMPTY_PAYMENT_FILTERS;
    const parsed: unknown = JSON.parse(raw);

    // Migrate legacy array-of-pairs format cleanly to banks-first state.
    if (Array.isArray(parsed)) {
      const banks = new Set<string>();
      const methods = new Set<string>();
      for (const entry of parsed as Partial<StoredPaymentSelection>[]) {
        if (!entry || typeof entry.payment_method_id !== "string") continue;
        const pm = entry.payment_method_id.trim().toLowerCase();
        if (pm) methods.add(pm);
        if (typeof entry.bank_issuer_id === "string" && entry.bank_issuer_id.trim()) {
          banks.add(entry.bank_issuer_id.trim().toLowerCase());
        }
      }
      return {
        banks: Array.from(banks).sort(),
        methods: Array.from(methods).sort(),
      };
    }

    if (parsed && typeof parsed === "object") {
      const obj = parsed as Partial<PaymentFilterState>;
      return normalizeFilterState({
        banks: normalizeIds(obj.banks),
        methods: normalizeIds(obj.methods),
      });
    }
  } catch {
    // Ignore storage read or JSON parse errors.
  }
  return EMPTY_PAYMENT_FILTERS;
}

export function savePaymentFilters(state: PaymentFilterState): void {
  if (typeof window === "undefined") return;
  try {
    const normalized = normalizeFilterState(state);
    if (!hasActivePaymentFilters(normalized)) {
      window.localStorage.removeItem(PAYMENT_PREFS_STORAGE_KEY);
    } else {
      window.localStorage.setItem(PAYMENT_PREFS_STORAGE_KEY, JSON.stringify(normalized));
    }
  } catch {
    // Ignore storage access errors.
  }
}

export function toggleBank(state: PaymentFilterState, bankIssuerId: string): PaymentFilterState {
  const bank = bankIssuerId.trim().toLowerCase();
  if (!bank) return state;
  const exists = state.banks.includes(bank);
  return normalizeFilterState({
    banks: exists ? state.banks.filter((b) => b !== bank) : [...state.banks, bank],
    methods: state.methods,
  });
}

export function clearBanks(state: PaymentFilterState): PaymentFilterState {
  return normalizeFilterState({ banks: [], methods: state.methods });
}

export function clearMethods(state: PaymentFilterState): PaymentFilterState {
  return normalizeFilterState({ banks: state.banks, methods: [] });
}

export function toggleMethod(
  state: PaymentFilterState,
  paymentMethodId: string,
): PaymentFilterState {
  const pm = paymentMethodId.trim().toLowerCase();
  if (!pm) return state;
  const exists = state.methods.includes(pm);
  return normalizeFilterState({
    banks: state.banks,
    methods: exists ? state.methods.filter((m) => m !== pm) : [...state.methods, pm],
  });
}

export function expandPaymentSelections(state: PaymentFilterState): StoredPaymentSelection[] {
  const normalized = normalizeFilterState(state);
  const { banks, methods } = normalized;
  const seen = new Set<string>();
  const result: StoredPaymentSelection[] = [];

  const push = (pm: string, bank: string | null) => {
    const key = bank ? `${pm}:${bank}` : pm;
    if (seen.has(key) || result.length >= MAX_PAYMENT_FILTER_TOKENS) return;
    seen.add(key);
    result.push({ payment_method_id: pm, bank_issuer_id: bank });
  };

  if (banks.length > 0 && methods.length === 0) {
    // Banks chosen without narrowing methods -> expand across bank-paired methods
    // (plus Cuenta DNI when Banco Provincia is selected).
    for (const bank of banks) {
      for (const pm of BANK_PAIRED_LIST) {
        push(pm, bank);
      }
      if (bank === "provincia") {
        push("cuenta_dni", "provincia");
      }
    }
    return result;
  }

  if (banks.length === 0 && methods.length > 0) {
    for (const pm of methods) {
      push(pm, null);
    }
    return result;
  }

  for (const pm of methods) {
    if (BANK_PAIRED_METHODS.has(pm)) {
      for (const bank of banks) {
        push(pm, bank);
      }
    } else {
      push(pm, null);
    }
  }

  return result;
}

export function serializePaymentPairs(state: PaymentFilterState): string | undefined {
  const expanded = expandPaymentSelections(state);
  if (expanded.length === 0) return undefined;
  return expanded
    .map((sel) =>
      sel.bank_issuer_id ? `${sel.payment_method_id}:${sel.bank_issuer_id}` : sel.payment_method_id,
    )
    .sort()
    .join(",");
}
