import os
from datetime import date, datetime
from pathlib import Path

from dotenv import load_dotenv
from sqlmodel import Session, SQLModel, create_engine, select

try:
    from .category import category_from_event_name
    from ..model.cbdata import CentralBankNews
    from ..model.data import Indicator
    from ..model.treasury_yield import TreasuryYield
except ImportError:
    from data.category import category_from_event_name
    from model.cbdata import CentralBankNews
    from model.data import Indicator
    from model.treasury_yield import TreasuryYield

load_dotenv()  # Load environment variables from .env file
load_dotenv(Path(__file__).resolve().parents[1] / ".env.secondary")

DATABASE_URL = os.getenv("DATABASE_URL")
SECONDARY_DATABASE_URL = os.getenv("DATABASE_URL_SECONDARY")

engine = create_engine(DATABASE_URL, echo=False)
secondary_engine = (
    create_engine(SECONDARY_DATABASE_URL, echo=False)
    if SECONDARY_DATABASE_URL
    else None
)


def write_engines():
    return (engine, secondary_engine) if secondary_engine is not None else (engine,)


def create_db_and_tables():
    SQLModel.metadata.create_all(engine)


def create_write_db_and_tables():
    for database_engine in write_engines():
        SQLModel.metadata.create_all(database_engine)


def get_session():
    with Session(engine) as session:
        yield session


def normalize_period(value):
    if not value:
        return ""

    text = str(value).strip()
    try:
        if "T" in text:
            return datetime.fromisoformat(text.replace("Z", "+00:00")).date().isoformat()
        return date.fromisoformat(text[:10]).isoformat()
    except ValueError:
        return text[:10]


def store_events(events):
    events = list(events)
    create_write_db_and_tables()
    primary_result = None
    for database_engine in write_engines():
        created = 0
        updated = 0
        removed = 0
        with Session(database_engine) as session:
            for event in events:
                period = normalize_period(event.get("time") or event.get("period"))
                incoming = Indicator(
                    name=event.get("name") or "Unknown",
                    category=category_from_event_name(event.get("name")),
                    currency=event.get("currency") or event.get("countryCode") or "",
                    period=period,
                    actual_value=event.get("actual"),
                    forecast_value=event.get("forecast"),
                    previous_value=event.get("previous"),
                    unit=event.get("unit") or "",
                )

                matches = session.exec(
                    select(Indicator)
                    .where(Indicator.name == incoming.name)
                    .where(Indicator.currency == incoming.currency)
                ).all()

                duplicates = [
                    row for row in matches
                    if normalize_period(row.period) == incoming.period
                ]
                existing = duplicates[0] if duplicates else None

                for duplicate in duplicates[1:]:
                    session.delete(duplicate)
                    removed += 1

                if existing is None:
                    session.add(incoming)
                    created += 1
                else:
                    existing.period = incoming.period
                    existing.category = incoming.category
                    existing.actual_value = incoming.actual_value
                    existing.forecast_value = incoming.forecast_value
                    existing.previous_value = incoming.previous_value
                    existing.unit = incoming.unit
                    updated += 1

            session.commit()
        if primary_result is None:
            primary_result = (created, updated, removed)

    return primary_result