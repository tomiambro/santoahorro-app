import type {
  CatalogMetaResponse,
  MapDealsResponse,
  MapStorePin,
  StoreDetailResponse,
  StoreDiscountDetail,
  TodayDealItem,
  TodayDealsResponse,
} from "../api/client";
import type { StoredPaymentSelection } from "./paymentFilters";

export const PREVIEW_CATALOG_META: CatalogMetaResponse = {
  payment_methods: [
    { id: "modo", display_name: "MODO", accent_hex: "#00B87C", icon_key: "smartphone", sort_order: 1 },
    {
      id: "mercado_pago",
      display_name: "MP (dinero en cuenta)",
      accent_hex: "#009EE3",
      icon_key: "wallet",
      sort_order: 2,
    },
    { id: "cuenta_dni", display_name: "Cuenta DNI", accent_hex: "#16A34A", icon_key: "landmark", sort_order: 3 },
    { id: "efectivo", display_name: "Efectivo", accent_hex: "#F59E0B", icon_key: "banknote", sort_order: 4 },
    {
      id: "transferencia",
      display_name: "Transferencia",
      accent_hex: "#6366F1",
      icon_key: "arrow-left-right",
      sort_order: 5,
    },
    { id: "debito", display_name: "Débito", accent_hex: "#3B82F6", icon_key: "credit-card", sort_order: 6 },
    { id: "credito", display_name: "Crédito", accent_hex: "#E11D48", icon_key: "credit-card", sort_order: 7 },
    { id: "nfc", display_name: "NFC", accent_hex: "#F97316", icon_key: "nfc", sort_order: 8 },
  ],
  bank_issuers: [
    { id: "galicia", display_name: "Banco Galicia", short_name: "Galicia" },
    { id: "santander", display_name: "Banco Santander", short_name: "Santander" },
    { id: "bna", display_name: "Banco Nación", short_name: "BNA" },
    { id: "bbva", display_name: "BBVA", short_name: "BBVA" },
    { id: "macro", display_name: "Banco Macro", short_name: "Macro" },
    { id: "provincia", display_name: "Banco Provincia", short_name: "Provincia" },
    { id: "icbc", display_name: "ICBC", short_name: "ICBC" },
    { id: "ciudad", display_name: "Banco Ciudad", short_name: "Ciudad" },
    { id: "supervielle", display_name: "Banco Supervielle", short_name: "Supervielle" },
    { id: "patagonia", display_name: "Banco Patagonia", short_name: "Patagonia" },
    { id: "hipotecario", display_name: "Banco Hipotecario", short_name: "Hipotecario" },
    { id: "credicoop", display_name: "Banco Credicoop", short_name: "Credicoop" },
    { id: "comafi", display_name: "Banco Comafi", short_name: "Comafi" },
    { id: "brubank", display_name: "Brubank", short_name: "Brubank" },
    { id: "naranja_x", display_name: "Naranja X", short_name: "Naranja X" },
    { id: "uala", display_name: "Ualá", short_name: "Ualá" },
    { id: "mercado_pago", display_name: "Mercado Pago", short_name: "Mercado Pago" },
  ],
  categories: [
    { slug: "carnes", label: "Carnes" },
    { slug: "frutas_verduras", label: "Frutas y verduras" },
    { slug: "almacen", label: "Almacén y despensa" },
    { slug: "lacteos_fiambres", label: "Lácteos y fiambres" },
    { slug: "panaderia", label: "Panadería" },
    { slug: "dietetica", label: "Dietética y saludables" },
    { slug: "limpieza_higiene", label: "Limpieza e higiene" },
    { slug: "farmacia", label: "Farmacia" },
  ],
  barrios: [
    { slug: "palermo", label: "Palermo", zona_amba: "caba", lat: -34.5889, lng: -58.4106 },
    { slug: "belgrano", label: "Belgrano", zona_amba: "caba", lat: -34.5612, lng: -58.4565 },
    { slug: "recoleta", label: "Recoleta", zona_amba: "caba", lat: -34.5875, lng: -58.3974 },
    { slug: "caballito", label: "Caballito", zona_amba: "caba", lat: -34.6186, lng: -58.4426 },
    { slug: "almagro", label: "Almagro", zona_amba: "caba", lat: -34.6095, lng: -58.4198 },
    { slug: "villa-crespo", label: "Villa Crespo", zona_amba: "caba", lat: -34.5993, lng: -58.4437 },
    { slug: "san-martin", label: "San Martín", zona_amba: "gba_norte", lat: -34.5754, lng: -58.5382 },
    { slug: "vicente-lopez", label: "Vicente López", zona_amba: "gba_norte", lat: -34.5251, lng: -58.4774 },
    { slug: "martinez", label: "Martínez", zona_amba: "gba_norte", lat: -34.489, lng: -58.4981 },
    { slug: "moron", label: "Morón", zona_amba: "gba_oeste", lat: -34.6534, lng: -58.6198 },
    { slug: "ramos-mejia", label: "Ramos Mejía", zona_amba: "gba_oeste", lat: -34.6406, lng: -58.5653 },
    { slug: "avellaneda", label: "Avellaneda", zona_amba: "gba_sur", lat: -34.6611, lng: -58.3647 },
    { slug: "lomas-de-zamora", label: "Lomas de Zamora", zona_amba: "gba_sur", lat: -34.7573, lng: -58.4027 },
  ],
};

