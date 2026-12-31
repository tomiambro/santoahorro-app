import re
import unicodedata
from datetime import date, datetime
from zoneinfo import ZoneInfo

from santoahorro_scrapers.base.models import (
    ALL_DAYS_MASK,
    CapPeriod,
    CategorySlug,
    PaymentMethodId,
    Weekday,
    ZonaAmba,
    weekdays_to_mask,
)

ARGENTINA_TZ = ZoneInfo("America/Argentina/Buenos_Aires")

# Bounding box covering CABA and Gran Buenos Aires (Norte / Oeste / Sur).
AMBA_LAT_MIN = -35.05
AMBA_LAT_MAX = -34.30
AMBA_LON_MIN = -59.05
AMBA_LON_MAX = -58.05

_WEEKDAY_ORDER: tuple[Weekday, ...] = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_WEEKDAY_TOKENS: dict[str, int] = {
    "lunes": 0,
    "lun": 0,
    "lu": 0,
    "monday": 0,
    "mon": 0,
    "martes": 1,
    "mar": 1,
    "ma": 1,
    "tuesday": 1,
    "tue": 1,
    "miercoles": 2,
    "mie": 2,
    "mi": 2,
    "wednesday": 2,
    "wed": 2,
    "jueves": 3,
    "jue": 3,
    "ju": 3,
    "thursday": 3,
    "thu": 3,
    "viernes": 4,
    "vie": 4,
    "vi": 4,
    "friday": 4,
    "fri": 4,
    "sabado": 5,
    "sabados": 5,
    "sab": 5,
    "sa": 5,
    "saturday": 5,
    "sat": 5,
    "domingo": 6,
    "domingos": 6,
    "dom": 6,
    "do": 6,
    "sunday": 6,
    "sun": 6,
}

_BCRA_TO_BANK_ID: dict[str, str] = {
    "0007": "galicia",
    "0011": "bna",
    "0014": "provincia",
    "0015": "icbc",
    "0017": "bbva",
    "0027": "supervielle",
    "0029": "ciudad",
    "0034": "patagonia",
    "0044": "hipotecario",
    "0072": "santander",
    "0143": "brubank",
    "0191": "credicoop",
    "0285": "macro",
    "0299": "comafi",
}

_MODO_HUB_TO_BANK_ID: dict[str, str] = {
    "galicia": "galicia",
    "nacion": "bna",
    "bna": "bna",
    "provincia": "provincia",
    "bapro": "provincia",
    "icbc": "icbc",
    "bbva": "bbva",
    "supervielle": "supervielle",
    "ciudad": "ciudad",
    "patagonia": "patagonia",
    "hipotecario": "hipotecario",
    "santander": "santander",
    "brubank": "brubank",
    "credicoop": "credicoop",
    "macro": "macro",
    "comafi": "comafi",
    "naranjax": "naranja_x",
    "naranja": "naranja_x",
    "uala": "uala",
}

_BANK_NAME_PATTERNS: tuple[tuple[str, str], ...] = (
    ("galicia", "galicia"),
    ("nacion", "bna"),
    ("bna", "bna"),
    ("provincia", "provincia"),
    ("cuenta dni", "provincia"),
    ("icbc", "icbc"),
    ("bbva", "bbva"),
    ("frances", "bbva"),
    ("supervielle", "supervielle"),
    ("ciudad", "ciudad"),
    ("patagonia", "patagonia"),
    ("hipotecario", "hipotecario"),
    ("santander", "santander"),
    ("brubank", "brubank"),
    ("bruplus", "brubank"),
    ("credicoop", "credicoop"),
    ("macro", "macro"),
    ("comafi", "comafi"),
    ("naranja", "naranja_x"),
    ("uala", "uala"),
    ("mercado pago", "mercado_pago"),
    ("mercadopago", "mercado_pago"),
)

