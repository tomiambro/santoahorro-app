import re
import unicodedata
from dataclasses import dataclass

from apps.catalog.choices import ZonaAmba


@dataclass(frozen=True)
class AmbaBarrio:
    slug: str
    label: str
    zona_amba: str
    lat: float
    lng: float


AMBA_BARRIOS: tuple[AmbaBarrio, ...] = (
    # CABA (25 barrios)
    AmbaBarrio("palermo", "Palermo", ZonaAmba.CABA, -34.5889, -58.4106),
    AmbaBarrio("belgrano", "Belgrano", ZonaAmba.CABA, -34.5612, -58.4565),
    AmbaBarrio("recoleta", "Recoleta", ZonaAmba.CABA, -34.5875, -58.3974),
    AmbaBarrio("caballito", "Caballito", ZonaAmba.CABA, -34.6186, -58.4426),
    AmbaBarrio("almagro", "Almagro", ZonaAmba.CABA, -34.6095, -58.4198),
    AmbaBarrio("villa-crespo", "Villa Crespo", ZonaAmba.CABA, -34.5993, -58.4437),
    AmbaBarrio("colegiales", "Colegiales", ZonaAmba.CABA, -34.5762, -58.4508),
    AmbaBarrio("nunez", "Núñez", ZonaAmba.CABA, -34.5453, -58.4631),
    AmbaBarrio("saavedra", "Saavedra", ZonaAmba.CABA, -34.5529, -58.4877),
    AmbaBarrio("villa-urquiza", "Villa Urquiza", ZonaAmba.CABA, -34.5724, -58.4874),
    AmbaBarrio("villa-devoto", "Villa Devoto", ZonaAmba.CABA, -34.5999, -58.5143),
    AmbaBarrio("flores", "Flores", ZonaAmba.CABA, -34.6285, -58.4628),
    AmbaBarrio("floresta", "Floresta", ZonaAmba.CABA, -34.6305, -58.4839),
    AmbaBarrio("boedo", "Boedo", ZonaAmba.CABA, -34.6263, -58.4173),
    AmbaBarrio("san-telmo", "San Telmo", ZonaAmba.CABA, -34.6212, -58.3731),
    AmbaBarrio("san-nicolas", "San Nicolás", ZonaAmba.CABA, -34.6037, -58.3816),
    AmbaBarrio("balvanera", "Balvanera", ZonaAmba.CABA, -34.6114, -58.4043),
    AmbaBarrio("barracas", "Barracas", ZonaAmba.CABA, -34.6442, -58.3732),
    AmbaBarrio("parque-patricios", "Parque Patricios", ZonaAmba.CABA, -34.6383, -58.4013),
    AmbaBarrio("chacarita", "Chacarita", ZonaAmba.CABA, -34.5878, -58.4526),
    AmbaBarrio("villa-del-parque", "Villa del Parque", ZonaAmba.CABA, -34.6054, -58.4911),
    AmbaBarrio("villa-pueyrredon", "Villa Pueyrredón", ZonaAmba.CABA, -34.5818, -58.5015),
    AmbaBarrio("coghlan", "Coghlan", ZonaAmba.CABA, -34.5608, -58.4743),
    AmbaBarrio("liniers", "Liniers", ZonaAmba.CABA, -34.6407, -58.5256),
    AmbaBarrio("mataderos", "Mataderos", ZonaAmba.CABA, -34.6562, -58.5059),
    # GBA Zona Norte (14 barrios / partidos)
    AmbaBarrio("san-martin", "San Martín", ZonaAmba.GBA_NORTE, -34.5754, -58.5382),
    AmbaBarrio("villa-ballester", "Villa Ballester", ZonaAmba.GBA_NORTE, -34.5477, -58.5554),
    AmbaBarrio("vicente-lopez", "Vicente López", ZonaAmba.GBA_NORTE, -34.5251, -58.4774),
    AmbaBarrio("olivos", "Olivos", ZonaAmba.GBA_NORTE, -34.5101, -58.4892),
    AmbaBarrio("florida", "Florida", ZonaAmba.GBA_NORTE, -34.5306, -58.5036),
    AmbaBarrio("munro", "Munro", ZonaAmba.GBA_NORTE, -34.5293, -58.5249),
    AmbaBarrio("martinez", "Martínez", ZonaAmba.GBA_NORTE, -34.4890, -58.4981),
    AmbaBarrio("san-isidro", "San Isidro", ZonaAmba.GBA_NORTE, -34.4708, -58.5280),
    AmbaBarrio("beccar", "Beccar", ZonaAmba.GBA_NORTE, -34.4631, -58.5356),
    AmbaBarrio("tigre", "Tigre", ZonaAmba.GBA_NORTE, -34.4260, -58.5796),
    AmbaBarrio("san-fernando", "San Fernando", ZonaAmba.GBA_NORTE, -34.4437, -58.5594),
    AmbaBarrio("pilar", "Pilar", ZonaAmba.GBA_NORTE, -34.4587, -58.9142),
    AmbaBarrio("escobar", "Escobar", ZonaAmba.GBA_NORTE, -34.3490, -58.7931),
    AmbaBarrio(
        "malvinas-argentinas", "Malvinas Argentinas", ZonaAmba.GBA_NORTE, -34.5023, -58.7037
    ),
    # GBA Zona Oeste (11 barrios / partidos)
    AmbaBarrio("moron", "Morón", ZonaAmba.GBA_OESTE, -34.6534, -58.6198),
    AmbaBarrio("castelar", "Castelar", ZonaAmba.GBA_OESTE, -34.6538, -58.6426),
    AmbaBarrio("haedo", "Haedo", ZonaAmba.GBA_OESTE, -34.6448, -58.5910),
    AmbaBarrio("ramos-mejia", "Ramos Mejía", ZonaAmba.GBA_OESTE, -34.6406, -58.5653),
    AmbaBarrio("ituzaingo", "Ituzaingó", ZonaAmba.GBA_OESTE, -34.6584, -58.6673),
    AmbaBarrio("merlo", "Merlo", ZonaAmba.GBA_OESTE, -34.6656, -58.7276),
    AmbaBarrio("moreno", "Moreno", ZonaAmba.GBA_OESTE, -34.6340, -58.7914),
    AmbaBarrio("caseros", "Caseros", ZonaAmba.GBA_OESTE, -34.6075, -58.5633),
    AmbaBarrio("ciudadela", "Ciudadela", ZonaAmba.GBA_OESTE, -34.6368, -58.5403),
    AmbaBarrio("hurlingham", "Hurlingham", ZonaAmba.GBA_OESTE, -34.5882, -58.6366),
    AmbaBarrio("san-justo", "San Justo", ZonaAmba.GBA_OESTE, -34.6772, -58.5608),
    # GBA Zona Sur (11 barrios / partidos)
    AmbaBarrio("avellaneda", "Avellaneda", ZonaAmba.GBA_SUR, -34.6611, -58.3647),
    AmbaBarrio("lanus", "Lanús", ZonaAmba.GBA_SUR, -34.7064, -58.3909),
    AmbaBarrio("lomas-de-zamora", "Lomas de Zamora", ZonaAmba.GBA_SUR, -34.7573, -58.4027),
    AmbaBarrio("banfield", "Banfield", ZonaAmba.GBA_SUR, -34.7430, -58.3961),
    AmbaBarrio("temperley", "Temperley", ZonaAmba.GBA_SUR, -34.7779, -58.3982),
    AmbaBarrio("quilmes", "Quilmes", ZonaAmba.GBA_SUR, -34.7206, -58.2546),
    AmbaBarrio("bernal", "Bernal", ZonaAmba.GBA_SUR, -34.7082, -58.2797),
    AmbaBarrio("berazategui", "Berazategui", ZonaAmba.GBA_SUR, -34.7634, -58.2116),
    AmbaBarrio("adrogue", "Adrogué", ZonaAmba.GBA_SUR, -34.7985, -58.3894),
    AmbaBarrio("florencio-varela", "Florencio Varela", ZonaAmba.GBA_SUR, -34.8126, -58.2757),
    AmbaBarrio("ezeiza", "Ezeiza", ZonaAmba.GBA_SUR, -34.8543, -58.5236),
)


def _normalize_barrio_key(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.strip().lower())
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "-", ascii_only).strip("-")


_BARRIO_INDEX: dict[str, AmbaBarrio] = {}
for _entry in AMBA_BARRIOS:
    _BARRIO_INDEX[_normalize_barrio_key(_entry.slug)] = _entry
    _BARRIO_INDEX[_normalize_barrio_key(_entry.label)] = _entry


def lookup_amba_barrio(query: str) -> AmbaBarrio | None:
    """Resolve an AMBA barrio/partido by slug or accent-insensitive label."""
    if not query:
        return None
    return _BARRIO_INDEX.get(_normalize_barrio_key(query))