interface FixtureEntry {
  store: {
    id: string;
    chain_id: string;
    chain_name: string;
    is_single_store: boolean;
    name: string;
    store_type: string;
    store_format: string;
    is_full_basket: boolean;
    address: string;
    barrio: string;
    zona_amba: string;
    lat: number;
    lng: number;
    default_categories: string[];
  };
  discounts: StoreDiscountDetail[];
}

const PREVIEW_FIXTURES: FixtureEntry[] = [
  {
    store: {
      id: "00000000-0000-4000-8000-000000000101",
      chain_id: "carniceria-don-julio",
      chain_name: "Carnicería Don Julio",
      is_single_store: true,
      name: "Carnicería Don Julio",
      store_type: "carniceria",
      store_format: "",
      is_full_basket: false,
      address: "Gorriti 4620",
      barrio: "Palermo",
      zona_amba: "caba",
      lat: -34.5882,
      lng: -58.4234,
      default_categories: ["carnes"],
    },
    discounts: [
      {
        id: "10000000-0000-4000-8000-000000000101",
        benefit_type: "cashback",
        percent_off: 35,
        installments_count: null,
        min_purchase_ars: null,
        payment_method_id: "cuenta_dni",
        payment_method_name: "Cuenta DNI",
        bank_issuer_id: null,
        bank_issuer_name: null,
        accent_hex: "#16A34A",
        cap_amount_ars: 6000,
        cap_period: "semanal",
        unified_cap_group: "cuenta_dni_carnes",
        channel: "instore",
        valid_days_mask: 127,
        valid_days_label: "Todos los días",
        valid_from: null,
        valid_until: null,
        is_valid_today: true,
        applicable_categories: ["carnes"],
        excluded_categories: [],
        is_stackable: false,
        card_scope: "",
        eligibility_note: "",
        conditions: "Solo compras presenciales en mostrador.",
        source: "vecinos",
        upvotes_count: 14,
        downvotes_count: 1,
        last_validated_at: new Date(Date.now() - 2 * 3600_000).toISOString(),
        viewer_vote: null,
      },
    ],
  },
  {
    store: {
      id: "00000000-0000-4000-8000-000000000102",
      chain_id: "carrefour",
      chain_name: "Carrefour",
      is_single_store: false,
      name: "Carrefour Express Scalabrini Ortiz",
      store_type: "supermercado",
      store_format: "Express",
      is_full_basket: true,
      address: "Av. Scalabrini Ortiz 2410",
      barrio: "Palermo",
      zona_amba: "caba",
      lat: -34.5851,
      lng: -58.4148,
      default_categories: [
        "carnes",
        "frutas_verduras",
        "almacen",
        "lacteos_fiambres",
        "panaderia",
        "dietetica",
        "limpieza_higiene",
      ],
    },
    discounts: [
      {
        id: "10000000-0000-4000-8000-000000000102",
        benefit_type: "cashback",
        percent_off: 30,
        installments_count: null,
        min_purchase_ars: 30000,
        payment_method_id: "modo",
        payment_method_name: "MODO",
        bank_issuer_id: "galicia",
        bank_issuer_name: "Galicia",
        accent_hex: "#00B87C",
        cap_amount_ars: 15000,
        cap_period: "semanal",
        unified_cap_group: "",
        channel: "instore",
        valid_days_mask: 127,
        valid_days_label: "Todos los días",
        valid_from: null,
        valid_until: null,
        is_valid_today: true,
        applicable_categories: null,
        excluded_categories: ["carnes"],
        is_stackable: false,
        card_scope: "Crédito y Débito",
        eligibility_note: "Pagando con QR MODO desde app Galicia.",
        conditions: "Excluye carnes, leches infantiles y electrodomésticos.",
        source: "oficial",
        upvotes_count: 23,
        downvotes_count: 0,
        last_validated_at: new Date(Date.now() - 4 * 3600_000).toISOString(),
        viewer_vote: null,
      },
      {
        id: "10000000-0000-4000-8000-000000000112",
        benefit_type: "instant_discount",
        percent_off: 15,
        installments_count: null,
        min_purchase_ars: null,
        payment_method_id: "mercado_pago",
        payment_method_name: "MP (dinero en cuenta)",
        bank_issuer_id: null,
        bank_issuer_name: null,
        accent_hex: "#009EE3",
        cap_amount_ars: null,
        cap_period: "sin_tope",
        unified_cap_group: "",
        channel: "instore",
        valid_days_mask: 127,
        valid_days_label: "Todos los días",
        valid_from: null,
        valid_until: null,
        is_valid_today: true,
        applicable_categories: null,
        excluded_categories: [],
        is_stackable: false,
        card_scope: "",
        eligibility_note: "Pagando con dinero en cuenta vía QR.",
        conditions: "Tope sin límite en productos seleccionados.",
        source: "oficial",
        upvotes_count: 9,
        downvotes_count: 0,
        last_validated_at: new Date(Date.now() - 24 * 3600_000).toISOString(),
        viewer_vote: null,
      },
    ],
  },
  {
    store: {
      id: "00000000-0000-4000-8000-000000000103",
      chain_id: "farmacity",
      chain_name: "Farmacity",
      is_single_store: false,
      name: "Farmacity Santa Fe y Billinghurst",
      store_type: "farmacia",
      store_format: "",
      is_full_basket: false,
      address: "Av. Santa Fe 3490",
      barrio: "Palermo",
      zona_amba: "caba",
      lat: -34.5859,
      lng: -58.4122,
      default_categories: ["farmacia", "limpieza_higiene"],
    },
    discounts: [
      {
        id: "10000000-0000-4000-8000-000000000103",
        benefit_type: "cashback",
        percent_off: 25,
        installments_count: null,
        min_purchase_ars: null,
        payment_method_id: "mercado_pago",
        payment_method_name: "MP (dinero en cuenta)",
        bank_issuer_id: null,
        bank_issuer_name: null,
        accent_hex: "#009EE3",
        cap_amount_ars: 8000,
        cap_period: "por_compra",
        unified_cap_group: "",
        channel: "both",
        valid_days_mask: 127,
        valid_days_label: "Todos los días",
        valid_from: null,
        valid_until: null,
        is_valid_today: true,
        applicable_categories: ["farmacia", "limpieza_higiene"],
        excluded_categories: [],
        is_stackable: false,
        card_scope: "",
        eligibility_note: "",
        conditions: "No acumulable con obras sociales en medicamentos recetados.",
        source: "oficial",
        upvotes_count: 11,
        downvotes_count: 0,
        last_validated_at: new Date(Date.now() - 8 * 3600_000).toISOString(),
        viewer_vote: null,
      },
    ],
  },
  {
    store: {
      id: "00000000-0000-4000-8000-000000000104",
      chain_id: "dia",
      chain_name: "Día",
      is_single_store: false,
      name: "Día Honduras",
      store_type: "supermercado",
      store_format: "Market",
      is_full_basket: true,
      address: "Honduras 4215",
      barrio: "Palermo",
      zona_amba: "caba",
      lat: -34.5917,
      lng: -58.4204,
      default_categories: ["almacen", "lacteos_fiambres", "panaderia", "limpieza_higiene"],
    },
    discounts: [
      {
        id: "10000000-0000-4000-8000-000000000104",
        benefit_type: "instant_discount",
        percent_off: 25,
        installments_count: null,
        min_purchase_ars: 25000,
        payment_method_id: "debito",
        payment_method_name: "Débito",
        bank_issuer_id: "bna",
        bank_issuer_name: "BNA",
        accent_hex: "#3B82F6",
        cap_amount_ars: 10000,
        cap_period: "semanal",
        unified_cap_group: "",
        channel: "instore",
        valid_days_mask: 127,
        valid_days_label: "Todos los días",
        valid_from: null,
        valid_until: null,
        is_valid_today: true,
        applicable_categories: null,
        excluded_categories: [],
        is_stackable: false,
        card_scope: "Tarjeta Débito",
        eligibility_note: "Con tarjeta de débito BNA.",
        conditions: "Válido en productos de almacén, lácteos y limpieza.",
        source: "oficial",
        upvotes_count: 7,
        downvotes_count: 0,
        last_validated_at: new Date(Date.now() - 16 * 3600_000).toISOString(),
        viewer_vote: null,
      },
    ],
  },
  {
    store: {
      id: "00000000-0000-4000-8000-000000000105",
      chain_id: "verduleria-la-huerta",
      chain_name: "Verdulería La Huerta",
      is_single_store: true,
      name: "Verdulería La Huerta",
      store_type: "verduleria",
      store_format: "",
      is_full_basket: false,
      address: "Aráoz 1980",
      barrio: "Palermo",
      zona_amba: "caba",
      lat: -34.5897,
      lng: -58.4163,
      default_categories: ["frutas_verduras"],
    },
    discounts: [
      {
        id: "10000000-0000-4000-8000-000000000105",
        benefit_type: "instant_discount",
        percent_off: 20,
        installments_count: null,
        min_purchase_ars: null,
        payment_method_id: "efectivo",
        payment_method_name: "Efectivo",
        bank_issuer_id: null,
        bank_issuer_name: null,
        accent_hex: "#F59E0B",
        cap_amount_ars: null,
        cap_period: "sin_tope",
        unified_cap_group: "",
        channel: "instore",
        valid_days_mask: 127,
        valid_days_label: "Todos los días",
        valid_from: null,
        valid_until: null,
        is_valid_today: true,
        applicable_categories: ["frutas_verduras"],
        excluded_categories: [],
        is_stackable: false,
        card_scope: "",
        eligibility_note: "",
        conditions: "Descuento directo pagando en efectivo.",
        source: "vecinos",
        upvotes_count: 6,
        downvotes_count: 0,
        last_validated_at: new Date(Date.now() - 48 * 3600_000).toISOString(),
        viewer_vote: null,
      },
    ],
  },
  {
    store: {
      id: "00000000-0000-4000-8000-000000000106",
      chain_id: "panaderia-la-espiga",
      chain_name: "Panadería La Espiga",
      is_single_store: true,
      name: "Panadería La Espiga",
      store_type: "panaderia",
      store_format: "",
      is_full_basket: false,
      address: "Güemes 4120",
      barrio: "Palermo",
      zona_amba: "caba",
      lat: -34.5867,
      lng: -58.419,
      default_categories: ["panaderia"],
    },
    discounts: [
      {
        id: "10000000-0000-4000-8000-000000000106",
        benefit_type: "instant_discount",
        percent_off: 15,
        installments_count: null,
        min_purchase_ars: null,
        payment_method_id: "transferencia",
        payment_method_name: "Transferencia",
        bank_issuer_id: null,
        bank_issuer_name: null,
        accent_hex: "#6366F1",
        cap_amount_ars: null,
        cap_period: "sin_tope",
        unified_cap_group: "",
        channel: "instore",
        valid_days_mask: 127,
        valid_days_label: "Todos los días",
        valid_from: null,
        valid_until: null,
        is_valid_today: true,
        applicable_categories: ["panaderia"],
        excluded_categories: [],
        is_stackable: false,
        card_scope: "",
        eligibility_note: "",
        conditions: "En panificados, facturas y sándwiches de miga.",
        source: "vecinos",
        upvotes_count: 4,
        downvotes_count: 0,
        last_validated_at: new Date(Date.now() - 72 * 3600_000).toISOString(),
        viewer_vote: null,
      },
    ],
  },
  {
    store: {
      id: "00000000-0000-4000-8000-000000000107",
      chain_id: "dietetica-alma-natural",
      chain_name: "Dietética Alma Natural",
      is_single_store: true,
      name: "Dietética Alma Natural",
      store_type: "dietetica",
      store_format: "",
      is_full_basket: false,
      address: "Coronel Díaz 2155",
      barrio: "Palermo",
      zona_amba: "caba",
      lat: -34.5898,
      lng: -58.4065,
      default_categories: ["dietetica"],
    },
    discounts: [
      {
        id: "10000000-0000-4000-8000-000000000107",
        benefit_type: "cashback",
        percent_off: 15,
        installments_count: null,
        min_purchase_ars: null,
        payment_method_id: "nfc",
        payment_method_name: "NFC",
        bank_issuer_id: null,
        bank_issuer_name: null,
        accent_hex: "#F97316",
        cap_amount_ars: 5000,
        cap_period: "mensual",
        unified_cap_group: "",
        channel: "instore",
        valid_days_mask: 127,
        valid_days_label: "Todos los días",
        valid_from: null,
        valid_until: null,
        is_valid_today: true,
        applicable_categories: ["dietetica"],
        excluded_categories: [],
        is_stackable: false,
        card_scope: "",
        eligibility_note: "Pagando contactless con celular o tarjeta.",
        conditions: "Frutos secos, harinas integrales y sin TACC.",
        source: "vecinos",
        upvotes_count: 5,
        downvotes_count: 0,
        last_validated_at: new Date(Date.now() - 28 * 3600_000).toISOString(),
        viewer_vote: null,
      },
    ],
  },
  {
    store: {
      id: "00000000-0000-4000-8000-000000000108",
      chain_id: "jumbo",
      chain_name: "Jumbo",
      is_single_store: false,
      name: "Jumbo Palermo",
      store_type: "supermercado",
      store_format: "Hiper",
      is_full_basket: true,
      address: "Av. Bullrich 345",
      barrio: "Palermo",
      zona_amba: "caba",
      lat: -34.5735,
      lng: -58.4268,
      default_categories: [
        "carnes",
        "frutas_verduras",
        "almacen",
        "lacteos_fiambres",
        "panaderia",
        "dietetica",
        "limpieza_higiene",
      ],
    },
    discounts: [
      {
        id: "10000000-0000-4000-8000-000000000108",
        benefit_type: "installments",
        percent_off: null,
        installments_count: 3,
        min_purchase_ars: 50000,
        payment_method_id: "credito",
        payment_method_name: "Crédito",
        bank_issuer_id: "mercado_pago",
        bank_issuer_name: "Mercado Pago",
        accent_hex: "#E11D48",
        cap_amount_ars: null,
        cap_period: "sin_tope",
        unified_cap_group: "",
        channel: "both",
        valid_days_mask: 127,
        valid_days_label: "Todos los días",
        valid_from: null,
        valid_until: null,
        is_valid_today: true,
        applicable_categories: null,
        excluded_categories: [],
        is_stackable: false,
        card_scope: "Crédito",
        eligibility_note: "Tarjeta de crédito Mercado Pago.",
        conditions: "3 cuotas sin interés en compras mayores a $50.000.",
        source: "oficial",
        upvotes_count: 10,
        downvotes_count: 0,
        last_validated_at: new Date(Date.now() - 12 * 3600_000).toISOString(),
        viewer_vote: null,
      },
    ],
  },
];

