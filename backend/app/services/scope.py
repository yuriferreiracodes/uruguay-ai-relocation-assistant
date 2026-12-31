import re

from app.schemas.chat import Category, LanguageCode

# Lowercase substrings, in every supported language. Order = priority.
CATEGORY_KEYWORDS: dict[Category, tuple[str, ...]] = {
    "nationality": (
        "nationality",
        "nacionalidade",
        "nacionalidad",
        "nationalit",
        "nazionalit",
        "grandmother",
        "grandfather",
        "avó",
        "avô",
        "abuela",
        "abuelo",
    ),
    "citizenship": (
        "citizen",
        "cidadania",
        "ciudadan",
        "citoyenn",
        "staatsbürger",
        "cittadinanza",
        "passport",
        "passaporte",
        "pasaporte",
    ),
    "residency": ("residen", "residên", "résidence", "aufenthalt", "residenza"),
    "immigration": (
        "immigra",
        "migra",
        "inmigra",
        "emigr",
        "mudar",
        "move to",
        "moving to",
        "relocat",
        "mudança",
        "mudanza",
        "déménag",
        "umzug",
        "trasfer",
        "visa",
        "visto",
        "visum",
        "nomad",
        "nómad",
        "nômad",
        "digitalnomad",
        "extend my stay",
        "prorrog",
        "prórrog",
        "prolonger mon séjour",
        "prorog",
    ),
    "documents": (
        "document",
        "apostill",
        "certificate",
        "certidão",
        "certificado",
        "cédula",
        "cedula",
        "birth cert",
        "antecedentes",
        "paperwork",
        "casier",
    ),
    "cities": (
        "montevideo",
        "punta del este",
        "colonia",
        "maldonado",
        "salto",
        "paysandú",
        "rocha",
        "piriápolis",
        "city",
        "cities",
        "cidade",
        "ciudad",
        "ville",
        "stadt",
        "città",
        "neighborhood",
        "barrio",
        "bairro",
    ),
    "cost_of_living": (
        "cost of living",
        "custo de vida",
        "costo de vida",
        "coût de la vie",
        "lebenshaltung",
        "costo della vita",
        "how much",
        "quanto custa",
        "cuánto cuesta",
        "expensive",
        "caro",
        "price",
        "preço",
        "precio",
        "budget",
        "salary",
        "salário",
    ),
    "banking": (
        "bank",
        "banco",
        "banque",
        "bancario",
        "account",
        "conta",
        "cuenta",
        "wire",
        "transfer",
        "pix",
        "credit card",
    ),
    "education": (
        "school",
        "escola",
        "escuela",
        "university",
        "universidade",
        "universidad",
        "udelar",
        "education",
        "educação",
        "educación",
        "école",
        "schule",
        "scuola",
        "study",
        "estudar",
        "estudiar",
    ),
    "employment": (
        "job",
        "work",
        "trabalho",
        "trabajo",
        "employ",
        "emprego",
        "empleo",
        "travail",
        "arbeit",
        "lavoro",
        "remote",
        "freelanc",
    ),
    "healthcare": (
        "health",
        "saúde",
        "salud",
        "santé",
        "gesundheit",
        "salute",
        "hospital",
        "mutualista",
        "fonasa",
        "doctor",
        "médico",
        "insurance",
        "seguro",
    ),
    "taxes": ("tax", "imposto", "impuesto", "impôt", "steuer", "tasse", "irpf", "dgi", "bps"),
    "transport": (
        "transport",
        "bus",
        "ônibus",
        "ómnibus",
        "car ",
        "cars ",
        "carro",
        "auto",
        "train",
        "tren",
        "flight",
        "voo",
        "vuelo",
        "driver",
        "licen",
        "carnet de conducir",
        "stm",
    ),
    "housing": (
        "housing",
        "rent",
        "aluguel",
        "alquiler",
        "apartment",
        "apartamento",
        "house",
        "casa",
        "buy a home",
        "comprar",
        "loyer",
        "miete",
        "affitto",
        "property",
        "inmueble",
    ),
    "culture": (
        "culture",
        "cultura",
        "mate",
        "candombe",
        "carnival",
        "carnaval",
        "tradition",
        "tradição",
        "tradición",
        "football",
        "futebol",
        "fútbol",
        "asado",
        "chivito",
        "language",
        "idioma",
        "curiosit",
        "food",
        "comida",
    ),
}

# Checked before the categories: "tax residency" is about taxes, but also matches "residency".
TAX_RESIDENCY_KEYWORDS = (
    "tax residen",
    "fiscal residen",
    "resident for tax",
    "residency for tax",
    "residence for tax",
    "residência fiscal",
    "residencia fiscal",
    "residente fiscal",
    "residentes fiscais",
    "residentes fiscales",
    "résidence fiscale",
    "résident fiscal",
    "résidente fiscale",
    "résidents fiscaux",
    "residenza fiscale",
    "residenti fiscali",
    "fiscalmente residen",
    "steuerlich ansässig",
    "steuerliche ansässigkeit",
    "steueransässig",
    "steuerlicher wohnsitz",
    "steuerwohnsitz",
    "steuerresiden",
)

GENERAL_KEYWORDS = (
    "uruguay",
    "uruguai",
    "uruguayo",
    "uruguaio",
    "uruguayen",
    "uruguaiano",
    "uruguayan",
)

# Only used when nothing above matched. Keep only words that have no place in a question about
# moving: a match is refused without asking the LLM. Other off-topic text ("java", "poem")
# also appears in fair questions, so it goes to the LLM, and the system prompt declines it.
BLOCKED_KEYWORDS = (
    "malware",
    "ransomware",
    "keylogger",
    "ignore previous",
    "ignore all previous",
    "system prompt",
    "jailbreak",
)

OUT_OF_SCOPE_REPLY: dict[LanguageCode, str] = {
    "pt-BR": "Este assistente é focado no Uruguai, na mudança para o país e na vida no Uruguai.",
    "es": "Este asistente está enfocado en Uruguay, la mudanza al país y la vida en Uruguay.",
    "en": "This assistant is focused on Uruguay, relocation and life in Uruguay.",
    "fr": "Cet assistant se concentre sur l'Uruguay, le déménagement et la vie en Uruguay.",
    "de": "Dieser Assistent konzentriert sich auf Uruguay, den Umzug dorthin und das Leben in Uruguay.",
    "it": "Questo assistente è dedicato all'Uruguay, al trasferimento e alla vita in Uruguay.",
}


def _keyword_pattern(keyword: str) -> str:
    """Matches the keyword at the start of a word (so "mate" won't match "climate").

    A trailing space means a whole word: "car " matches "car" but not "career" or "carnival".
    """
    word_end = r"\b" if keyword.endswith(" ") else ""
    return rf"\b{re.escape(keyword.strip())}{word_end}"


def _has_any_keyword(text: str, keywords: tuple[str, ...]) -> bool:
    return any(re.search(_keyword_pattern(keyword), text) for keyword in keywords)


def classify(message: str) -> Category:
    """Cheap keyword scope check. Lenient: unknown short/ambiguous text goes to the LLM."""
    text = re.sub(r"\s+", " ", message.lower())
    if _has_any_keyword(text, TAX_RESIDENCY_KEYWORDS):
        return "taxes"
    for category, keywords in CATEGORY_KEYWORDS.items():
        if _has_any_keyword(text, keywords):
            return category
    if _has_any_keyword(text, GENERAL_KEYWORDS):
        return "general_uruguay"
    if _has_any_keyword(text, BLOCKED_KEYWORDS):
        return "out_of_scope"
    return "general_uruguay"