_CABA_BARRIOS = frozenset(
    {
        "agronomia",
        "almagro",
        "balvanera",
        "barracas",
        "belgrano",
        "boedo",
        "caballito",
        "chacarita",
        "coghlan",
        "colegiales",
        "constitucion",
        "flores",
        "floresta",
        "la boca",
        "la paternal",
        "liniers",
        "mataderos",
        "monte castro",
        "montserrat",
        "monserrat",
        "nueva pompeya",
        "nunez",
        "palermo",
        "parque avellaneda",
        "parque chacabuco",
        "parque chas",
        "parque patricios",
        "paternal",
        "puerto madero",
        "recoleta",
        "retiro",
        "saavedra",
        "san cristobal",
        "san nicolas",
        "san telmo",
        "velez sarsfield",
        "versalles",
        "villa crespo",
        "villa del parque",
        "villa devoto",
        "villa general mitre",
        "villa lugano",
        "villa luro",
        "villa ortuzar",
        "villa pueyrredon",
        "villa real",
        "villa riachuelo",
        "villa santa rita",
        "villa soldati",
        "villa urquiza",
    }
)

_GBA_NORTE_TERMS = (
    "san martin",
    "general san martin",
    "villa ballester",
    "villa lynch",
    "san andres",
    "billinghurst",
    "vicente lopez",
    "olivos",
    "florida",
    "munro",
    "la lucila",
    "martinez",
    "san isidro",
    "acassuso",
    "beccar",
    "boulogne",
    "villa adelina",
    "tigre",
    "nordelta",
    "general pacheco",
    "don torcuato",
    "el talar",
    "san fernando",
    "victoria",
    "virreyes",
    "pilar",
    "escobar",
    "garin",
    "ingeniero maschwitz",
    "belen de escobar",
    "malvinas argentinas",
    "los polvorines",
    "grand bourg",
    "tortuguitas",
    "san miguel",
    "bella vista",
    "muniz",
    "jose c. paz",
    "jose c paz",
)

_GBA_OESTE_TERMS = (
    "moron",
    "castelar",
    "haedo",
    "el palomar",
    "villa sarmiento",
    "tres de febrero",
    "caseros",
    "ciudadela",
    "santos lugares",
    "saenz pena",
    "martin coronado",
    "loma hermosa",
    "la matanza",
    "san justo",
    "ramos mejia",
    "lomas del mirador",
    "villa luzuriaga",
    "isidro casanova",
    "gonzalez catan",
    "gregorio de laferrere",
    "laferrere",
    "tapiales",
    "aldo bonzi",
    "ciudad evita",
    "villa madero",
    "tablada",
    "la tablada",
    "ituzaingo",
    "hurlingham",
    "william morris",
    "villa tesei",
    "merlo",
    "padua",
    "san antonio de padua",
    "moreno",
    "paso del rey",
)

_GBA_SUR_TERMS = (
    "avellaneda",
    "sarandi",
    "wilde",
    "dock sud",
    "gerli",
    "pineiro",
    "lanus",
    "remedios de escalada",
    "valentin alsina",
    "monte chingolo",
    "quilmes",
    "bernal",
    "ezpeleta",
    "don bosco",
    "san francisco solano",
    "lomas de zamora",
    "banfield",
    "temperley",
    "turdera",
    "llavallol",
    "almirante brown",
    "adrogue",
    "burzaco",
    "longchamps",
    "glew",
    "rafael calzada",
    "claypole",
    "jose marmol",
    "berazategui",
    "ranelagh",
    "hudson",
    "florencio varela",
    "esteban echeverria",
    "monte grande",
    "luis guillon",
    "canning",
    "ezeiza",
    "tristan suarez",
)

_EXCLUSION_PATTERNS: tuple[tuple[str, CategorySlug], ...] = (
    (r"\bcarn(?:e|es|iceria)\b", "carnes"),
    (r"\b(?:frutas?|verduras?|verduleria)\b", "frutas_verduras"),
    (r"\b(?:almacen|comestibles)\b", "almacen"),
    (r"\b(?:lacteos?|fiambres?|quesos?)\b", "lacteos_fiambres"),
    (r"\bpanaderia\b", "panaderia"),
    (r"\bdietetica\b", "dietetica"),
    (r"\b(?:limpieza|perfumeria|higiene)\b", "limpieza_higiene"),
    (r"\b(?:farmacia|medicamentos?|remedios?)\b", "farmacia"),
)