function distanceMeters(lat1: number, lng1: number, lat2: number, lng2: number): number {
  const rad = Math.PI / 180;
  const dLat = (lat2 - lat1) * rad;
  const dLng = (lng2 - lng1) * rad;
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLng / 2) ** 2;
  return Math.round(6371000 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a)));
}

function parsePairsString(pairs: string | undefined): StoredPaymentSelection[] {
  if (!pairs) return [];
  return pairs
    .split(",")
    .map((tok) => tok.trim().toLowerCase())
    .filter(Boolean)
    .map((tok) => {
      const [pm, bank] = tok.split(":");
      return { payment_method_id: pm, bank_issuer_id: bank ?? null };
    });
}

function matchesPayments(
  discount: StoreDiscountDetail,
  selections: StoredPaymentSelection[],
): boolean {
  if (selections.length === 0) return true;
  return selections.some((sel) => {
    if (discount.payment_method_id !== sel.payment_method_id) return false;
    if (sel.bank_issuer_id === null) return true;
    return discount.bank_issuer_id === sel.bank_issuer_id || discount.bank_issuer_id === null;
  });
}

function toTodayItem(entry: FixtureEntry, discount: StoreDiscountDetail, lat: number, lng: number): TodayDealItem {
  return {
    discount_id: discount.id,
    store_id: entry.store.id,
    chain_id: entry.store.chain_id,
    name: entry.store.is_single_store ? entry.store.name : entry.store.chain_name,
    chain_name: entry.store.chain_name,
    branch_name: entry.store.name,
    store_type: entry.store.store_type,
    store_format: entry.store.store_format,
    is_full_basket: entry.store.is_full_basket,
    barrio: entry.store.barrio,
    zona_amba: entry.store.zona_amba,
    lat: entry.store.lat,
    lng: entry.store.lng,
    directions_url: `https://www.google.com/maps/search/?api=1&query=${entry.store.lat},${entry.store.lng}`,
    benefit_type: discount.benefit_type,
    percent_off: discount.percent_off,
    installments_count: discount.installments_count,
    min_purchase_ars: discount.min_purchase_ars,
    payment_method_id: discount.payment_method_id,
    payment_method_name: discount.payment_method_name,
    bank_issuer_id: discount.bank_issuer_id,
    bank_issuer_name: discount.bank_issuer_name,
    accent_hex: discount.accent_hex,
    cap_amount_ars: discount.cap_amount_ars,
    cap_period: discount.cap_period,
    channel: discount.channel,
    distance_m: distanceMeters(lat, lng, entry.store.lat, entry.store.lng),
    source: discount.source,
    extra_discounts_count: Math.max(0, entry.discounts.length - 1),
    branches_nearby_count: entry.store.is_single_store ? 1 : 3,
  };
}

