from django.db import models


class CategorySlug(models.TextChoices):
    CARNES = "carnes", "Carnes"
    FRUTAS_VERDURAS = "frutas_verduras", "Frutas y verduras"
    ALMACEN = "almacen", "Almacén y despensa"
    LACTEOS_FIAMBRES = "lacteos_fiambres", "Lácteos y fiambres"
    PANADERIA = "panaderia", "Panadería"
    DIETETICA = "dietetica", "Dietética y saludables"
    LIMPIEZA_HIGIENE = "limpieza_higiene", "Limpieza e higiene"
    FARMACIA = "farmacia", "Farmacia"


class StoreType(models.TextChoices):
    SUPERMERCADO = "supermercado", "Supermercado"
    CHINO = "chino", "Chino / Autoservicio"
    ALMACEN = "almacen", "Almacén"
    VERDULERIA = "verduleria", "Verdulería"
    CARNICERIA = "carniceria", "Carnicería"
    PANADERIA = "panaderia", "Panadería"
    DIETETICA = "dietetica", "Dietética"
    FARMACIA = "farmacia", "Farmacia"


DEFAULT_FULL_BASKET_STORE_TYPES: frozenset[str] = frozenset(
    {
        StoreType.SUPERMERCADO,
        StoreType.CHINO,
        StoreType.ALMACEN,
    }
)

STORE_TYPE_DEFAULT_CATEGORIES: dict[str, list[str]] = {
    StoreType.SUPERMERCADO: [
        CategorySlug.CARNES,
        CategorySlug.FRUTAS_VERDURAS,
        CategorySlug.ALMACEN,
        CategorySlug.LACTEOS_FIAMBRES,
        CategorySlug.PANADERIA,
        CategorySlug.DIETETICA,
        CategorySlug.LIMPIEZA_HIGIENE,
    ],
    StoreType.CHINO: [
        CategorySlug.ALMACEN,
        CategorySlug.LACTEOS_FIAMBRES,
        CategorySlug.PANADERIA,
        CategorySlug.LIMPIEZA_HIGIENE,
    ],
    StoreType.ALMACEN: [
        CategorySlug.ALMACEN,
        CategorySlug.LACTEOS_FIAMBRES,
        CategorySlug.PANADERIA,
        CategorySlug.LIMPIEZA_HIGIENE,
    ],
    StoreType.VERDULERIA: [CategorySlug.FRUTAS_VERDURAS],
    StoreType.CARNICERIA: [CategorySlug.CARNES],
    StoreType.PANADERIA: [CategorySlug.PANADERIA],
    StoreType.DIETETICA: [CategorySlug.DIETETICA],
    StoreType.FARMACIA: [CategorySlug.FARMACIA],
}


class ZonaAmba(models.TextChoices):
    CABA = "caba", "CABA"
    GBA_NORTE = "gba_norte", "GBA Zona Norte"
    GBA_OESTE = "gba_oeste", "GBA Zona Oeste"
    GBA_SUR = "gba_sur", "GBA Zona Sur"


class BenefitType(models.TextChoices):
    CASHBACK = "cashback", "Reintegro"
    INSTANT_DISCOUNT = "instant_discount", "Descuento en el acto"
    INSTALLMENTS = "installments", "Cuotas sin interés"


class CapPeriod(models.TextChoices):
    POR_COMPRA = "por_compra", "Por compra / transacción"
    DIARIO = "diario", "Diario"
    SEMANAL = "semanal", "Semanal"
    MENSUAL = "mensual", "Mensual"
    SIN_TOPE = "sin_tope", "Sin tope"


class PromoChannel(models.TextChoices):
    INSTORE = "instore", "Presencial"
    ONLINE = "online", "Online"
    BOTH = "both", "Presencial y online"


class DiscountSource(models.TextChoices):
    """Phase 1 provenance tiers strictly exclude `comercio` (deferred to Phase 2)."""

    OFICIAL = "oficial", "Oficial"
    VECINOS = "vecinos", "Vecinos"


class DiscountStatus(models.TextChoices):
    ACTIVE = "active", "Activo"
    HIDDEN_PENDING_REVIEW = "hidden_pending_review", "Oculto (en revisión)"
    EXPIRED = "expired", "Vencido"
    REJECTED = "rejected", "Rechazado"


class ScrapeRunType(models.TextChoices):
    PROMOS = "promos", "Promociones"
    STORES = "stores", "Sucursales"


class ScrapeRunStatus(models.TextChoices):
    RUNNING = "running", "En ejecución"
    SUCCESS = "success", "Exitoso"
    PARTIAL = "partial", "Parcial"
    FAILED = "failed", "Fallido"


class WeekdayBit:
    """7-bit mask aligned with Python date.weekday() (Mon=0..Sun=6)."""

    MON = 1 << 0
    TUE = 1 << 1
    WED = 1 << 2
    THU = 1 << 3
    FRI = 1 << 4
    SAT = 1 << 5
    SUN = 1 << 6
    ALL_DAYS = 0b1111111

    LABELS = (
        (MON, "Lun"),
        (TUE, "Mar"),
        (WED, "Mié"),
        (THU, "Jue"),
        (FRI, "Vie"),
        (SAT, "Sáb"),
        (SUN, "Dom"),
    )


def build_valid_days_mask(weekdays: list[int] | set[int] | tuple[int, ...]) -> int:
    """Convert Python weekday ints (Mon=0..Sun=6) into a 7-bit mask."""
    mask = 0
    for day in weekdays:
        if not 0 <= day <= 6:
            raise ValueError(f"Weekday index must be in 0..6, got {day}")
        mask |= 1 << day
    return mask


def format_valid_days_mask(mask: int) -> str:
    """Render a 7-bit mask as concise Argentine Spanish labels."""
    if mask == WeekdayBit.ALL_DAYS:
        return "Todos los días"
    return ", ".join(label for bit, label in WeekdayBit.LABELS if mask & bit)
