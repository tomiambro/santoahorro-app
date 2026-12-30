const arsFormatter = new Intl.NumberFormat("es-AR", {
  maximumFractionDigits: 0,
});

const kmFormatter = new Intl.NumberFormat("es-AR", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

export function formatArs(amount: number): string {
  return `$${arsFormatter.format(Math.round(amount))}`;
}

export function formatDistance(meters: number | null | undefined): string {
  if (meters === null || meters === undefined || !Number.isFinite(meters)) {
    return "";
  }
  if (meters < 1000) {
    const rounded = Math.max(10, Math.round(meters / 10) * 10);
    return `${rounded} m`;
  }
  return `${kmFormatter.format(meters / 1000)} km`;
}

const CAP_PERIOD_SHORT: Record<string, string> = {
  por_compra: "/compra",
  diario: "/día",
  semanal: "/sem.",
  mensual: "/mes",
  sin_tope: "",
};

const CAP_PERIOD_LONG: Record<string, string> = {
  por_compra: "por compra",
  diario: "por día",
  semanal: "por semana",
  mensual: "por mes",
  sin_tope: "",
};

export function formatCapCompact(
  capAmountArs: number | null | undefined,
  capPeriod: string | null | undefined,
): string | null {
  if (capPeriod === "sin_tope") return "Sin tope";
  if (capAmountArs === null || capAmountArs === undefined) return null;
  const suffix = capPeriod ? (CAP_PERIOD_SHORT[capPeriod] ?? "") : "";
  return `Tope ${formatArs(capAmountArs)}${suffix}`;
}

export function formatCapFull(
  capAmountArs: number | null | undefined,
  capPeriod: string | null | undefined,
): string | null {
  if (capPeriod === "sin_tope") return "Sin tope de reintegro";
  if (capAmountArs === null || capAmountArs === undefined) return null;
  const suffix = capPeriod ? (CAP_PERIOD_LONG[capPeriod] ?? "") : "";
  return suffix ? `Tope ${formatArs(capAmountArs)} ${suffix}` : `Tope ${formatArs(capAmountArs)}`;
}

export function formatMinPurchase(
  minPurchaseArs: number | null | undefined,
  compact = true,
): string | null {
  if (minPurchaseArs === null || minPurchaseArs === undefined || minPurchaseArs <= 0) {
    return null;
  }
  return compact
    ? `Mín. ${formatArs(minPurchaseArs)}`
    : `Compra mínima ${formatArs(minPurchaseArs)}`;
}

export function formatBenefitHeadline(
  benefitType: string,
  percentOff: number | null | undefined,
  installmentsCount: number | null | undefined,
): string {
  if (benefitType === "installments") {
    const count = installmentsCount && installmentsCount > 0 ? installmentsCount : 0;
    return count > 0 ? `${count} cuotas` : "Cuotas";
  }
  if (percentOff !== null && percentOff !== undefined) {
    return `${percentOff}%`;
  }
  if (installmentsCount && installmentsCount > 0) {
    return `${installmentsCount} cuotas`;
  }
  return "Promo";
}

export function formatBenefitPin(
  benefitType: string,
  percentOff: number | null | undefined,
  installmentsCount: number | null | undefined,
): string {
  if (benefitType === "installments") {
    const count = installmentsCount && installmentsCount > 0 ? installmentsCount : 0;
    return count > 0 ? `${count}c` : "Cuotas";
  }
  if (percentOff !== null && percentOff !== undefined) {
    return `${percentOff}%`;
  }
  if (installmentsCount && installmentsCount > 0) {
    return `${installmentsCount}c`;
  }
  return "Promo";
}

export function formatBenefitTypeLabel(benefitType: string): string {
  switch (benefitType) {
    case "cashback":
      return "Reintegro";
    case "instant_discount":
      return "En el acto";
    case "installments":
      return "Cuotas sin interés";
    default:
      return "Descuento";
  }
}

export function formatChannelLabel(channel: string): string {
  switch (channel) {
    case "instore":
      return "Presencial";
    case "online":
      return "Online";
    case "both":
      return "Presencial y online";
    default:
      return channel;
  }
}

export function formatStoreType(storeType: string): string {
  switch (storeType) {
    case "supermercado":
      return "Supermercado";
    case "chino":
      return "Chino / Autoservicio";
    case "almacen":
      return "Almacén";
    case "verduleria":
      return "Verdulería";
    case "carniceria":
      return "Carnicería";
    case "panaderia":
      return "Panadería";
    case "dietetica":
      return "Dietética";
    case "farmacia":
      return "Farmacia";
    default:
      return storeType;
  }
}

export function formatZonaAmba(zona: string): string {
  switch (zona) {
    case "caba":
      return "CABA";
    case "gba_norte":
      return "GBA Zona Norte";
    case "gba_oeste":
      return "GBA Zona Oeste";
    case "gba_sur":
      return "GBA Zona Sur";
    default:
      return zona;
  }
}

export function formatRelativeValidation(isoTimestamp: string | null | undefined): string | null {
  if (!isoTimestamp) return null;
  const parsed = new Date(isoTimestamp);
  if (Number.isNaN(parsed.getTime())) return null;
  const diffMs = Date.now() - parsed.getTime();
  if (diffMs < 0) return "Validado hoy";
  const minutes = Math.floor(diffMs / 60_000);
  if (minutes < 60) return minutes <= 1 ? "Validado hace instantes" : `Validado hace ${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `Validado hace ${hours}h`;
  const days = Math.floor(hours / 24);
  if (days < 30) return `Validado hace ${days}d`;
  const months = Math.floor(days / 30);
  return `Validado hace ${months}m`;
}

export function formatTodayDateAr(effectiveDateIso: string | null | undefined): string {
  if (!effectiveDateIso) return "Hoy";
  const parsed = new Date(`${effectiveDateIso}T12:00:00-03:00`);
  if (Number.isNaN(parsed.getTime())) return "Hoy";
  const formatted = new Intl.DateTimeFormat("es-AR", {
    weekday: "long",
    day: "numeric",
    month: "short",
    timeZone: "America/Argentina/Buenos_Aires",
  }).format(parsed);
  return formatted.charAt(0).toUpperCase() + formatted.slice(1);
}

const CATEGORY_HEADING_OVERRIDE: Record<string, string> = {
  carnes: "carnes",
  frutas_verduras: "frutas y verduras",
  almacen: "almacén",
  lacteos_fiambres: "lácteos y fiambres",
  panaderia: "panadería",
  dietetica: "dietética",
  limpieza_higiene: "limpieza e higiene",
  farmacia: "farmacia",
};

export function getCategoryHeading(slug: string, fallbackLabel: string): string {
  const short = CATEGORY_HEADING_OVERRIDE[slug] ?? fallbackLabel.toLowerCase();
  return `Comprá ${short} en:`;
}

export function formatPaymentLabel(
  paymentMethodName: string,
  bankIssuerName: string | null | undefined,
): string {
  if (!bankIssuerName) return paymentMethodName;
  return `${paymentMethodName} · ${bankIssuerName}`;
}

export function getContrastInk(hex: string): "#0A0A0C" | "#FFFFFF" {
  const clean = hex.trim().replace("#", "");
  if (clean.length !== 6) return "#0A0A0C";
  const r = parseInt(clean.slice(0, 2), 16) / 255;
  const g = parseInt(clean.slice(2, 4), 16) / 255;
  const b = parseInt(clean.slice(4, 6), 16) / 255;
  const toLinear = (c: number) => (c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
  const luminance = 0.2126 * toLinear(r) + 0.7152 * toLinear(g) + 0.0722 * toLinear(b);
  // Threshold tuned so #00B87C, #009EE3, #16A34A, #F59E0B, #F97316, #3B82F6 use crisp dark ink,
  // while #E11D48 and #6366F1 use crisp white ink for WCAG AA contrast.
  return luminance > 0.26 ? "#0A0A0C" : "#FFFFFF";
}

export function normalizeSearchText(value: string): string {
  return value
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}
