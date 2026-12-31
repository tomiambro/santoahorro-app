import { ChevronRight, ShoppingBag } from "lucide-react";

import type { TodayDealItem } from "../../api/client";
import {
  formatCapCompact,
  formatDistance,
  formatMinPurchase,
  formatPaymentLabel,
  formatStoreType,
} from "../../lib/formatters";
import { BenefitBadge } from "../../components/BenefitBadge";
import { ProvenanceBadge } from "../../components/ProvenanceBadge";

interface OneStopSectionProps {
  deal: TodayDealItem | null;
  onSelectStore: (storeId: string) => void;
}

export function OneStopSection({ deal, onSelectStore }: OneStopSectionProps) {
  return (
    <section aria-labelledby="one-stop-heading" className="flex flex-col gap-3">
      <div className="flex items-center gap-2">
        <ShoppingBag className="h-4 w-4 text-[var(--highlight-accent)]" aria-hidden="true" />
        <h2
          id="one-stop-heading"
          className="m-0 text-base font-semibold tracking-tight text-[var(--text-primary)]"
        >
          Comprá en un solo lugar:
        </h2>
      </div>

      {!deal ? (
        <div
          data-testid="one-stop-empty"
          className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-4 text-sm text-[var(--text-secondary)]"
        >
          No encontramos un supermercado, chino o almacén con descuento hoy para tus filtros
          actuales.
        </div>
      ) : (
        <button
          type="button"
          onClick={() => onSelectStore(deal.store_id)}
          data-testid="one-stop-card"
          className="group flex w-full cursor-pointer items-center gap-3.5 rounded-2xl border border-[var(--highlight-border)] bg-[var(--highlight-bg)] p-4 text-left transition-opacity hover:opacity-95"
        >
          <BenefitBadge
            benefitType={deal.benefit_type}
            percentOff={deal.percent_off}
            installmentsCount={deal.installments_count}
            accentHex={deal.accent_hex}
            size="lg"
            showSubLabel
          />

          <div className="flex min-w-0 flex-1 flex-col gap-1.5">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-xs font-medium text-[var(--highlight-accent)]">
                Compra completa · {formatStoreType(deal.store_type)}
              </span>
              <ProvenanceBadge source={deal.source} compact />
            </div>

            <span className="truncate text-lg font-semibold tracking-tight text-[var(--text-primary)]">
              {deal.name}
            </span>

            <div className="tabular-nums flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-[var(--text-secondary)]">
              <span className="font-medium text-[var(--text-primary)]">
                {formatPaymentLabel(deal.payment_method_name, deal.bank_issuer_name)}
              </span>
              <span>· {formatDistance(deal.distance_m)}</span>
              {formatCapCompact(deal.cap_amount_ars, deal.cap_period) && (
                <span>· {formatCapCompact(deal.cap_amount_ars, deal.cap_period)}</span>
              )}
              {formatMinPurchase(deal.min_purchase_ars, true) && (
                <span>· {formatMinPurchase(deal.min_purchase_ars, true)}</span>
              )}
            </div>
          </div>

          <ChevronRight
            className="h-5 w-5 shrink-0 text-[var(--highlight-accent)] transition-transform group-hover:translate-x-0.5"
            aria-hidden="true"
          />
        </button>
      )}
    </section>
  );
}
