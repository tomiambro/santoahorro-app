import { ChevronRight } from "lucide-react";

import type { CategoryWinnerItem } from "../../api/client";
import {
  formatCapCompact,
  formatDistance,
  formatPaymentLabel,
  getCategoryHeading,
} from "../../lib/formatters";
import { BenefitBadge } from "../../components/BenefitBadge";

interface CategoryWinnersSectionProps {
  winners: CategoryWinnerItem[];
  highlightedCategories: Set<string>;
  onSelectStore: (storeId: string) => void;
}

export function CategoryWinnersSection({
  winners,
  highlightedCategories,
  onSelectStore,
}: CategoryWinnersSectionProps) {
  return (
    <section aria-labelledby="categorias-heading" className="flex flex-col gap-3">
      <div className="flex items-baseline justify-between gap-2">
        <h2
          id="categorias-heading"
          className="m-0 text-base font-semibold tracking-tight text-[var(--text-primary)]"
        >
          El mejor lugar por rubro
        </h2>
        {highlightedCategories.size > 0 && (
          <span className="inline-flex shrink-0 items-center gap-1.5 text-xs text-[var(--highlight-accent)]">
            <span
              className="h-2 w-2 rounded-full bg-[var(--highlight-accent)]"
              aria-hidden="true"
            />
            En tu lista
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
        {winners.map(({ category, category_label, deal }) => {
          const inList = highlightedCategories.has(category);
          const heading = getCategoryHeading(category, category_label);

          if (!deal) {
            return (
              <div
                key={category}
                data-testid={`category-card-${category}`}
                className="flex min-h-[76px] flex-col justify-center gap-1 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)]/60 px-3.5 py-3"
                style={
                  inList
                    ? {
                        borderColor: "var(--highlight-border)",
                        backgroundColor: "var(--highlight-bg)",
                      }
                    : undefined
                }
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-[var(--text-secondary)]">
                    {heading}
                  </span>
                  {inList && (
                    <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--highlight-accent)]">
                      <span
                        className="h-1.5 w-1.5 rounded-full bg-[var(--highlight-accent)]"
                        aria-hidden="true"
                      />
                      En tu lista
                    </span>
                  )}
                </div>
                <span className="text-xs text-[var(--text-muted)]">Sin descuento hoy</span>
              </div>
            );
          }

          const paymentLabel = formatPaymentLabel(deal.payment_method_name, deal.bank_issuer_name);
          const distLabel = formatDistance(deal.distance_m);
          const capLabel = formatCapCompact(deal.cap_amount_ars, deal.cap_period);

          return (
            <button
              key={category}
              type="button"
              onClick={() => onSelectStore(deal.store_id)}
              data-testid={`category-card-${category}`}
              data-in-list={inList ? "true" : "false"}
              className="group flex min-h-[82px] w-full cursor-pointer flex-col gap-2 rounded-2xl border px-3.5 py-3 text-left transition-colors hover:bg-[var(--bg-hover)]"
              style={{
                borderColor: inList ? "var(--highlight-border)" : "var(--border-subtle)",
                backgroundColor: inList ? "var(--highlight-bg)" : "var(--bg-surface)",
              }}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-[var(--text-secondary)]">
                  {heading}
                </span>
                {inList && (
                  <span
                    data-testid={`category-list-badge-${category}`}
                    className="inline-flex shrink-0 items-center gap-1 rounded-full bg-[var(--highlight-accent)]/15 px-2 py-0.5 text-[11px] font-semibold text-[var(--highlight-accent)]"
                  >
                    <span
                      className="h-1.5 w-1.5 rounded-full bg-[var(--highlight-accent)]"
                      aria-hidden="true"
                    />
                    En tu lista
                  </span>
                )}
              </div>

              <div className="flex items-center gap-2.5">
                <BenefitBadge
                  benefitType={deal.benefit_type}
                  percentOff={deal.percent_off}
                  installmentsCount={deal.installments_count}
                  accentHex={deal.accent_hex}
                  size="sm"
                />
                <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                  <span className="truncate text-sm font-semibold text-[var(--text-primary)]">
                    {deal.name}
                  </span>
                  <span className="tabular-nums text-xs leading-snug text-[var(--text-secondary)]">
                    {[paymentLabel, distLabel, capLabel].filter(Boolean).join(" · ")}
                  </span>
                </div>
                <ChevronRight
                  className="h-4 w-4 shrink-0 text-[var(--text-secondary)] transition-transform group-hover:translate-x-0.5"
                  aria-hidden="true"
                />
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}