_NON_AMBA_MARKERS = (
    "especial noa",
    "especial nea",
    "exclusiva para las provincias",
    "exclusivo para las provincias",
    "usuarios nuevos interior",
    "jumbo neuquen",
    "jumbo tucuman",
    "jumbo godoy cruz",
    "jumbo vista pueblo",
    "jumbo nuevocentro",
    "neuquen",
    "tucuman",
    "godoy cruz",
    "nuevocentro",
    "salta",
    "jujuy",
    "chaco",
    "formosa",
    "misiones",
    "santiago del estero",
    "la rioja",
    "mendoza",
    "cordoba",
    "rosario",
    "mar del plata",
    "bahia blanca",
    "san juan",
    "bariloche",
    "corrientes",
    "santa fe",
    "entre rios",
    "san luis",
    "chubut",
    "tierra del fuego",
    "rio negro",
)


def today_argentina() -> date:
    return datetime.now(tz=ARGENTINA_TZ).date()


def strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def normalize_key(text: str) -> str:
    return re.sub(r"\s+", " ", strip_accents(text).lower()).strip()


def truncate_text(text: str, max_len: int) -> str:
    collapsed = re.sub(r"\s+", " ", text or "").strip()
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[: max_len - 1].rstrip() + "…"


def clean_text(text: str, max_len: int = 4000) -> str:
    """Normalize whitespace while preserving full legal/terms text up to max_len."""
    collapsed = re.sub(r"\s+", " ", text or "").strip()
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[: max_len - 1].rstrip() + "…"


def parse_spanish_weekdays(text: str) -> int | None:
    """Parse Spanish weekday expressions into the 7-bit mask (Mon=1 .. Sun=64)."""
    norm = normalize_key(text)
    if not norm:
        return None
    if "todos los dias" in norm or "todo el mes" in norm:
        return ALL_DAYS_MASK

    days: set[Weekday] = set()

    # Match ranges such as "lunes a jueves", "ma a vi", "viernes a domingo".
    range_pat = re.compile(
        r"\b(lunes|lun|lu|martes|mar|ma|miercoles|mie|mi|jueves|jue|ju|"
        r"viernes|vie|vi|sabados?|sab|sa|domingos?|dom|do)\s+(?:a|al|hasta)\s+"
        r"(lunes|lun|lu|martes|mar|ma|miercoles|mie|mi|jueves|jue|ju|"
        r"viernes|vie|vi|sabados?|sab|sa|domingos?|dom|do)\b"
    )
    for m in range_pat.finditer(norm):
        start_idx = _WEEKDAY_TOKENS[m.group(1)]
        end_idx = _WEEKDAY_TOKENS[m.group(2)]
        idx = start_idx
        for _ in range(7):
            days.add(_WEEKDAY_ORDER[idx])
            if idx == end_idx:
                break
            idx = (idx + 1) % 7

    # Match standalone weekday names (skipping ambiguous 2-letter tokens standalone).
    full_pat = re.compile(
        r"\b(lunes|martes|miercoles|jueves|viernes|sabados?|domingos?|"
        r"monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b"
    )
    for m in full_pat.finditer(norm):
        days.add(_WEEKDAY_ORDER[_WEEKDAY_TOKENS[m.group(1)]])

    return weekdays_to_mask(days) if days else None


def parse_cap_ars(text: str) -> tuple[int | None, CapPeriod | None]:
    """Extract ARS reimbursement cap and period cadence from Spanish promo text."""
    norm = normalize_key(text)
    if not norm:
        return None, None
    if "sin tope" in norm:
        return None, "sin_tope"

    cap_amount: int | None = None
    amt_match = re.search(
        r"tope(?:\s+de\s+reintegro)?(?:\s+unificado)?(?:\s+de)?\s*:?\s*\$\s*([\d.,]+)",
        norm,
    )
    if amt_match:
        digits = re.sub(r"[^\d]", "", amt_match.group(1))
        if digits:
            parsed = int(digits)
            if parsed > 0:
                cap_amount = parsed

    period: CapPeriod | None = None
    # Restrict cadence lookup near the cap mention if present.
    window = norm[amt_match.start() : amt_match.end() + 70] if amt_match else norm
    if any(k in window for k in ("por transaccion", "por compra", "por ticket", "por operacion")):
        period = "por_compra"
    elif any(k in window for k in ("por dia", "diario", "diaria")):
        period = "diario"
    elif any(k in window for k in ("por semana", "semanal")):
        period = "semanal"
    elif any(k in window for k in ("por mes", "mensual")):
        period = "mensual"

    return cap_amount, period


