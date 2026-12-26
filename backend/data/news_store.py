from collections.abc import Iterable, Mapping
from datetime import datetime
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlmodel import Session, select

try:
    from ..model.cbdata import CentralBankNews
    from .news_summary import summarize_news
except ImportError:
    from model.cbdata import CentralBankNews
    from data.news_summary import summarize_news


_TRACKING_QUERY_PARAMETERS = {"fbclid", "gclid", "mc_cid", "mc_eid"}


def _canonical_link(link: str) -> str:
    value = link.strip()
    try:
        parsed = urlsplit(value)
        if not parsed.scheme or not parsed.netloc:
            return value

        hostname = (parsed.hostname or "").lower()
        port = parsed.port
        if port and not (
            (parsed.scheme.lower() == "http" and port == 80)
            or (parsed.scheme.lower() == "https" and port == 443)
        ):
            hostname = f"{hostname}:{port}"

        query = sorted(
            (key, value)
            for key, value in parse_qsl(parsed.query, keep_blank_values=True)
            if not key.lower().startswith("utm_")
            and key.lower() not in _TRACKING_QUERY_PARAMETERS
        )
        path = parsed.path.rstrip("/") or "/"
        return urlunsplit(("", hostname, path, urlencode(query), ""))
    except ValueError:
        return value


def _prefer_existing(candidate: CentralBankNews, current: CentralBankNews) -> bool:
    if candidate.link and not current.link:
        return True
    if current.link and not candidate.link:
        return False
    if not candidate.link or not current.link:
        return False
    return (
        urlsplit(candidate.link).scheme.lower() == "https"
        and urlsplit(current.link).scheme.lower() != "https"
    )


def _normalized_date(value: str) -> str:
    normalized = " ".join(value.split())
    if not normalized:
        return ""

    try:
        parsed = datetime.fromisoformat(normalized.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(normalized)
        except (TypeError, ValueError, OverflowError):
            return normalized.casefold()
    return parsed.date().isoformat()


def _headline_key(currency: str, title: str, published_at: str) -> tuple[str, str, str] | None:
    normalized_title = " ".join(title.split()).casefold()
    if not normalized_title:
        return None
    return currency.casefold(), normalized_title, _normalized_date(published_at)


def upsert_central_bank_news(
    session: Session,
    items: Iterable[Mapping[str, str]],
) -> tuple[int, int, int]:
    created = 0
    updated = 0
    removed = 0
    updated_ids: set[int | None] = set()
    by_link: dict[tuple[str, str], CentralBankNews] = {}
    by_headline: dict[tuple[str, str, str], CentralBankNews] = {}

    for existing in session.exec(select(CentralBankNews)).all():
        key = _headline_key(existing.currency, existing.title, existing.published_at)
        link_key = (
            (existing.currency.casefold(), _canonical_link(existing.link))
            if existing.link
            else None
        )
        duplicate = by_link.get(link_key) if link_key else None
        if duplicate is None and key:
            candidate = by_headline.get(key)
            if candidate and (not existing.link or not candidate.link):
                duplicate = candidate

        if duplicate:
            removed += 1
            duplicate_stance = (
                existing.stance if existing.stance is not None else duplicate.stance
            )
            if _prefer_existing(existing, duplicate):
                session.delete(duplicate)
                if duplicate.id in updated_ids:
                    updated_ids.remove(duplicate.id)
                    updated -= 1
                for indexed_key, value in tuple(by_link.items()):
                    if value is duplicate:
                        by_link[indexed_key] = existing
                for indexed_key, value in tuple(by_headline.items()):
                    if value is duplicate:
                        by_headline[indexed_key] = existing
                survivor = existing
            else:
                session.delete(existing)
                survivor = duplicate
            if survivor.stance is None and duplicate_stance is not None:
                survivor.stance = duplicate_stance
                if survivor.id is not None and survivor.id not in updated_ids:
                    updated += 1
                    updated_ids.add(survivor.id)
        else:
            survivor = existing

        summary = summarize_news(survivor.title, survivor.summary, survivor.text)
        if survivor.summary != summary:
            survivor.summary = summary
            updated += 1
            if survivor.id is not None:
                updated_ids.add(survivor.id)

        if link_key:
            by_link[link_key] = survivor
        if key:
            by_headline[key] = survivor

    for item in items:
        currency = item["currency"]
        link = item.get("link") or None
        title = item.get("title", "")
        published_at = item.get("date", "")
        identity_title = title or item.get("summary", "")
        existing = (
            by_link.get((currency.casefold(), _canonical_link(link)))
            if link
            else None
        )
        headline_key = _headline_key(currency, identity_title, published_at)
        if existing is None and headline_key:
            existing = by_headline.get(headline_key)

        values = {
            "currency": currency,
            "title": title,
            "published_at": published_at,
            "link": link,
            "summary": summarize_news(
                title,
                item.get("summary", ""),
                item.get("text", ""),
            ),
            "text": item.get("text", ""),
        }

        if existing is None:
            existing = CentralBankNews(**values)
            session.add(existing)
            created += 1
        else:
            if not link and existing.link:
                values["link"] = existing.link
            changed = False
            for field, value in values.items():
                if getattr(existing, field) != value:
                    setattr(existing, field, value)
                    changed = True
            if changed and existing.id not in updated_ids:
                updated += 1

        if link:
            by_link[(currency.casefold(), _canonical_link(link))] = existing
        if headline_key:
            by_headline[headline_key] = existing

    session.commit()
    return created, updated, removed
