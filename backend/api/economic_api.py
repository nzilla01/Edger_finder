import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import requests

try:
    from ..data import db
    from ..data.indicator_config import approved_indicator_category, supported_currencies
except ImportError:
    backend_dir = Path(__file__).resolve().parent.parent
    if str(backend_dir) not in sys.path:
        sys.path.insert(0, str(backend_dir))
    from data import db
    from data.indicator_config import approved_indicator_category, supported_currencies


CALENDAR_URL = "https://biquote.io/api/calendar"
CALENDAR_COUNTRIES_URL = "https://biquote.io/api/calendar/countries"
CALENDAR_LIMIT = 500
TOP_CURRENCIES = supported_currencies()


def fetch_and_store_economic_events(limit: int = 50) -> tuple[int, int, int]:
    if limit < 1 or limit > CALENDAR_LIMIT:
        raise ValueError(f"limit must be between 1 and {CALENDAR_LIMIT}")

    countries_by_currency = _get_countries_by_currency()
    start_date = date.today() - timedelta(days=1)
    end_date = date.today() + timedelta(days=7)
    events = []
    for currency in TOP_CURRENCIES:
        rows = _fetch_calendar_range(
            sorted(countries_by_currency[currency]),
            start_date,
            end_date,
            limit=limit,
        )
        for event in rows:
            event_currency = str(event.get("currency") or currency).upper()
            event_date = db.normalize_period(event.get("time") or event.get("period"))
            if (
                event_currency == currency
                and event.get("type") in (None, "indicator")
                and approved_indicator_category(
                    currency,
                    str(event.get("name") or ""),
                ) is not None
                and event_date
                and start_date.isoformat() <= event_date <= end_date.isoformat()
            ):
                event["currency"] = currency
                event.setdefault("country", event.get("countryCode"))
                events.append(event)

    return db.store_events(events)


def fetch_and_store_economic_event_history(
    start_date: date,
    end_date: date,
) -> tuple[int, int, int]:
    if start_date > end_date:
        raise ValueError("start_date must be on or before end_date")

    countries_by_currency = _get_countries_by_currency()

    events = []
    current_date = start_date
    while current_date <= end_date:
        next_month = (
            date(current_date.year + 1, 1, 1)
            if current_date.month == 12
            else date(current_date.year, current_date.month + 1, 1)
        )
        month_end = min(end_date, next_month - timedelta(days=1))

        for currency in TOP_CURRENCIES:
            country_codes = sorted(countries_by_currency[currency])
            rows = _fetch_calendar_range(country_codes, current_date, month_end)
            for event in rows:
                event_currency = str(event.get("currency") or currency).upper()
                event_date = db.normalize_period(event.get("time") or event.get("period"))
                if (
                    event_currency != currency
                    or event.get("type") not in (None, "indicator")
                    or approved_indicator_category(
                        currency,
                        str(event.get("name") or ""),
                    ) is None
                    or not event_date
                    or not start_date.isoformat() <= event_date <= end_date.isoformat()
                ):
                    continue
                event["currency"] = currency
                event.setdefault("country", event.get("countryCode"))
                events.append(event)

        current_date = month_end + timedelta(days=1)

    return db.store_events(events)


def _fetch_calendar_range(
    country_codes: list[str],
    start_date: date,
    end_date: date,
    limit: int = CALENDAR_LIMIT,
) -> list[dict[str, Any]]:
    response = requests.get(
        CALENDAR_URL,
        params={
            "countries": ",".join(country_codes),
            "from": start_date.isoformat(),
            "to": end_date.isoformat(),
            "type": "indicator",
            "limit": limit,
        },
        timeout=30,
    )
    response.raise_for_status()
    events = response.json()
    if not isinstance(events, list):
        raise RuntimeError("Economic calendar API did not return a list")
    if not all(isinstance(event, dict) for event in events):
        raise RuntimeError("Economic calendar API returned an invalid event")
    if len(events) < limit:
        return events
    if start_date == end_date:
        raise RuntimeError(
            f"Economic calendar reached its {limit}-row limit for "
            f"{','.join(country_codes)} on {start_date}"
        )

    midpoint = start_date + (end_date - start_date) // 2
    return (
        _fetch_calendar_range(country_codes, start_date, midpoint, limit)
        + _fetch_calendar_range(country_codes, midpoint + timedelta(days=1), end_date, limit)
    )


def _get_countries_by_currency() -> dict[str, set[str]]:
    response = requests.get(CALENDAR_COUNTRIES_URL, timeout=30)
    response.raise_for_status()
    country_rows = response.json()
    if not isinstance(country_rows, list):
        raise RuntimeError("Economic calendar countries endpoint did not return a list")

    countries_by_currency = {currency: set() for currency in TOP_CURRENCIES}
    for row in country_rows:
        if not isinstance(row, dict):
            continue
        currency = str(row.get("currency") or "").upper()
        country_code = str(row.get("code") or "").upper()
        if currency in countries_by_currency and country_code:
            countries_by_currency[currency].add(country_code)

    missing_currencies = [
        currency for currency, country_codes in countries_by_currency.items()
        if not country_codes
    ]
    if missing_currencies:
        raise RuntimeError(
            "Economic calendar has no country mapping for: "
            + ", ".join(missing_currencies)
        )

    return countries_by_currency


if __name__ == "__main__":
    db.create_db_and_tables()
    created, updated, removed = fetch_and_store_economic_events()
    print(
        f"API events stored: created={created}, "
        f"updated={updated}, duplicate rows removed={removed}"
    )