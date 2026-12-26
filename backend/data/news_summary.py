import re

from bs4 import BeautifulSoup


_FOCUS_TOPICS = (
    (
        "inflation and price stability",
        (r"\binflation\b", r"\bcpi\b", r"\bpce\b", r"\bprice stability\b", r"\bconsumer prices?\b"),
    ),
    (
        "interest rates and monetary policy",
        (r"\binterest rates?\b", r"\bpolicy rate\b", r"\bbank rate\b", r"\bcash rate\b", r"\bfomc\b", r"\bmonetary policy\b"),
    ),
    (
        "economic outlook and growth",
        (r"\boutlook\b", r"\bforecast\w*\b", r"\bprojection\w*\b", r"\beconomic growth\b", r"\bgdp\b"),
    ),
    (
        "employment and labor-market conditions",
        (r"\bemployment\b", r"\bunemployment\b", r"\bpayrolls?\b", r"\bwages?\b", r"\blabor market\b"),
    ),
    (
        "financial stability and banking conditions",
        (
            r"\bfinancial stability\b",
            r"\bbanking sector\b",
            r"\bbanking conditions\b",
            r"\bliquidity\b",
            r"\bcapital requirements?\b",
            r"\bstress tests?\b",
        ),
    ),
    (
        "bond-market conditions",
        (r"\bbond market\b", r"\bgovernment bonds?\b", r"\byields?\b"),
    ),
    (
        "monetary-policy discussions",
        (r"\bminutes\b", r"\bpolicy discussions?\b", r"\brate decision\b"),
    ),
)


def summarize_news(
    title: str,
    source_summary: str = "",
    article_text: str = "",
    max_length: int = 500,
) -> str:
    clean_title = _clean_text(title)
    source_text = _clean_text(source_summary) or _clean_text(article_text)
    source_text = re.sub(
        r"^Central-bank focus:.*?\.\s*Key point:\s*",
        "",
        source_text,
        flags=re.IGNORECASE,
    )
    clean_article_text = _clean_text(article_text)
    evidence = " ".join(part for part in (clean_title, source_text, clean_article_text) if part)
    topics = [
        topic
        for topic, patterns in _FOCUS_TOPICS
        if any(re.search(pattern, evidence, flags=re.IGNORECASE) for pattern in patterns)
    ][:2]
    focus = "; ".join(topics) or "the issue described in the announcement"
    sentences = [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", source_text) if sentence.strip()]
    key_idea = " ".join(sentences[:2]) if sentences else source_text

    if clean_title and clean_title.casefold() not in key_idea.casefold():
        key_idea = f"{clean_title}: {key_idea}" if key_idea else clean_title

    summary = f"Central-bank focus: {focus}."
    if key_idea:
        summary = f"{summary} Key point: {key_idea}"

    if len(summary) > max_length:
        prefix = f"Central-bank focus: {focus}. Key point: "
        available_length = max(0, max_length - len(prefix) - 3)
        shortened = key_idea[:available_length].rsplit(" ", 1)[0].rstrip(" ,;:")
        summary = f"{prefix}{shortened}..."

    return summary


def _clean_text(value: str) -> str:
    text = BeautifulSoup(value or "", "html.parser").get_text(" ", strip=True)
    return " ".join(text.split())
