export interface StoredPaymentSelection {
  payment_method_id: string;
  bank_issuer_id: string | null;
}

export const PAYMENT_PREFS_STORAGE_KEY = "santoahorro:payment-prefs:v1";
export const MAX_PAYMENT_FILTER_TOKENS = 25;

/**
 * Level-1 methods that commonly pair with a Level-2 BankIssuer (including Mercado Pago
 * as a card issuer for Débito/Crédito). Note that `mercado_pago` (MP dinero en cuenta)
 * stays standalone with `bank_issuer_id = null`.
 */
export const BANK_PAIRED_METHODS = new Set<string>(["modo", "debito", "credito"]);

function normalizeSelections(input: StoredPaymentSelection[]): StoredPaymentSelection[] {
  const seen = new Set<string>();
  const result: StoredPaymentSelection[] = [];

  for (const item of input) {
    if (!item || typeof item.payment_method_id !== "string") continue;
    const pm = item.payment_method_id.trim().toLowerCase();
    if (!pm) continue;
    const bank =
      typeof item.bank_issuer_id === "string" && item.bank_issuer_id.trim()
        ? item.bank_issuer_id.trim().toLowerCase()
        : null;
    const key = bank ? `${pm}:${bank}` : pm;
    if (seen.has(key)) continue;
    seen.add(key);
    result.push({ payment_method_id: pm, bank_issuer_id: bank });
    if (result.length >= MAX_PAYMENT_FILTER_TOKENS) break;
  }

  return result;
}

export function readStoredPaymentSelections(): StoredPaymentSelection[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(PAYMENT_PREFS_STORAGE_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return normalizeSelections(parsed as StoredPaymentSelection[]);
  } catch {
    return [];
  }
}

export function savePaymentSelections(selections: StoredPaymentSelection[]): void {
  if (typeof window === "undefined") return;
  try {
    const normalized = normalizeSelections(selections);
    if (normalized.length === 0) {
      window.localStorage.removeItem(PAYMENT_PREFS_STORAGE_KEY);
    } else {
      window.localStorage.setItem(PAYMENT_PREFS_STORAGE_KEY, JSON.stringify(normalized));
    }
  } catch {
    // Ignore storage access errors.
  }
}

export function serializePaymentPairs(selections: StoredPaymentSelection[]): string | undefined {
  const normalized = normalizeSelections(selections);
  if (normalized.length === 0) return undefined;
  return normalized
    .map((sel) =>
      sel.bank_issuer_id ? `${sel.payment_method_id}:${sel.bank_issuer_id}` : sel.payment_method_id,
    )
    .sort()
    .join(",");
}

export function toggleStandaloneMethod(
  selections: StoredPaymentSelection[],
  paymentMethodId: string,
): StoredPaymentSelection[] {
  const pm = paymentMethodId.trim().toLowerCase();
  const hasAny = selections.some((s) => s.payment_method_id === pm);
  if (hasAny) {
    return selections.filter((s) => s.payment_method_id !== pm);
  }
  return normalizeSelections([...selections, { payment_method_id: pm, bank_issuer_id: null }]);
}

export function toggleMethodAllBanks(
  selections: StoredPaymentSelection[],
  paymentMethodId: string,
): StoredPaymentSelection[] {
  const pm = paymentMethodId.trim().toLowerCase();
  const hasWildcard = selections.some(
    (s) => s.payment_method_id === pm && s.bank_issuer_id === null,
  );
  const withoutMethod = selections.filter((s) => s.payment_method_id !== pm);
  if (hasWildcard) {
    return withoutMethod;
  }
  return normalizeSelections([...withoutMethod, { payment_method_id: pm, bank_issuer_id: null }]);
}

export function toggleMethodBankPair(
  selections: StoredPaymentSelection[],
  paymentMethodId: string,
  bankIssuerId: string,
): StoredPaymentSelection[] {
  const pm = paymentMethodId.trim().toLowerCase();
  const bank = bankIssuerId.trim().toLowerCase();
  const exists = selections.some(
    (s) => s.payment_method_id === pm && s.bank_issuer_id === bank,
  );
  if (exists) {
    return selections.filter(
      (s) => !(s.payment_method_id === pm && s.bank_issuer_id === bank),
    );
  }
  // Remove wildcard for the same method once the user selects specific bank issuers.
  const withoutWildcard = selections.filter(
    (s) => !(s.payment_method_id === pm && s.bank_issuer_id === null),
  );
  return normalizeSelections([
    ...withoutWildcard,
    { payment_method_id: pm, bank_issuer_id: bank },
  ]);
}

export function clearMethodSelections(
  selections: StoredPaymentSelection[],
  paymentMethodId: string,
): StoredPaymentSelection[] {
  const pm = paymentMethodId.trim().toLowerCase();
  return selections.filter((s) => s.payment_method_id !== pm);
}
