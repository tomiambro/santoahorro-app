import { useState } from "react";
import { Drawer } from "vaul";
import {
  AlertCircle,
  ExternalLink,
  MapPin,
  Navigation,
  RefreshCw,
  ThumbsDown,
  ThumbsUp,
  X,
} from "lucide-react";

import type { StoreDiscountDetail } from "../api/client";
import { useStoreDetail } from "../api/hooks";
import {
  formatCapFull,
  formatChannelLabel,
  formatDistance,
  formatMinPurchase,
  formatPaymentLabel,
  formatRelativeValidation,
  formatStoreType,
  formatZonaAmba,
} from "../lib/formatters";
import { BenefitBadge } from "./BenefitBadge";
import { ProvenanceBadge } from "./ProvenanceBadge";

interface StoreDetailSheetProps {
  storeId: string | null;
  lat: number;
  lng: number;
  pairs: string | undefined;
  previewMode: boolean;
  categoryLabelMap: Map<string, string>;
  onClose: () => void;
  onSelectStoreId: (storeId: string) => void;
}

const SNAP_POINTS: Array<number | string> = [0.48, 0.92];

function DiscountDetailCard({
  discount,
  categoryLabelMap,
}: {
  discount: StoreDiscountDetail;
  categoryLabelMap: Map<string, string>;
}) {
  const [voteFeedback, setVoteFeedback] = useState<"up" | "down" | null>(null);
  const [termsExpanded, setTermsExpanded] = useState(false);

  const capLabel = formatCapFull(discount.cap_amount_ars, discount.cap_period);
  const minPurchaseLabel = formatMinPurchase(discount.min_purchase_ars, false);
  const freshness = formatRelativeValidation(discount.last_validated_at);
  const paymentLabel = formatPaymentLabel(discount.payment_method_name, discount.bank_issuer_name);
  const hasLongTerms = Boolean(discount.conditions && discount.conditions.length > 180);

  const excludedLabels = discount.excluded_categories
    .map((slug) => categoryLabelMap.get(slug) ?? slug)
    .filter(Boolean);

  return (
    <article
      className="flex flex-col gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3.5"
      data-testid="sheet-discount-card"
    >
      <div className="flex items-start gap-3">
        <BenefitBadge
          benefitType={discount.benefit_type}
          percentOff={discount.percent_off}
          installmentsCount={discount.installments_count}
          accentHex={discount.accent_hex}
          size="md"
          showSubLabel
        />
        <div className="flex min-w-0 flex-1 flex-col gap-1.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <span
              className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-1 text-xs font-medium text-[var(--text-primary)]"
            >
              <span
                className="h-2 w-2 shrink-0 rounded-full"
                style={{ backgroundColor: discount.accent_hex }}
                aria-hidden="true"
              />
              {paymentLabel}
            </span>
            <ProvenanceBadge source={discount.source} compact />
          </div>

          <div className="tabular-nums flex flex-wrap gap-x-3 gap-y-1 text-xs text-[var(--text-secondary)]">
            <span>{discount.valid_days_label}</span>
            <span>{formatChannelLabel(discount.channel)}</span>
            {capLabel && <span>{capLabel}</span>}
            {minPurchaseLabel && <span>{minPurchaseLabel}</span>}
          </div>
        </div>
      </div>

      {(discount.card_scope || discount.eligibility_note || discount.conditions) && (
        <div className="flex flex-col gap-1 border-t border-[var(--border-subtle)] pt-2.5 text-xs leading-relaxed text-[var(--text-secondary)]">
          {discount.card_scope && (
            <p className="m-0">
              <strong className="font-medium text-[var(--text-primary)]">Medio:</strong>{" "}
              {discount.card_scope}
            </p>
          )}
          {discount.eligibility_note && <p className="m-0">{discount.eligibility_note}</p>}
          {discount.conditions && (
            <div className="flex flex-col items-start gap-1">
              <p
                data-testid="sheet-discount-terms"
                className={`m-0 whitespace-pre-line break-words ${
                  hasLongTerms && !termsExpanded ? "line-clamp-3" : ""
                }`}
              >
                {discount.conditions}
              </p>
              {hasLongTerms && (
                <button
                  type="button"
                  onClick={() => setTermsExpanded((prev) => !prev)}
                  aria-expanded={termsExpanded}
                  data-testid="sheet-terms-toggle"
                  className="min-h-[36px] border-0 bg-transparent px-0 py-1 text-xs font-medium text-[var(--highlight-accent)] hover:underline cursor-pointer"
                >
                  {termsExpanded ? "Mostrar menos" : "Leer términos completos"}
                </button>
              )}
            </div>
          )}
        </div>
      )}

      {excludedLabels.length > 0 && (
        <p className="m-0 text-xs text-[var(--text-secondary)]">
          <strong className="font-medium text-[var(--text-primary)]">Excluye:</strong>{" "}
          {excludedLabels.join(", ")}
        </p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-subtle)] pt-2.5">
        <div className="tabular-nums flex flex-wrap items-center gap-2 text-xs text-[var(--text-secondary)]">
          {freshness && <span>{freshness}</span>}
          <span className="inline-flex items-center gap-1">
            <ThumbsUp className="h-3 w-3" aria-hidden="true" />
            {discount.upvotes_count}
          </span>
          <span className="inline-flex items-center gap-1">
            <ThumbsDown className="h-3 w-3" aria-hidden="true" />
            {discount.downvotes_count}
          </span>
        </div>
      </div>

      <div className="flex flex-col gap-2 rounded-lg bg-[var(--bg-surface)] p-2.5">
        <span className="text-xs font-medium text-[var(--text-primary)]">
          ¿Está disponible este descuento?
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setVoteFeedback("up")}
            aria-pressed={voteFeedback === "up"}
            className={`inline-flex min-h-[44px] flex-1 items-center justify-center gap-1.5 rounded-lg border text-xs font-medium transition-colors ${
              voteFeedback === "up"
                ? "border-[var(--highlight-border)] bg-[var(--highlight-bg)] text-[var(--highlight-accent)]"
                : "border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-primary)] hover:border-[var(--border-strong)]"
            }`}
          >
            <ThumbsUp className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Sí</span>
          </button>
          <button
            type="button"
            onClick={() => setVoteFeedback("down")}
            aria-pressed={voteFeedback === "down"}
            className={`inline-flex min-h-[44px] flex-1 items-center justify-center gap-1.5 rounded-lg border text-xs font-medium transition-colors ${
              voteFeedback === "down"
                ? "border-[var(--prov-vecinos-border)] bg-[var(--prov-vecinos-bg)] text-[var(--prov-vecinos-text)]"
                : "border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-primary)] hover:border-[var(--border-strong)]"
            }`}
          >
            <ThumbsDown className="h-3.5 w-3.5" aria-hidden="true" />
            <span>No</span>
          </button>
        </div>
        {voteFeedback && (
          <p
            role="status"
            className="m-0 text-xs text-[var(--text-secondary)]"
          >
            Iniciá sesión con Google para registrar tu voto (próximamente en esta beta).
          </p>
        )}
      </div>
    </article>
  );
}

