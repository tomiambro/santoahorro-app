import { useMemo, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import {
  ArrowLeftRight,
  Banknote,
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
  BANK_PAIRED_METHODS,
  clearMethodSelections,
  toggleMethodAllBanks,
  toggleMethodBankPair,
  toggleStandaloneMethod,
  type StoredPaymentSelection,
} from "../lib/paymentFilters";

interface PaymentFilterBarProps {
  paymentMethods: PaymentMethodOut[];
  bankIssuers: BankIssuerOut[];
  selections: StoredPaymentSelection[];
  onChangeSelections: (next: StoredPaymentSelection[], toggledMethod: string) => void;
}

function renderMethodIcon(iconKey: string) {
  const cls = "h-3.5 w-3.5 shrink-0";
  switch (iconKey) {
    case "smartphone":
      return <Smartphone className={cls} aria-hidden="true" />;
    case "wallet":
      return <Wallet className={cls} aria-hidden="true" />;
    case "landmark":
      return <Landmark className={cls} aria-hidden="true" />;
    case "banknote":
      return <Banknote className={cls} aria-hidden="true" />;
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
  selections,
  onChangeSelections,
}: PaymentFilterBarProps) {
  const [activeBankMethod, setActiveBankMethod] = useState<PaymentMethodOut | null>(null);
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

  const hasAnySelection = selections.length > 0;

  const getChipSummary = (method: PaymentMethodOut) => {
    const matches = selections.filter((s) => s.payment_method_id === method.id);
    if (matches.length === 0) {
      return { active: false, label: method.display_name };
    }
    const wildcard = matches.some((m) => m.bank_issuer_id === null);
    if (wildcard || !BANK_PAIRED_METHODS.has(method.id)) {
      return { active: true, label: method.display_name };
    }
    if (matches.length === 1 && matches[0].bank_issuer_id) {
      const bankLabel = bankNameMap.get(matches[0].bank_issuer_id) ?? matches[0].bank_issuer_id;
      return { active: true, label: `${method.display_name} · ${bankLabel}` };
    }
    return { active: true, label: `${method.display_name} · ${matches.length}` };
  };

  const handleMethodClick = (method: PaymentMethodOut) => {
    if (BANK_PAIRED_METHODS.has(method.id)) {
      setBankQuery("");
      setActiveBankMethod(method);
      return;
    }
    onChangeSelections(toggleStandaloneMethod(selections, method.id), method.id);
  };

  const openWildcardActive = activeBankMethod
    ? selections.some(
        (s) => s.payment_method_id === activeBankMethod.id && s.bank_issuer_id === null,
      )
    : false;

  const openMethodCount = activeBankMethod
    ? selections.filter((s) => s.payment_method_id === activeBankMethod.id).length
    : 0;

  return (
    <div className="border-b border-[var(--border-subtle)] bg-[var(--bg-canvas)]/92 backdrop-blur-md">
      <div
        role="region"
        aria-label="Filtrar por medios de pago"
        className="no-scrollbar mx-auto flex w-full max-w-3xl items-center gap-2 overflow-x-auto px-3 py-2 sm:px-4 md:flex-wrap md:justify-center md:overflow-visible"
      >
        <button
          type="button"
          onClick={() => onChangeSelections([], "all")}
          aria-pressed={!hasAnySelection}
          data-testid="filter-chip-all"
          className={`inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-full border px-3.5 text-xs font-medium whitespace-nowrap transition-colors ${
            !hasAnySelection
              ? "border-[var(--text-primary)] bg-[var(--text-primary)] text-[var(--bg-canvas)]"
              : "border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
          }`}
        >
          Todos
        </button>

        {paymentMethods.map((method) => {
          const { active, label } = getChipSummary(method);
          const isBankPaired = BANK_PAIRED_METHODS.has(method.id);

          return (
            <button
              key={method.id}
              type="button"
              onClick={() => handleMethodClick(method)}
              aria-pressed={active}
              data-testid={`filter-chip-${method.id}`}
              className="inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-full border px-3 text-xs font-medium whitespace-nowrap transition-colors"
              style={
                active
                  ? {
                      borderColor: method.accent_hex,
                      backgroundColor: `${method.accent_hex}22`,
                      color: "var(--text-primary)",
                    }
                  : {
                      borderColor: "var(--border-subtle)",
                      backgroundColor: "var(--bg-surface)",
                      color: "var(--text-primary)",
                    }
              }
            >
              <span
                className="h-2 w-2 shrink-0 rounded-full"
                style={{ backgroundColor: method.accent_hex }}
                aria-hidden="true"
              />
              {renderMethodIcon(method.icon_key)}
              <span>{label}</span>
              {isBankPaired && (
                <ChevronDown
                  className="h-3.5 w-3.5 shrink-0 text-[var(--text-secondary)]"
                  aria-hidden="true"
                />
              )}
            </button>
          );
        })}
      </div>

      <Dialog.Root
        open={Boolean(activeBankMethod)}
        onOpenChange={(isOpen) => {
          if (!isOpen) setActiveBankMethod(null);
        }}
      >
        <Dialog.Portal>
          <Dialog.Overlay className="sh-overlay fixed inset-0 z-40 bg-[var(--bg-backdrop)] backdrop-blur-[2px]" />
          <Dialog.Content
            aria-describedby="bank-picker-desc"
            className="sh-dialog fixed top-1/2 left-1/2 z-50 flex max-h-[85dvh] w-[calc(100vw-24px)] max-w-md -translate-x-1/2 -translate-y-1/2 flex-col rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-[var(--shadow-dialog)]"
          >
            {activeBankMethod && (
              <>
                <div className="flex items-center justify-between gap-2 border-b border-[var(--border-subtle)] px-4 py-3">
                  <div className="min-w-0">
                    <Dialog.Title className="m-0 flex items-center gap-2 text-base font-semibold tracking-tight">
                      <span
                        className="h-2.5 w-2.5 shrink-0 rounded-full"
                        style={{ backgroundColor: activeBankMethod.accent_hex }}
                        aria-hidden="true"
                      />
                      <span>{activeBankMethod.display_name}: elegí tus bancos</span>
                    </Dialog.Title>
                    <Dialog.Description
                      id="bank-picker-desc"
                      className="m-0 text-xs text-[var(--text-secondary)]"
                    >
                      Se guarda en este dispositivo sin crear cuenta.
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

                <div className="flex flex-col gap-2.5 border-b border-[var(--border-subtle)] p-4">
                  <button
                    type="button"
                    onClick={() =>
                      onChangeSelections(
                        toggleMethodAllBanks(selections, activeBankMethod.id),
                        activeBankMethod.id,
                      )
                    }
                    aria-pressed={openWildcardActive}
                    className={`flex min-h-[44px] w-full items-center justify-between gap-2 rounded-xl border px-3 text-sm font-medium transition-colors ${
                      openWildcardActive
                        ? "border-[var(--highlight-border)] bg-[var(--highlight-bg)] text-[var(--text-primary)]"
                        : "border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-primary)] hover:border-[var(--border-strong)]"
                    }`}
                  >
                    <span>Cualquier banco (todos los {activeBankMethod.display_name})</span>
                    {openWildcardActive && (
                      <Check
                        className="h-4 w-4 shrink-0 text-[var(--highlight-accent)]"
                        aria-hidden="true"
                      />
                    )}
                  </button>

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
                        const isSelected = selections.some(
                          (s) =>
                            s.payment_method_id === activeBankMethod.id &&
                            s.bank_issuer_id === bank.id,
                        );
                        return (
                          <button
                            key={bank.id}
                            type="button"
                            onClick={() =>
                              onChangeSelections(
                                toggleMethodBankPair(selections, activeBankMethod.id, bank.id),
                                `${activeBankMethod.id}:${bank.id}`,
                              )
                            }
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
                    disabled={openMethodCount === 0}
                    onClick={() =>
                      onChangeSelections(
                        clearMethodSelections(selections, activeBankMethod.id),
                        activeBankMethod.id,
                      )
                    }
                    className="min-h-[44px] rounded-xl border border-transparent bg-transparent px-3 text-sm font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)] disabled:opacity-40"
                  >
                    Quitar {activeBankMethod.display_name}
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
              </>
            )}
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  );
}
