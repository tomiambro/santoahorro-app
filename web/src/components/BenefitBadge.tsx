import { formatBenefitHeadline, formatBenefitTypeLabel, getContrastInk } from "../lib/formatters";

interface BenefitBadgeProps {
  benefitType: string;
  percentOff: number | null | undefined;
  installmentsCount: number | null | undefined;
  accentHex: string;
  size?: "sm" | "md" | "lg";
  showSubLabel?: boolean;
}

export function BenefitBadge({
  benefitType,
  percentOff,
  installmentsCount,
  accentHex,
  size = "md",
  showSubLabel = false,
}: BenefitBadgeProps) {
  const headline = formatBenefitHeadline(benefitType, percentOff, installmentsCount);
  const ink = getContrastInk(accentHex);
  const isInstallments = benefitType === "installments";

  const sizeClass =
    size === "lg"
      ? "min-w-[78px] px-3 py-2 text-xl rounded-xl"
      : size === "sm"
        ? "min-w-[54px] px-2 py-1 text-sm rounded-lg"
        : isInstallments
          ? "min-w-[68px] px-2.5 py-2 text-sm rounded-xl"
          : "min-w-[64px] px-2.5 py-2 text-lg rounded-xl";

  return (
    <div className="flex shrink-0 flex-col items-center gap-1">
      <span
        className={`tabular-nums inline-flex items-center justify-center font-bold tracking-tight leading-none whitespace-nowrap ${sizeClass}`}
        style={{
          backgroundColor: accentHex,
          color: ink,
        }}
      >
        {headline}
      </span>
      {showSubLabel && (
        <span className="text-[11px] font-medium leading-none text-[var(--text-secondary)]">
          {formatBenefitTypeLabel(benefitType)}
        </span>
      )}
    </div>
  );
}