function rankDiscount(a: TodayDealItem, b: TodayDealItem): number {
  const aPct = a.percent_off ?? -1;
  const bPct = b.percent_off ?? -1;
  if (bPct !== aPct) return bPct - aPct;
  return a.distance_m - b.distance_m;
}

export function buildPreviewTodayDeals(params: {
  lat: number;
  lng: number;
  barrio: string | null;
  radius_m: number;
  pairs?: string;
  limit: number;
}): TodayDealsResponse {
  const selections = parsePairsString(params.pairs);
  const ranked: TodayDealItem[] = [];

  for (const entry of PREVIEW_FIXTURES) {
    const matching = entry.discounts.filter((d) => matchesPayments(d, selections));
    if (matching.length === 0) continue;
    const best = [...matching].sort((a, b) => (b.percent_off ?? -1) - (a.percent_off ?? -1))[0];
    const item = toTodayItem(entry, best, params.lat, params.lng);
    item.extra_discounts_count = Math.max(0, matching.length - 1);
    ranked.push(item);
  }

  ranked.sort(rankDiscount);

  const category_winners = PREVIEW_CATALOG_META.categories.map((cat) => {
    const eligible: TodayDealItem[] = [];
    for (const entry of PREVIEW_FIXTURES) {
      for (const discount of entry.discounts) {
        if (!matchesPayments(discount, selections)) continue;
        const allowed = discount.applicable_categories ?? entry.store.default_categories;
        if (!allowed.includes(cat.slug)) continue;
        if (discount.excluded_categories.includes(cat.slug)) continue;
        eligible.push(toTodayItem(entry, discount, params.lat, params.lng));
      }
    }
    eligible.sort(rankDiscount);
    return {
      category: cat.slug,
      category_label: cat.label,
      deal: eligible[0] ?? null,
    };
  });

  const one_stop_best = ranked.find((item) => item.is_full_basket) ?? null;
  const effectiveDate = new Date().toISOString().slice(0, 10);

  return {
    lat: params.lat,
    lng: params.lng,
    barrio: params.barrio,
    radius_m: params.radius_m,
    day: new Date().getDay() === 0 ? 6 : new Date().getDay() - 1,
    effective_date: effectiveDate,
    total_count: ranked.length,
    limit: params.limit,
    top_deals: ranked.slice(0, params.limit),
    category_winners,
    one_stop_best,
  };
}

