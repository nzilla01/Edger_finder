import re
from collections.abc import Mapping


def _normalize(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", value.lower()))


_INDICATORS: Mapping[str, Mapping[str, tuple[str, ...]]] = {
    "USD": {
        "Monetary Policy": (
            "federal funds rate", "fed funds rate", "fomc rate decision",
            "fomc interest rate decision",
        ),
        "Inflation": (
            "core pce price index", "core pce", "pce price index", "headline pce",
            "core cpi", "headline cpi", "consumer price index", "cpi",
            "inflation expectations",
        ),
        "Employment": (
            "nonfarm payrolls", "nonfarm employment", "unemployment rate",
            "average hourly earnings", "employment cost index",
            "initial jobless claims",
        ),
        "Growth": (
            "gdp", "gross domestic product", "pce personal spending",
            "personal spending", "ism services pmi",
        ),
    },
    "EUR": {
        "Monetary Policy": (
            "ecb deposit facility rate", "deposit facility rate",
            "main refinancing operations rate", "marginal lending facility rate",
            "ecb interest rate decision", "ecb refinancing rate",
        ),
        "Inflation": (
            "headline hicp", "hicp", "core hicp", "services inflation",
            "inflation expectations",
        ),
        "Employment": (
            "unemployment rate", "negotiated wage growth", "negotiated wages",
        ),
        "Growth": (
            "gdp", "gross domestic product", "retail sales", "industrial production",
            "services pmi", "manufacturing pmi",
        ),
    },
    "GBP": {
        "Monetary Policy": (
            "bank rate", "boe interest rate decision", "bank of england rate decision",
        ),
        "Inflation": (
            "headline cpi", "consumer price index", "cpi", "core cpi", "services cpi",
            "inflation expectations", "producer input prices",
            "producer output prices", "producer input and output prices",
        ),
        "Employment": (
            "average weekly earnings", "weekly earnings", "unemployment rate",
            "employment change",
        ),
        "Growth": (
            "gdp", "gross domestic product", "retail sales", "services pmi",
            "manufacturing pmi", "household consumption",
        ),
    },
    "JPY": {
        "Monetary Policy": (
            "boj policy rate", "boj interest rate decision",
            "bank of japan rate decision", "unsecured overnight call rate",
        ),
        "Inflation": (
            "national core cpi", "national headline cpi", "core cpi",
            "tokyo core cpi", "producer price index", "corporate goods price index",
            "inflation expectations",
        ),
        "Employment": (
            "shunto", "spring wage negotiations", "monthly wage growth",
            "unemployment rate",
        ),
        "Growth": (
            "gdp", "gross domestic product", "industrial production",
            "tankan business conditions", "tankan large manufacturing index",
            "tankan large non manufacturing index", "services pmi",
            "manufacturing pmi",
        ),
    },
    "CHF": {
        "Monetary Policy": (
            "snb policy rate", "snb interest rate decision",
            "swiss national bank rate",
        ),
        "Inflation": (
            "headline cpi", "consumer price index", "cpi", "core cpi",
            "producer and import prices",
            "inflation expectations",
        ),
        "Employment": (
            "unemployment rate", "wage growth",
        ),
        "Growth": (
            "gdp", "gross domestic product", "industrial production",
            "retail sales", "manufacturing pmi", "services activity",
            "domestic credit growth",
        ),
        "External": ("swiss franc exchange rate",),
    },
    "CAD": {
        "Monetary Policy": (
            "boc overnight rate", "overnight rate",
            "bank of canada interest rate decision",
        ),
        "Inflation": (
            "headline cpi", "consumer price index", "cpi", "cpi trim", "cpi trimmed mean",
            "cpi median", "cpi excluding food and energy", "core cpi",
            "consumer inflation expectations",
        ),
        "Employment": (
            "unemployment rate", "employment change", "average hourly wages",
            "average hourly wage",
        ),
        "Growth": (
            "gdp", "gross domestic product", "retail sales", "housing starts",
            "business outlook survey", "capacity utilization", "capacity utilisation",
        ),
    },
    "AUD": {
        "Monetary Policy": (
            "rba cash rate target", "cash rate target", "rba interest rate decision",
        ),
        "Inflation": (
            "headline cpi", "consumer price index", "cpi", "trimmed mean cpi",
            "weighted median cpi",
            "producer price index", "wage price index", "inflation expectations",
        ),
        "Employment": (
            "unemployment rate", "employment change",
        ),
        "Growth": (
            "gdp", "gross domestic product", "household consumption",
            "retail sales", "services pmi", "manufacturing pmi",
        ),
    },
    "NZD": {
        "Monetary Policy": (
            "official cash rate", "ocr", "rbnz interest rate decision",
            "reserve bank of new zealand rate decision",
        ),
        "Inflation": (
            "headline cpi", "consumer price index", "cpi", "non tradable inflation",
            "non tradables inflation", "tradable inflation",
            "tradables inflation", "core inflation", "producer price index",
            "inflation expectations",
        ),
        "Employment": (
            "unemployment rate", "employment change", "labour cost index",
            "labor cost index",
        ),
        "Growth": (
            "gdp", "gross domestic product", "retail sales",
            "capacity utilisation", "capacity utilization", "business confidence",
        ),
    },
}

_NORMALIZED_INDICATORS = {
    currency: {
        category: tuple(_normalize(alias) for alias in aliases)
        for category, aliases in categories.items()
    }
    for currency, categories in _INDICATORS.items()
}

_GDP_SUFFIXES = {
    "3",
    "annual",
    "annualised",
    "annualized",
    "change",
    "growth",
    "m",
    "mom",
    "monthly",
    "q",
    "qoq",
    "quarterly",
    "rate",
    "real",
    "y",
    "yoy",
}

_GDP_PREFIXES = {
    (),
    ("australia",),
    ("australian",),
    ("canada",),
    ("euro", "area"),
    ("eurozone",),
    ("japan",),
    ("new", "zealand"),
    ("switzerland",),
    ("uk",),
    ("united", "kingdom"),
    ("united", "states"),
    ("us",),
}

_CPI_PREFIXES = {
    (),
    ("headline",),
    ("national",),
    ("national", "headline"),
    ("united", "states"),
    ("us",),
}

_CPI_SUFFIXES = {
    "adv",
    "advanced",
    "annual",
    "annualised",
    "annualized",
    "change",
    "final",
    "flash",
    "inflation",
    "index",
    "m",
    "mom",
    "month",
    "monthly",
    "percent",
    "pct",
    "prel",
    "preliminary",
    "q",
    "qoq",
    "quarter",
    "quarterly",
    "rate",
    "y",
    "year",
    "yoy",
}

_EXCLUDED_NAME_PREFIXES = {
    "USD": (
        "continuing jobless claims",
        "adp nonfarm employment",
        "private nonfarm payrolls",
        "u6 unemployment rate",
        "initial jobless claims 4 week average",
    ),
    "EUR": ("aib ", "nevi ", "unicredit "),
    "GBP": ("brc retail sales", "retail sales ex fuel"),
    "JPY": (
        "boj trimmed mean core cpi",
        "boj weighted median core cpi",
        "industrial production forecast",
    ),
    "CAD": (
        "common cpi",
        "core retail sales",
        "full time employment change",
        "part time employment change",
    ),
    "AUD": (
        "full time employment change",
        "part time employment change",
    ),
    "NZD": ("core retail sales", "electronic card retail sales"),
}


def _matches_cpi_name(normalized_name: str) -> bool:
    words = normalized_name.split()
    for index, word in enumerate(words):
        if word != "cpi":
            continue
        prefix = tuple(words[:index])
        suffix = words[index + 1:]
        if prefix in _CPI_PREFIXES and all(
            token in _CPI_SUFFIXES for token in suffix
        ):
            return True
    return False


def _matches_indicator_name(normalized_name: str, alias: str) -> bool:
    if alias == "cpi":
        return _matches_cpi_name(normalized_name)
    if alias in {"gdp", "gross domestic product"}:
        words = normalized_name.split()
        phrase = alias.split()
        for index in range(len(words) - len(phrase) + 1):
            if words[index:index + len(phrase)] != phrase:
                continue
            prefix = tuple(words[:index])
            suffix = words[index + len(phrase):]
            if prefix in _GDP_PREFIXES and (
                not suffix or suffix[0] in _GDP_SUFFIXES
            ):
                return True
        return False

    return f" {alias} " in f" {normalized_name} "


def approved_indicator_category(currency: str, name: str | None) -> str | None:
    normalized_name = _normalize(name or "")
    if not normalized_name or re.search(r"\bn\s+s\s+a\b", normalized_name):
        return None

    if any(
        normalized_name.startswith(prefix)
        for prefix in _EXCLUDED_NAME_PREFIXES.get(currency.upper(), ())
    ):
        return None

    for category, aliases in _NORMALIZED_INDICATORS.get(currency.upper(), {}).items():
        if any(
            _matches_indicator_name(normalized_name, alias)
            for alias in aliases
        ):
            return category
    return None


def supported_currencies() -> tuple[str, ...]:
    return tuple(_INDICATORS)