export function StoreDetailSheet({
  storeId,
  lat,
  lng,
  pairs,
  previewMode,
  categoryLabelMap,
  onClose,
  onSelectStoreId,
}: StoreDetailSheetProps) {
  const [snap, setSnap] = useState<number | string | null>(SNAP_POINTS[1]);
  const [showOtherDays, setShowOtherDays] = useState(false);

  const detailQuery = useStoreDetail({
    storeId,
    lat,
    lng,
    pairs,
    previewMode,
  });

  const store = detailQuery.data;
  const activeToday = store ? store.discounts.filter((d) => d.is_valid_today) : [];
  const otherDays = store ? store.discounts.filter((d) => !d.is_valid_today) : [];

  return (
    <Drawer.Root
      open={Boolean(storeId)}
      onOpenChange={(open) => {
        if (!open) {
          setShowOtherDays(false);
          setSnap(SNAP_POINTS[1]);
          onClose();
        }
      }}
      snapPoints={SNAP_POINTS}
      activeSnapPoint={snap}
      setActiveSnapPoint={setSnap}
    >
      <Drawer.Portal>
        <Drawer.Overlay className="sh-overlay fixed inset-0 z-40 bg-[var(--bg-backdrop)] backdrop-blur-[2px]" />
        <Drawer.Content
          aria-describedby="store-sheet-desc"
          className="fixed inset-x-0 bottom-0 z-50 mx-auto flex h-[92dvh] max-h-[92dvh] w-full max-w-xl flex-col rounded-t-3xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-[var(--shadow-sheet)] focus:outline-none"
        >
          <div className="flex shrink-0 flex-col items-center pt-2.5 pb-1">
            <div className="h-1.5 w-10 rounded-full bg-[var(--border-strong)]" aria-hidden="true" />
          </div>

          <div className="flex shrink-0 items-start justify-between gap-3 border-b border-[var(--border-subtle)] px-4 pt-1 pb-3">
            <div className="min-w-0 flex-1">
              <Drawer.Title className="m-0 text-lg font-semibold tracking-tight leading-snug">
                {store
                  ? store.name
                  : detailQuery.isError
                    ? "No pudimos cargar el comercio"
                    : "Cargando comercio..."}
              </Drawer.Title>
              <Drawer.Description
                id="store-sheet-desc"
                className="m-0 mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-[var(--text-secondary)]"
              >
                {store ? (
                  <>
                    <span>
                      {formatStoreType(store.store_type)}
                      {store.store_format ? ` · ${store.store_format}` : ""}
                    </span>
                    <span aria-hidden="true">·</span>
                    <span>
                      {store.barrio}, {formatZonaAmba(store.zona_amba)}
                    </span>
                  </>
                ) : (
                  <span>Detalle de descuentos, condiciones y sucursales.</span>
                )}
              </Drawer.Description>
            </div>
            <Drawer.Close asChild>
              <button
                type="button"
                aria-label="Cerrar detalle del comercio"
                className="inline-flex h-[44px] w-[44px] shrink-0 items-center justify-center rounded-full border-0 bg-transparent text-[var(--text-secondary)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)]"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </Drawer.Close>
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto px-4 pt-4 pb-8">
            {detailQuery.isLoading && (
              <div className="flex flex-col gap-3" aria-busy="true">
                <div className="sh-skeleton h-14 rounded-xl" />
                <div className="sh-skeleton h-32 rounded-xl" />
                <div className="sh-skeleton h-32 rounded-xl" />
              </div>
            )}

            {detailQuery.isError && (
              <div className="flex flex-col items-center gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-6 text-center">
                <AlertCircle className="h-6 w-6 text-[var(--prov-vecinos-text)]" aria-hidden="true" />
                <p className="m-0 text-sm text-[var(--text-secondary)]">
                  Hubo un problema al obtener los descuentos de este comercio.
                </p>
                <button
                  type="button"
                  onClick={() => void detailQuery.refetch()}
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-4 text-sm font-medium text-[var(--text-primary)]"
                >
                  <RefreshCw className="h-4 w-4" aria-hidden="true" />
                  Reintentar
                </button>
              </div>
            )}

            {store && (
              <div className="flex flex-col gap-5">
                <div className="flex flex-col gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3.5 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex min-w-0 items-start gap-2.5">
                    <MapPin
                      className="mt-0.5 h-4 w-4 shrink-0 text-[var(--text-secondary)]"
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <p className="m-0 text-sm font-medium text-[var(--text-primary)]">
                        {store.address}
                      </p>
                      <p className="tabular-nums m-0 text-xs text-[var(--text-secondary)]">
                        {store.distance_m !== null
                          ? `A ${formatDistance(store.distance_m)} de tu ubicación`
                          : store.barrio}
                      </p>
                    </div>
                  </div>
                  <a
                    href={store.directions_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex min-h-[44px] shrink-0 items-center justify-center gap-1.5 rounded-xl bg-[var(--text-primary)] px-4 text-sm font-semibold text-[var(--bg-canvas)] no-underline transition-opacity hover:opacity-90"
                  >
                    <Navigation className="h-4 w-4" aria-hidden="true" />
                    <span>Cómo llegar</span>
                    <ExternalLink className="h-3.5 w-3.5 opacity-80" aria-hidden="true" />
                  </a>
                </div>

                <section aria-label="Descuentos activos hoy" className="flex flex-col gap-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="m-0 text-sm font-semibold text-[var(--text-primary)]">
                      Activos hoy ({activeToday.length})
                    </h3>
                  </div>

                  {activeToday.length === 0 ? (
                    <p className="m-0 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-4 text-sm text-[var(--text-secondary)]">
                      No hay descuentos activos hoy para los medios de pago seleccionados.
                    </p>
                  ) : (
                    <div className="flex flex-col gap-2.5">
                      {activeToday.map((discount) => (
                        <DiscountDetailCard
                          key={discount.id}
                          discount={discount}
                          categoryLabelMap={categoryLabelMap}
                        />
                      ))}
                    </div>
                  )}
                </section>

                {otherDays.length > 0 && (
                  <section aria-label="Descuentos en otros días de la semana" className="flex flex-col gap-2.5">
                    <button
                      type="button"
                      onClick={() => setShowOtherDays((prev) => !prev)}
                      aria-expanded={showOtherDays}
                      className="flex min-h-[44px] items-center justify-between rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3.5 text-sm font-medium text-[var(--text-primary)]"
                    >
                      <span>Otros días de la semana ({otherDays.length})</span>
                      <span className="text-xs text-[var(--text-secondary)]">
                        {showOtherDays ? "Ocultar" : "Ver"}
                      </span>
                    </button>
                    {showOtherDays && (
                      <div className="flex flex-col gap-2.5">
                        {otherDays.map((discount) => (
                          <DiscountDetailCard
                            key={discount.id}
                            discount={discount}
                            categoryLabelMap={categoryLabelMap}
                          />
                        ))}
                      </div>
                    )}
                  </section>
                )}

                {store.nearby_branches.length > 0 && (
                  <section aria-label="Sucursales cercanas" className="flex flex-col gap-2">
                    <h3 className="m-0 text-sm font-semibold text-[var(--text-primary)]">
                      Otras sucursales cercanas ({store.nearby_branches.length})
                    </h3>
                    <div className="flex flex-col gap-1.5">
                      {store.nearby_branches.map((branch) => (
                        <div
                          key={branch.store_id}
                          className="flex items-center justify-between gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2"
                        >
                          <button
                            type="button"
                            onClick={() => onSelectStoreId(branch.store_id)}
                            className="flex min-h-[44px] min-w-0 flex-1 flex-col items-start justify-center border-0 bg-transparent p-0 text-left"
                          >
                            <span className="w-full truncate text-sm font-medium text-[var(--text-primary)]">
                              {branch.name}
                            </span>
                            <span className="tabular-nums w-full truncate text-xs text-[var(--text-secondary)]">
                              {branch.address} · {branch.barrio}
                              {branch.distance_m !== null
                                ? ` · ${formatDistance(branch.distance_m)}`
                                : ""}
                            </span>
                          </button>
                          <a
                            href={branch.directions_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            aria-label={`Cómo llegar a ${branch.name}`}
                            className="inline-flex h-[44px] w-[44px] shrink-0 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)] hover:bg-[var(--bg-elevated)]"
                          >
                            <Navigation className="h-4 w-4" aria-hidden="true" />
                          </a>
                        </div>
                      ))}
                    </div>
                  </section>
                )}
              </div>
            )}
          </div>
        </Drawer.Content>
      </Drawer.Portal>
    </Drawer.Root>
  );
}