def parse_excluded_categories(text: str) -> list[CategorySlug]:
    """Extract excluded grocery/pharmacy categories from clauses like 'Excluye carnes'."""
    norm = normalize_key(text)
    if not norm:
        return []
    found: set[CategorySlug] = set()
    clause_pat = re.compile(r"(?:no incluye|excluye|excepto|sin incluir)([^.;\n]{0,180})")
    for clause in clause_pat.finditer(norm):
        snippet = clause.group(1)
        for pat, slug in _EXCLUSION_PATTERNS:
            if re.search(pat, snippet):
                found.add(slug)
    return sorted(found)


def parse_is_stackable(text: str) -> bool | None:
    norm = normalize_key(text)
    if not norm:
        return None
    if "no acumulable" in norm or "no combinable" in norm or "no es acumulable" in norm:
        return False
    if "acumulable con otras promociones" in norm or "es acumulable" in norm:
        return True
    if re.search(r"acumulable[^.]{0,30}\bsi\b", norm):
        return True
    return None


def parse_card_scope(text: str) -> str:
    norm = normalize_key(text)
    tags: list[str] = []
    if "credito" in norm:
        tags.append("Crédito")
    if "debito" in norm:
        tags.append("Débito")
    if "prepaga" in norm:
        tags.append("Prepaga")

    nets: list[str] = []
    for key, label in (
        ("visa", "Visa"),
        ("master", "Mastercard"),
        ("american express", "Amex"),
        ("amex", "Amex"),
        ("cabal", "Cabal"),
        ("maestro", "Maestro"),
    ):
        if key in norm and label not in nets:
            nets.append(label)

    parts = [" / ".join(tags), ", ".join(nets)]
    return truncate_text(" · ".join(p for p in parts if p), 120)


def parse_eligibility_note(text: str) -> str:
    norm = normalize_key(text)
    notes: list[str] = []
    for marker, label in (
        ("plan sueldo", "Plan Sueldo"),
        ("jubilados", "Jubilados"),
        ("mayores de 60", "Mayores de 60"),
        ("sorpresa santander", "Sorpresa Santander"),
        ("bruplus", "BruPlus"),
        ("ultraplus", "UltraPlus"),
        ("renta alta", "Renta Alta"),
        ("primera compra", "Primera compra"),
    ):
        if marker in norm and label not in notes:
            notes.append(label)
    return truncate_text(", ".join(notes), 160)


def is_non_amba_only_promo(text: str) -> bool:
    """Return True when a promo is explicitly restricted to regions outside AMBA."""
    norm = normalize_key(text)
    if not norm:
        return False
    if "especial noa" in norm or "especial nea" in norm or "usuarios nuevos interior" in norm:
        return True
    if "exclusiva para las provincias" in norm or "exclusivo para las provincias" in norm:
        if "buenos aires" not in norm:
            return True
    if any(marker in norm for marker in _NON_AMBA_MARKERS):
        if any(
            ok in norm
            for ok in ("republica argentina", "todo el pais", "caba", "amba", "buenos aires")
        ):
            return False
        return True
    return False


def normalize_bank_key(
    name: str | None = None,
    *,
    bcra_code: str | None = None,
    modo_hub_id: str | None = None,
) -> str | None:
    """Resolve bank aliases, BCRA codes, or MODO hub IDs to canonical BankIssuer IDs."""
    if bcra_code:
        code = bcra_code.strip().zfill(4)
        if len(code) == 5 and code.startswith("0"):
            code = code[1:]
        if code in _BCRA_TO_BANK_ID:
            return _BCRA_TO_BANK_ID[code]

    if modo_hub_id:
        hub = normalize_key(modo_hub_id).replace("-", "").replace(" ", "")
        if hub in _MODO_HUB_TO_BANK_ID:
            return _MODO_HUB_TO_BANK_ID[hub]

    if name:
        norm = normalize_key(name)
        for token, bank_id in _BANK_NAME_PATTERNS:
            if token in norm:
                return bank_id
    return None


