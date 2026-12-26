import re


_CATEGORY_PATTERNS = (
    (
        "Inflation",
        (
            r"\binflation\b",
            r"\bcpi\b",
            r"\bpce\b",
            r"\bppi\b",
            r"\bhicp\b",
            "consumer price",
            "producer price",
            "price index",
        ),
    ),
    (
        "Employment",
        (
            "employment",
            "unemployment",
            "payroll",
            "nonfarm",
            "jobless",
            "labor market",
            "labour market",
            "wage",
            "initial claims",
            "continuing claims",
        ),
    ),
    (
        "Monetary Policy",
        (
            "interest rate",
            "rate decision",
            "policy rate",
            "monetary policy",
            "central bank",
            "fomc",
            "federal funds",
        ),
    ),
    (
        "Trade",
        ("trade balance", "trade deficit", "trade surplus", "exports", "imports", "current account"),
    ),
    (
        "Housing",
        ("housing", "home sales", "house price", "building permits", "construction starts"),
    ),
    (
        "Sentiment",
        (
            r"\bpmi\b",
            "purchasing managers",
            "confidence",
            "sentiment",
            "business survey",
            "consumer survey",
            "expectations",
        ),
    ),
    (
        "Growth",
        (
            r"\bgdp\b",
            "gross domestic product",
            "industrial production",
            "retail sales",
            "durable goods",
            "factory orders",
            "economic growth",
            "manufacturing output",
        ),
    ),
)


def category_from_event_name(name: str | None) -> str:
    normalized_name = str(name or "").lower()

    for category, patterns in _CATEGORY_PATTERNS:
        if any(
            re.search(pattern, normalized_name)
            if pattern.startswith(r"\b")
            else pattern in normalized_name
            for pattern in patterns
        ):
            return category

    return "Other"