export function buildPreviewMapDeals(params: { pairs?: string }): MapDealsResponse {
  const selections = parsePairsString(params.pairs);
  const pins: MapStorePin[] = [];

  for (const entry of PREVIEW_FIXTURES) {
    const matching = entry.discounts.filter((d) => matchesPayments(d, selections));
    if (matching.length === 0) continue;
    const best = [...matching].sort((a, b) => (b.percent_off ?? -1) - (a.percent_off ?? -1))[0];
    pins.push({
      store_id: entry.store.id,
      chain_id: entry.store.chain_id,
      name: entry.store.name,
      chain_name: entry.store.chain_name,
      store_type: entry.store.store_type,
      store_format: entry.store.store_format,
      is_full_basket: entry.store.is_full_basket,
      barrio: entry.store.barrio,
      zona_amba: entry.store.zona_amba,
      lat: entry.store.lat,
      lng: entry.store.lng,
      benefit_type: best.benefit_type,
      percent_off: best.percent_off,
      installments_count: best.installments_count,
      min_purchase_ars: best.min_purchase_ars,
      payment_method_id: best.payment_method_id,
      payment_method_name: best.payment_method_name,
      bank_issuer_id: best.bank_issuer_id,
      bank_issuer_name: best.bank_issuer_name,
      accent_hex: best.accent_hex,
      cap_amount_ars: best.cap_amount_ars,
      cap_period: best.cap_period,
      source: best.source,
      extra_discounts_count: Math.max(0, matching.length - 1),
    });
  }

  return {
    day: new Date().getDay() === 0 ? 6 : new Date().getDay() - 1,
    effective_date: new Date().toISOString().slice(0, 10),
    total_count: pins.length,
    truncated: false,
    pins,
  };
}