_DIA_DENYLIST = (
    "buen dia",
    "buenos dias",
    "dia a dia",
    "todo el dia",
    "el dia",
    "dia y noche",
    "todos los dias",
    "cada dia",
    "nuevo dia",
    "otro dia",
    "gran dia",
    "lindo dia",
    "mejor dia",
    "feliz dia",
    "medio dia",
    "mediodia",
    "al dia",
)

_DIA_ANCHORED_RE = re.compile(
    r"^(?:(?:supermercados?|super|mini|market|maxi)\s+)?(?:super)?dia"
    r"(?:%|\s*%|\s+(?:market|maxi|express|tienda|go|&go|barrio|online|sucursal|\d+)"
    r"|[-_](?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|"
    r"noviembre|diciembre|ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)"
    r"|\s*$)"
)
_VEA_ANCHORED_RE = re.compile(
    r"^(?:(?:supermercados?|super|hiper)\s+)?vea(?:\s+(?:cencosud|market|express|sucursal|\d+)|$)"
)
_DISCO_ANCHORED_RE = re.compile(r"^(?:(?:supermercados?|super)\s+)?disco(?:\s+|$)|^disco-")
_COTO_ANCHORED_RE = re.compile(
    r"^(?:(?:supermercados?|super|hiper|mini|centro)\s+)?coto(?:\s+|$)|^coto-"
)

_OSM_WIKIDATA_TO_CHAIN: dict[str, str] = {
    "Q925132": "dia",
    "Q217599": "carrefour",
    "Q5175417": "coto",
    "Q6310862": "jumbo",
    "Q5808206": "disco",
    "Q6159842": "vea",
    "Q5435595": "farmacity",
    "Q1042480": "makro",
}


def parse_min_purchase_ars(text: str) -> int | None:
    """Extract optional minimum purchase threshold in ARS from Spanish promo text."""
    norm = normalize_key(text)
    if not norm:
        return None
    if "sin minimo de compra" in norm or "sin compra minima" in norm:
        return None
    patterns = (
        r"a partir de\s*\$\s*([\d.,]+)",
        r"compra minima(?:\s+de)?\s*:?\s*\$\s*([\d.,]+)",
        r"minimo de compra(?:\s+de)?\s*:?\s*\$\s*([\d.,]+)",
        (
            r"compras?\s+(?:mensuales?\s+)?(?:superiores|mayores|iguales o superiores)"
            r"\s+a\s*\$\s*([\d.,]+)"
        ),
        r"suma\s+igual\s+o\s+superior\s+a\s+(?:total\s+de\s+)?\$\s*([\d.,]+)",
        r"acumulando\s*\$\s*([\d.,]+)",
        r"\bdesde\s*\$\s*([\d.,]+)",
    )
    for pat in patterns:
        m = re.search(pat, norm)
        if m:
            digits = re.sub(r"[^\d]", "", m.group(1))
            if digits:
                val = int(digits)
                if val > 0:
                    return val
    return None


def detect_payment_method_and_bank(label: str, text: str) -> tuple[PaymentMethodId, str | None]:
    """Resolve payment_method_id and canonical bank_issuer_id for Argentine promos.

    Distinguishes Mercado Pago wallet balance ("MP (dinero en cuenta)" -> bank_issuer=None)
    from Mercado Pago credit/debit/prepaid cards ("credito"/"debito" + bank_issuer="mercado_pago").
    """
    norm_label = normalize_key(label)
    norm_text = normalize_key(text)
    combined = f"{norm_label} {norm_text}"
    label_bank = normalize_bank_key(label)

    if "modo" in combined:
        bank_id = label_bank or normalize_bank_key(text)
        if bank_id == "mercado_pago":
            bank_id = None
        return "modo", bank_id
    if "cuenta dni" in combined:
        return "cuenta_dni", "provincia"
    if label_bank == "mercado_pago" or (
        label_bank is None and ("mercado pago" in combined or "mercadopago" in combined)
    ):
        if "tarjeta de credito" in combined or "tarjetas de credito" in combined:
            return "credito", "mercado_pago"
        if "tarjeta de debito" in combined or "tarjeta prepaga" in combined:
            return "debito", "mercado_pago"
        return "mercado_pago", None
    if "debito" in norm_text and "credito" not in norm_text:
        return "debito", label_bank or normalize_bank_key(text)
    return "credito", label_bank or normalize_bank_key(text)


