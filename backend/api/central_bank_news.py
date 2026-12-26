import json
import sys
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import feedparser
import requests
from bs4 import BeautifulSoup

try:
    from ..data.news_summary import summarize_news
except ImportError:
    from data.news_summary import summarize_news


FEEDS = {
    "USD": "https://www.federalreserve.gov/feeds/press_monetary.xml",
    "EUR": "https://www.ecb.europa.eu/rss/press.html",
    "GBP": "https://www.bankofengland.co.uk/rss/news",
    "JPY": "https://www.boj.or.jp/en/rss/whatsnew.xml",
    "CAD": "https://www.bankofcanada.ca/content_type/press-releases/feed/",
    "AUD": "https://www.rba.gov.au/rss/rss-cb-media-releases.xml",
    "CHF": None,
    "NZD": None,
    "CNY": None,
}

KEYWORDS = (
    "monetary policy",
    "interest rate",
    "bank rate",
    "cash rate",
    "policy rate",
    "fomc",
    "outlook",
    "minutes",
)

HEADERS = {"User-Agent": "Mozilla/5.0 (macrobias research script)"}


def to_iso(value: str) -> str:
    if not value:
        return ""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return value
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def _print_line(message: str) -> None:
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    safe_message = message.encode(encoding, errors="backslashreplace").decode(encoding)
    print(safe_message)


def get(url: str) -> requests.Response:
    response = requests.get(url, headers=HEADERS, timeout=20)
    response.raise_for_status()
    return response


def page_text(url: str, limit: int = 8000) -> str:
    """Return readable HTML text, or an empty string for PDFs and fetch failures."""
    if not url:
        return ""

    try:
        response = get(url)
    except requests.RequestException:
        return ""

    if "html" not in response.headers.get("content-type", "").lower():
        return ""

    soup = BeautifulSoup(response.content, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer"]):
        tag.decompose()

    body = soup.find("main") or soup
    return " ".join(body.get_text(" ").split())[:limit]


def fetch(currency: str, url: str, max_items: int = 3) -> list[dict[str, str]]:
    if max_items <= 0:
        return []

    feed = feedparser.parse(get(url).content)
    if not feed.entries:
        raise ValueError("no entries (wrong URL or not a feed)")

    items = []
    for entry in feed.entries:
        title = entry.get("title", "")
        summary = entry.get("summary", "")
        if not any(keyword in f"{title} {summary}".lower() for keyword in KEYWORDS):
            continue

        link = entry.get("link", "")
        article_text = page_text(link)
        items.append({
            "currency": currency,
            "title": title,
            "date": to_iso(entry.get("published") or entry.get("updated", "")),
            "link": link,
            "summary": summarize_news(title, summary, article_text),
            "text": article_text,
        })
        if len(items) >= max_items:
            break

    return items


def main(output_path: str | Path | None = None) -> None:
    try:
        from ..data import db
        from ..data.news_store import upsert_central_bank_news
    except ImportError:
        from data import db
        from data.news_store import upsert_central_bank_news

    from sqlmodel import Session

    db.create_write_db_and_tables()

    results = {}
    errors = {}

    for currency, url in FEEDS.items():
        if not url:
            errors[currency] = "no feed URL set"
            continue

        try:
            results[currency] = fetch(currency, url)
        except (requests.RequestException, ValueError) as exc:
            errors[currency] = str(exc)

    output = (
        Path(output_path)
        if output_path is not None
        else Path(__file__).resolve().parents[1] / "cb_news.json"
    )
    output.write_text(
        json.dumps({"results": results, "errors": errors}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    _print_line(f"News results saved to {output}")

    articles = [item for items in results.values() for item in items]
    primary_result = None
    for database_engine in db.write_engines():
        with Session(database_engine) as session:
            result = upsert_central_bank_news(session, articles)
        if primary_result is None:
            primary_result = result
    created, updated, removed = primary_result
    _print_line(
        f"Database: {created} articles created, {updated} updated, {removed} duplicates removed"
    )

    if not articles:
        _print_line("No matching news articles were returned; check feed errors and keyword matches.")

    for currency, items in results.items():
        _print_line(f"{currency} {len(items)} items")
        for item in items:
            _print_line(f"  {item['date']} | {item['title']}")
            _print_line(f"  {item['link']}")
    for currency, message in errors.items():
        _print_line(f"{currency} FAILED: {message}")


if __name__ == "__main__":
    main()
