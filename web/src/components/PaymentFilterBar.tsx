import { useMemo, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import {
  ArrowLeftRight,
  Banknote,
  Building2,
  Check,
  ChevronDown,
  CreditCard,
  Landmark,
  Nfc,
  Search,
  Smartphone,
  Wallet,
  X,
} from "lucide-react";

import type { BankIssuerOut, PaymentMethodOut } from "../api/client";
import { normalizeSearchText } from "../lib/formatters";
import {
  clearBanks,
  clearMethods,
  EMPTY_PAYMENT_FILTERS,
  hasActivePaymentFilters,
  toggleBank,
  toggleMethod,
  type PaymentFilterState,
} from "../lib/paymentFilters";

interface PaymentFilterBarProps {
  paymentMethods: PaymentMethodOut[];
  bankIssuers: BankIssuerOut[];
  filters: PaymentFilterState;
  onChangeFilters: (next: PaymentFilterState, toggledKey: string) => void;
}

const SHORT_METHOD_LABELS: Record<string, string> = {
  mercado_pago: "MP",
};

function renderMethodIcon(iconKey: string) {
  const cls = "h-4 w-4 shrink-0";
  switch (iconKey) {
    case "modo":
    case "smartphone":
      return <Smartphone className={cls} aria-hidden="true" />;
    case "mercado-pago":
    case "wallet":
      return <Wallet className={cls} aria-hidden="true" />;
    case "cuenta-dni":
    case "landmark":
      return <Landmark className={cls} aria-hidden="true" />;
    case "cash":
    case "banknote":
      return <Banknote className={cls} aria-hidden="true" />;
    case "bank-transfer":
    case "arrow-left-right":
      return <ArrowLeftRight className={cls} aria-hidden="true" />;
    case "nfc":
      return <Nfc className={cls} aria-hidden="true" />;
    default:
      return <CreditCard className={cls} aria-hidden="true" />;
  }
}

export function PaymentFilterBar({
  paymentMethods,
  bankIssuers,
  filters,
  onChangeFilters,
}: PaymentFilterBarProps) {
  const [bankDialogOpen, setBankDialogOpen] = useState(false);
  const [methodsDialogOpen, setMethodsDialogOpen] = useState(false);
  const [bankQuery, setBankQuery] = useState("");

  const bankNameMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const bank of bankIssuers) {
      map.set(bank.id, bank.short_name || bank.display_name);
    }
    return map;
  }, [bankIssuers]);

  const filteredBanks = useMemo(() => {
    const q = normalizeSearchText(bankQuery);
    if (!q) return bankIssuers;
    return bankIssuers.filter(
      (b) =>
        normalizeSearchText(b.display_name).includes(q) ||
        normalizeSearchText(b.short_name).includes(q),
    );
  }, [bankIssuers, bankQuery]);

  const hasAnySelection = hasActivePaymentFilters(filters);
  const hasBanks = filters.banks.length > 0;
  const hasMethods = filters.methods.length > 0;

  const banksButtonLabel = useMemo(() => {
    if (filters.banks.length === 0) return "Bancos";
    const firstLabel = bankNameMap.get(filters.banks[0]) ?? filters.banks[0];
    if (filters.banks.length === 1) return firstLabel;
    return `${firstLabel} +${filters.banks.length - 1}`;
  }, [bankNameMap, filters.banks]);

  const methodsButtonLabel = useMemo(() => {
    if (filters.methods.length === 0) return "Medios de pago";
    const firstMethod = paymentMethods.find((m) => filters.methods.includes(m.id));
    const firstId = firstMethod?.id ?? filters.methods[0];
    const firstLabel = SHORT_METHOD_LABELS[firstId] ?? firstMethod?.display_name ?? firstId;
    if (filters.methods.length === 1) return firstLabel;
    return `${firstLabel} +${filters.methods.length - 1}`;
  }, [paymentMethods, filters.methods]);

  return (
    <div className="border-b border-[var(--border-subtle)] bg-[var(--bg-canvas)]/92 backdrop-blur-md">
      <div
        role="region"
        aria-label="Filtrar por bancos y medios de pago"
        className="mx-auto flex w-full max-w-3xl items-center justify-center gap-2 px-3 py-2 sm:px-4"
      >
        <button
          type="button"
          onClick={() => onChangeFilters(EMPTY_PAYMENT_FILTERS, "all")}
          aria-pressed={!hasAnySelection}
          data-testid="filter-chip-all"
          className={`inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-full border px-3 text-xs font-medium whitespace-nowrap transition-colors sm:px-3.5 ${
            !hasAnySelection
              ? "border-[var(--text-primary)] bg-[var(--text-primary)] text-[var(--bg-canvas)]"
              : "border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
          }`}
        >
          Todos
        </button>

        {/* Banks-first trigger: applies across MODO, Débito, and Crédito in one place */}
        <button
          type="button"
          onClick={() => {
            setBankQuery("");
            setBankDialogOpen(true);
          }}
          aria-pressed={hasBanks}
          data-testid="filter-chip-banks"
          className={`inline-flex min-h-[44px] min-w-0 items-center gap-1.5 rounded-full border px-3 text-xs font-medium whitespace-nowrap transition-colors sm:px-3.5 ${
            hasBanks
              ? "border-[var(--highlight-border)] bg-[var(--highlight-bg)] text-[var(--text-primary)]"
              : "border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)] hover:border-[var(--border-strong)]"
          }`}
        >
          <Building2
            className="h-3.5 w-3.5 shrink-0 text-[var(--highlight-accent)]"
            aria-hidden="true"
          />
          <span className="truncate">{banksButtonLabel}</span>
          <ChevronDown
            className="h-3.5 w-3.5 shrink-0 text-[var(--text-secondary)]"
            aria-hidden="true"
          />
        </button>

        {/* Payment methods dialog trigger: keeps all filters visible without horizontal scroll */}
        <button
          type="button"
          onClick={() => setMethodsDialogOpen(true)}
          aria-pressed={hasMethods}
          data-testid="filter-chip-methods"
          className={`inline-flex min-h-[44px] min-w-0 items-center gap-1.5 rounded-full border px-3 text-xs font-medium whitespace-nowrap transition-colors sm:px-3.5 ${
            hasMethods
              ? "border-[var(--highlight-border)] bg-[var(--highlight-bg)] text-[var(--text-primary)]"
              : "border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)] hover:border-[var(--border-strong)]"
          }`}
        >
          <Wallet
            className="h-3.5 w-3.5 shrink-0 text-[var(--highlight-accent)]"
            aria-hidden="true"
          />
          <span className="truncate">{methodsButtonLabel}</span>
          <ChevronDown
            className="h-3.5 w-3.5 shrink-0 text-[var(--text-secondary)]"
            aria-hidden="true"
          />
        </button>
      </div>

      <Dialog.Root open={bankDialogOpen} onOpenChange={setBankDialogOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="sh-overlay fixed inset-0 z-40 bg-[var(--bg-backdrop)] backdrop-blur-[2px]" />
          <Dialog.Content
            aria-describedby="bank-picker-desc"
            className="sh-dialog fixed top-1/2 left-1/2 z-50 flex max-h-[85dvh] w-[calc(100vw-24px)] max-w-md -translate-x-1/2 -translate-y-1/2 flex-col rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-[var(--shadow-dialog)]"
          >
            <div className="flex items-center justify-between gap-2 border-b border-[var(--border-subtle)] px-4 py-3">
              <div className="min-w-0">
                <Dialog.Title className="m-0 flex items-center gap-2 text-base font-semibold tracking-tight">
                  <Building2
                    className="h-4 w-4 shrink-0 text-[var(--highlight-accent)]"
                    aria-hidden="true"
                  />
                  <span>Elegí tus bancos</span>
                </Dialog.Title>
                <Dialog.Description
                  id="bank-picker-desc"
                  className="m-0 text-xs text-[var(--text-secondary)]"
                >
                  Aplica a MODO, Débito y Crédito automáticamente. Se guarda en este dispositivo.
                </Dialog.Description>
              </div>
              <Dialog.Close asChild>
                <button
                  type="button"
                  aria-label="Cerrar selector de bancos"
                  className="inline-flex h-[44px] w-[44px] shrink-0 items-center justify-center rounded-full border-0 bg-transparent text-[var(--text-secondary)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)]"
                >
                  <X className="h-5 w-5" aria-hidden="true" />
                </button>
              </Dialog.Close>
            </div>

            <div className="border-b border-[var(--border-subtle)] p-4">
              <div className="relative">
                <Search
                  className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[var(--text-secondary)]"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  value={bankQuery}
                  onChange={(e) => setBankQuery(e.target.value)}
                  placeholder="Buscar banco o emisor (ej. Galicia, Mercado Pago)"
                  aria-label="Buscar banco o emisor"
                  className="min-h-[44px] w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)] pr-3 pl-9 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-secondary)] focus:border-[var(--highlight-border)] focus:outline-none"
                />
              </div>
            </div>

            <div className="min-h-0 flex-1 overflow-y-auto px-2 py-2">
              {filteredBanks.length === 0 ? (
                <p className="px-3 py-6 text-center text-sm text-[var(--text-secondary)]">
                  No encontramos bancos para &ldquo;{bankQuery}&rdquo;.
                </p>
              ) : (
                <div className="flex flex-col gap-0.5">
                  {filteredBanks.map((bank) => {
                    const isSelected = filters.banks.includes(bank.id);
                    return (
                      <button
                        key={bank.id}
                        type="button"
                        onClick={() => onChangeFilters(toggleBank(filters, bank.id), `bank:${bank.id}`)}
                        aria-pressed={isSelected}
                        className={`flex min-h-[44px] w-full items-center justify-between gap-2 rounded-xl px-3 text-left text-sm transition-colors ${
                          isSelected
                            ? "bg-[var(--bg-elevated)] font-semibold text-[var(--text-primary)]"
                            : "bg-transparent font-normal text-[var(--text-primary)] hover:bg-[var(--bg-elevated)]"
                        }`}
                      >
                        <span className="truncate">{bank.display_name}</span>
                        {isSelected && (
                          <Check
                            className="h-4 w-4 shrink-0 text-[var(--highlight-accent)]"
                            aria-hidden="true"
                          />
                        )}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="flex items-center justify-between gap-2 border-t border-[var(--border-subtle)] px-4 py-3">
              <button
                type="button"
                disabled={!hasBanks}
                onClick={() => onChangeFilters(clearBanks(filters), "banks:clear")}
                className="min-h-[44px] rounded-xl border border-transparent bg-transparent px-3 text-sm font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)] disabled:opacity-40"
              >
                Limpiar
              </button>
              <Dialog.Close asChild>
                <button
                  type="button"
                  className="min-h-[44px] rounded-xl border-0 bg-[var(--text-primary)] px-5 text-sm font-semibold text-[var(--bg-canvas)] transition-opacity hover:opacity-90"
                >
                  Listo
                </button>
              </Dialog.Close>
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>

      <Dialog.Root open={methodsDialogOpen} onOpenChange={setMethodsDialogOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="sh-overlay fixed inset-0 z-40 bg-[var(--bg-backdrop)] backdrop-blur-[2px]" />
          <Dialog.Content
            aria-describedby="methods-picker-desc"
            className="sh-dialog fixed top-1/2 left-1/2 z-50 flex max-h-[85dvh] w-[calc(100vw-24px)] max-w-md -translate-x-1/2 -translate-y-1/2 flex-col rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-[var(--shadow-dialog)]"
          >
            <div className="flex items-center justify-between gap-2 border-b border-[var(--border-subtle)] px-4 py-3">
              <div className="min-w-0">
                <Dialog.Title className="m-0 flex items-center gap-2 text-base font-semibold tracking-tight">
                  <Wallet
                    className="h-4 w-4 shrink-0 text-[var(--highlight-accent)]"
                    aria-hidden="true"
                  />
                  <span>Elegí tus medios de pago</span>
                </Dialog.Title>
                <Dialog.Description
                  id="methods-picker-desc"
                  className="m-0 text-xs text-[var(--text-secondary)]"
                >
                  {hasBanks
                    ? "MODO, Débito y Crédito se combinan con tus bancos elegidos. Se guarda en este dispositivo."
                    : "Combiná billeteras, tarjetas o efectivo. Se guarda en este dispositivo."}
                </Dialog.Description>
              </div>
              <Dialog.Close asChild>
                <button
                  type="button"
                  aria-label="Cerrar selector de medios de pago"
                  className="inline-flex h-[44px] w-[44px] shrink-0 items-center justify-center rounded-full border-0 bg-transparent text-[var(--text-secondary)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)]"
                >
                  <X className="h-5 w-5" aria-hidden="true" />
                </button>
              </Dialog.Close>
            </div>

            <div className="min-h-0 flex-1 overflow-y-auto px-2 py-2">
              <div className="flex flex-col gap-0.5">
                {paymentMethods.map((method) => {
                  const isSelected = filters.methods.includes(method.id);
                  return (
                    <button
                      key={method.id}
                      type="button"
                      data-testid={`method-option-${method.id}`}
                      aria-pressed={isSelected}
                      onClick={() => onChangeFilters(toggleMethod(filters, method.id), method.id)}
                      className={`flex min-h-[44px] w-full items-center justify-between gap-2 rounded-xl px-3 text-left text-sm transition-colors ${
                        isSelected
                          ? "bg-[var(--bg-elevated)] font-semibold text-[var(--text-primary)]"
                          : "bg-transparent font-normal text-[var(--text-primary)] hover:bg-[var(--bg-elevated)]"
                      }`}
                    >
                      <span className="flex min-w-0 items-center gap-2.5">
                        <span
                          className="h-2.5 w-2.5 shrink-0 rounded-full"
                          style={{ backgroundColor: method.accent_hex }}
                          aria-hidden="true"
                        />
                        <span
                          className={
                            isSelected
                              ? "inline-flex shrink-0 text-[var(--text-primary)]"
                              : "inline-flex shrink-0 text-[var(--text-secondary)]"
                          }
                        >
                          {renderMethodIcon(method.icon_key)}
                        </span>
                        <span className="truncate">{method.display_name}</span>
                      </span>
                      {isSelected && (
                        <Check
                          className="h-4 w-4 shrink-0 text-[var(--highlight-accent)]"
                          aria-hidden="true"
                        />
                      )}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex items-center justify-between gap-2 border-t border-[var(--border-subtle)] px-4 py-3">
              <button
                type="button"
                disabled={!hasMethods}
                onClick={() => onChangeFilters(clearMethods(filters), "methods:clear")}
                className="min-h-[44px] rounded-xl border border-transparent bg-transparent px-3 text-sm font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)] disabled:opacity-40"
              >
                Limpiar
              </button>
              <Dialog.Close asChild>
                <button
                  type="button"
                  className="min-h-[44px] rounded-xl border-0 bg-[var(--text-primary)] px-5 text-sm font-semibold text-[var(--bg-canvas)] transition-opacity hover:opacity-90"
                >
                  Listo
                </button>
              </Dialog.Close>
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  );
}