export function buildPreviewStoreDetail(params: {
  storeId: string;
  lat: number;
  lng: number;
}): StoreDetailResponse | null {
  const entry = PREVIEW_FIXTURES.find((f) => f.store.id === params.storeId) ?? PREVIEW_FIXTURES[0];
  if (!entry) return null;
  const dist = distanceMeters(params.lat, params.lng, entry.store.lat, entry.store.lng);
  const mapsUrl = `https://www.google.com/maps/search/?api=1&query=${entry.store.lat},${entry.store.lng}`;

  return {
    id: entry.store.id,
    chain_id: entry.store.chain_id,
    chain_name: entry.store.chain_name,
    is_single_store: entry.store.is_single_store,
    name: entry.store.name,
    store_type: entry.store.store_type,
    store_format: entry.store.store_format,
    is_full_basket: entry.store.is_full_basket,
    address: entry.store.address,
    barrio: entry.store.barrio,
    zona_amba: entry.store.zona_amba,
    lat: entry.store.lat,
    lng: entry.store.lng,
    google_maps_url: mapsUrl,
    directions_url: mapsUrl,
    distance_m: dist,
    discounts: entry.discounts,
    nearby_branches: entry.store.is_single_store
      ? []
      : [
          {
            store_id: entry.store.id,
            name: `${entry.store.chain_name} Palermo Viejo`,
            store_format: entry.store.store_format,
            address: "Av. Córdoba 4850",
            barrio: "Palermo",
            zona_amba: "caba",
            lat: entry.store.lat - 0.004,
            lng: entry.store.lng - 0.005,
            distance_m: dist + 420,
            directions_url: mapsUrl,
          },
        ],
  };
}