def normalize_chain_id(text: str) -> tuple[str | None, str]:
    """Resolve a chain name/brand/slug to (canonical chain_id, optional store_format)."""
    norm = normalize_key(text)
    if not norm:
        return None, ""
    if "carrefour" in norm:
        fmt = ""
        for candidate, label in (
            ("express", "Express"),
            ("market", "Market"),
            ("hiper", "Hiper"),
            ("maxi", "Maxi"),
        ):
            if candidate in norm:
                fmt = label
                break
        return "carrefour", fmt
    if "changomas" in norm or "chango mas" in norm:
        return "changomas", ""
    if "farmacity" in norm:
        return "farmacity", ""
    if "jumbo" in norm:
        return "jumbo", ""
    if "makro" in norm:
        return "makro", ""
    if _COTO_ANCHORED_RE.search(norm):
        return "coto", ""
    if _DISCO_ANCHORED_RE.search(norm):
        return "disco", ""
    if _VEA_ANCHORED_RE.search(norm):
        return "vea", ""
    if not any(denied in norm for denied in _DIA_DENYLIST) and _DIA_ANCHORED_RE.search(norm):
        return "dia", ""
    return None, ""


def match_osm_chain(tags: dict[str, str]) -> tuple[str | None, str]:
    """Strictly match OSM element tags to a known chain using wikidata -> brand -> name."""
    name = str(tags.get("name") or "").strip()
    brand = str(tags.get("brand") or "").strip()
    wikidata = str(tags.get("brand:wikidata") or "").strip()

    if wikidata in _OSM_WIKIDATA_TO_CHAIN:
        chain_id = _OSM_WIKIDATA_TO_CHAIN[wikidata]
        _, fmt = normalize_chain_id(f"{brand} {name}")
        return chain_id, fmt

    if brand:
        return normalize_chain_id(brand)

    return normalize_chain_id(name)


def classify_amba_location(
    lat: float,
    lon: float,
    *,
    city: str = "",
    state: str = "",
    suburb: str = "",
) -> tuple[str, ZonaAmba] | None:
    """Validate AMBA coordinates and map to (display_barrio, zona_amba)."""
    if not (AMBA_LAT_MIN <= lat <= AMBA_LAT_MAX and AMBA_LON_MIN <= lon <= AMBA_LON_MAX):
        return None

    norm_suburb = normalize_key(suburb)
    norm_city = normalize_key(city)
    norm_state = normalize_key(state)
    combined = " ".join(p for p in (norm_suburb, norm_city, norm_state) if p)

    display_barrio = (suburb or city).strip()
    if display_barrio.lower() in (
        "ciudad autonoma de buenos aires",
        "caba",
        "capital federal",
        "buenos aires",
    ):
        display_barrio = suburb.strip() or "CABA"

    if any(
        k in norm_state or k in norm_city
        for k in ("ciudad autonoma de buenos aires", "capital federal", "caba")
    ):
        return (truncate_text(display_barrio or "CABA", 100), "caba")
    if norm_suburb in _CABA_BARRIOS or norm_city in _CABA_BARRIOS:
        return (truncate_text(display_barrio or "CABA", 100), "caba")

    for term in _GBA_NORTE_TERMS:
        if term in combined:
            return (truncate_text(display_barrio or term.title(), 100), "gba_norte")
    for term in _GBA_OESTE_TERMS:
        if term in combined:
            return (truncate_text(display_barrio or term.title(), 100), "gba_oeste")
    for term in _GBA_SUR_TERMS:
        if term in combined:
            return (truncate_text(display_barrio or term.title(), 100), "gba_sur")

    # Geometric fallback when OSM lacks addr:suburb / addr:city tags.
    if -34.705 <= lat <= -34.527 and -58.531 <= lon <= -58.335:
        return (truncate_text(display_barrio or "CABA", 100), "caba")
    if lat > -34.59 and lon <= -58.46:
        return (truncate_text(display_barrio or "GBA Zona Norte", 100), "gba_norte")
    if lat > -34.67 and lon < -58.53:
        return (truncate_text(display_barrio or "GBA Zona Oeste", 100), "gba_oeste")
    return (truncate_text(display_barrio or "GBA Zona Sur", 100), "gba_sur")
