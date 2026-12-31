from dataclasses import dataclass

ALLOWED_DOMAINS = ("gub.uy", "impo.com.uy", "corteelectoral.gub.uy")

# Categories whose answers must be grounded in official content.
OFFICIAL_CATEGORIES = frozenset(
    {"nationality", "citizenship", "residency", "immigration", "documents", "taxes"}
)


@dataclass(frozen=True)
class OfficialSource:
    title: str
    url: str
    categories: frozenset[str]


SOURCES: tuple[OfficialSource, ...] = (
    OfficialSource(
        "Tipos de residencias en Uruguay (Migración)",
        "https://www.gub.uy/ministerio-interior/comunicacion/publicaciones/tipos-residencias-uruguay",
        frozenset({"residency", "immigration"}),
    ),
    OfficialSource(
        "Residencia legal permanente (gub.uy)",
        "https://www.gub.uy/tramites/residencia-legal-permanente",
        frozenset({"residency"}),
    ),
    OfficialSource(
        "Residencia legal permanente Mercosur (gub.uy)",
        "https://www.gub.uy/tramites/residencia-legal-permanente-mercosur",
        frozenset({"residency"}),
    ),
    OfficialSource(
        "Visas para ingresar a Uruguay (Relaciones Exteriores)",
        "https://www.gub.uy/ministerio-relaciones-exteriores/comunicacion/publicaciones/visas-para-ingresar-uruguay",
        frozenset({"residency", "immigration"}),
    ),
    OfficialSource(
        "Hoja de identidad provisoria: común y nómada digital (gub.uy)",
        "https://www.gub.uy/tramites/hoja-identidad-provisoria",
        frozenset({"immigration"}),
    ),
    OfficialSource(
        "Hoja de identidad provisoria para nómades digitales (Uruguay XXI)",
        "https://www.uruguayxxi.gub.uy/es/noticias/articulo/nomades-digitales-podran-vivir-y-trabajar-legalmente-en-uruguay/",
        frozenset({"immigration"}),
    ),
    OfficialSource(
        "Prórroga de permanencia temporaria (gub.uy)",
        "https://www.gub.uy/tramites/prorroga-permanencia-temporaria",
        frozenset({"immigration"}),
    ),
    OfficialSource(
        "Cédula de identidad (DNI) para extranjeros (gub.uy)",
        "https://www.gub.uy/tramites/documento-nacional-identidad-primera-vez-personas-nacidas-exterior-residencia-tramite-legal-definitiva-definitiva-mercosur",
        frozenset({"documents"}),
    ),
    OfficialSource(
        "Documentos extranjeros: antes de viajar (Relaciones Exteriores)",
        "https://www.gub.uy/ministerio-relaciones-exteriores/comunicacion/publicaciones/antes-de-viajar-uruguay",
        frozenset({"documents"}),
    ),
    OfficialSource(
        "Apostilla y legalización de documentos (gub.uy)",
        "https://www.gub.uy/tramites/apostilla-yo-legalizacion-documentos-publicos-uruguayos-extranjeros-tengan-efecto-exterior-republica",
        frozenset({"documents"}),
    ),
    OfficialSource(
        "Carta de ciudadanía legal (gub.uy)",
        "https://www.gub.uy/tramites/carta-ciudadania-ciudadania-legal-uruguaya",
        frozenset({"citizenship"}),
    ),
    OfficialSource(
        "Hijos y nietos de uruguayos — Certificado de Avecinamiento (gub.uy)",
        "https://www.gub.uy/tramites/certificado-avecinamiento",
        frozenset({"citizenship", "nationality"}),
    ),
    OfficialSource(
        "IMPO — Ley 16.021 (ciudadanía natural)",
        "https://www.impo.com.uy/bases/leyes/16021-1989",
        frozenset({"citizenship", "nationality"}),
    ),
    OfficialSource(
        "IMPO — Constitución, artículo 81 (nacionalidad)",
        "https://www.impo.com.uy/bases/constitucion/1967-1967/81",
        frozenset({"citizenship", "nationality"}),
    ),
    OfficialSource(
        "Residencia fiscal — causales (DGI)",
        "https://www.gub.uy/direccion-general-impositiva/comunicacion/publicaciones/causales-residencia-fiscal",
        frozenset({"taxes"}),
    ),
    OfficialSource(
        "Residencia fiscal desde 2026 — régimen de impatriados (DGI)",
        "https://www.gub.uy/direccion-general-impositiva/comunicacion/publicaciones/regimen-impatriados-residencia-fiscal-partir-del-01012026-opcion-irnr-10",
        frozenset({"taxes"}),
    ),
    OfficialSource(
        "IMPO — IRPF, escala de rentas del trabajo",
        "https://www.impo.com.uy/bases/todgi2023/101-2024/48_T7",
        frozenset({"taxes"}),
    ),
    OfficialSource(
        "Certificado de residencia fiscal (gub.uy)",
        "https://www.gub.uy/tramites/solicitud-certificado-residencia-fiscal-persona-fisica",
        frozenset({"taxes"}),
    ),
    OfficialSource(
        "Dirección General Impositiva (DGI)",
        "https://www.gub.uy/direccion-general-impositiva",
        frozenset({"employment"}),
    ),
    OfficialSource(
        "Instituto Nacional de Estadística (INE)",
        "https://www.gub.uy/instituto-nacional-estadistica",
        frozenset({"cost_of_living", "cities", "housing"}),
    ),
    OfficialSource(
        "Ministerio de Economía y Finanzas",
        "https://www.gub.uy/ministerio-economia-finanzas",
        frozenset({"banking", "cost_of_living"}),
    ),
    OfficialSource(
        "Ministerio de Salud Pública",
        "https://www.gub.uy/ministerio-salud-publica",
        frozenset({"healthcare"}),
    ),
    OfficialSource(
        "Banco de Previsión Social (BPS)",
        "https://www.bps.gub.uy",
        frozenset({"healthcare", "employment"}),
    ),
    OfficialSource(
        "Ministerio de Educación y Cultura",
        "https://www.gub.uy/ministerio-educacion-cultura",
        frozenset({"education", "culture"}),
    ),
    OfficialSource(
        "Ministerio de Trabajo y Seguridad Social",
        "https://www.gub.uy/ministerio-trabajo-seguridad-social",
        frozenset({"employment"}),
    ),
    OfficialSource(
        "Ministerio de Vivienda y Ordenamiento Territorial",
        "https://www.gub.uy/ministerio-vivienda-ordenamiento-territorial",
        frozenset({"housing"}),
    ),
    OfficialSource(
        "Ministerio de Transporte y Obras Públicas",
        "https://www.gub.uy/ministerio-transporte-obras-publicas",
        frozenset({"transport"}),
    ),
    OfficialSource(
        "Ministerio de Turismo",
        "https://www.gub.uy/ministerio-turismo",
        frozenset({"culture", "cities"}),
    ),
    OfficialSource(
        "Uruguay XXI",
        "https://www.uruguayxxi.gub.uy",
        frozenset({"general_uruguay", "cost_of_living", "banking", "employment"}),
    ),
    OfficialSource(
        "Portal del Estado uruguayo (gub.uy)",
        "https://www.gub.uy",
        frozenset({"general_uruguay"}),
    ),
)

# Shown when a category has no dedicated source, so every in-scope answer still cites something.
FALLBACK_CATEGORY = "general_uruguay"


def sources_for(category: str) -> list[OfficialSource]:
    """Every source of the category: the list above decides, nothing is dropped here."""
    return [s for s in SOURCES if category in s.categories] or [
        s for s in SOURCES if FALLBACK_CATEGORY in s.categories
    ]
