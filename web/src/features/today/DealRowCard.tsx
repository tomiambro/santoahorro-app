import { ChevronRight } from "lucide-react";

import type { TodayDealItem } from "../../api/client";
import {
  formatCapCompact,
  formatDistance,
  formatMinPurchase,
  formatPaymentLabel,
} from "../../lib/formatters";
import { BenefitBadge } from "../../components/BenefitBadge";
import { ProvenanceBadge } from "../../components/ProvenanceBadge";

interface DealRowCardProps {
  deal: TodayDealItem;
  onSelect: (storeId: string) => void;
  testId?: string;
}

export function DealRowCard({ deal, onSelect, testId }: DealRowCardProps) {
  const paymentLabel = formatPaymentLabel(deal.payment_method_name, deal.bank_issuer_name);
  const distanceLabel = formatDistance(deal.distance_m);
  const capLabel = formatCapCompact(deal.cap_amount_ars, deal.cap_period);
  const minPurchaseLabel = formatMinPurchase(deal.min_purchase_ars, true);

  const metaParts = [distanceLabel, capLabel, minPurchaseLabel].filter(Boolean) as string[];

  return (
    <button
      type="button"
      onClick={() => onSelect(deal.store_id)}
      data-testid={testId ?? "hoy-deal-row"}
      className="group flex min-h-[76px] w-full cursor-pointer items-center gap-3 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3.5 py-3 text-left transition-colors hover:border-[var(--border-strong)] hover:bg-[var(--bg-hover)]"
    >
      <BenefitBadge
        benefitType={deal.benefit_type}
        percentOff={deal.percent_off}
        installmentsCount={deal.installments_count}
        accentHex={deal.accent_hex}
        size="md"
      />

      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <div className="flex items-center gap-2 min-w-0">
          <span className="truncate text-[15px] font-semibold tracking-tight text-[var(--text-primary)]">
            {deal.name}
          </span>
          {deal.extra_discounts_count > 0 && (
            <span
              className="tabular-nums shrink-0 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-1.5 py-0.5 text-[11px] font-semibold text-[var(--text-secondary)]"
              title={`${deal.extra_discounts_count} promo${deal.extra_discounts_count > 1 ? "s" : ""} adicional${deal.extra_discounts_count > 1 ? "es" : ""}`}
            >
              +{deal.extra_discounts_count}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <span className="inline-flex max-w-full items-center gap-1.5 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 py-0.5 text-xs font-medium text-[var(--text-primary)]">
            <span
              className="h-1.5 w-1.5 shrink-0 rounded-full"
              style={{ backgroundColor: deal.accent_hex }}
              aria-hidden="true"
            />
            <span className="truncate">{paymentLabel}</span>
          </span>
          <ProvenanceBadge source={deal.source} compact />
        </div>

        {metaParts.length > 0 && (
          <p className="tabular-nums m-0 truncate text-xs text-[var(--text-secondary)]">
            {metaParts.join(" · ")}
          </p>
        )}
      </div>

      <ChevronRight
        className="h-4 w-4 shrink-0 text-[var(--text-secondary)] transition-transform group-hover:translate-x-0.5"
        aria-hidden="true"
      />
    </button>
  );
}
