import os
from datetime import date, datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import inspect, text
from sqlmodel import Session, SQLModel, create_engine, select

try:
    from .indicator_config import approved_indicator_category
    from ..model.cbdata import CentralBankNews
    from ..model.data import Indicator, IndicatorRevision
    from ..model.treasury_yield import TreasuryYield, TreasuryYieldRevision
except ImportError:
    from data.indicator_config import approved_indicator_category
    from model.cbdata import CentralBankNews
    from model.data import Indicator, IndicatorRevision
    from model.treasury_yield import TreasuryYield, TreasuryYieldRevision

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
    _migrate_indicator_columns(engine)
    _migrate_treasury_yield_columns(engine)


def create_write_db_and_tables():
    for database_engine in write_engines():
        SQLModel.metadata.create_all(database_engine)
        _migrate_indicator_columns(database_engine)
        _migrate_treasury_yield_columns(database_engine)


_INDICATOR_COLUMN_TYPES = {
    "country": "VARCHAR",
    "measurement_period": "VARCHAR",
    "release_date": "VARCHAR",
    "release_timestamp": "VARCHAR",
    "frequency": "VARCHAR",
    "revised_previous_value": "FLOAT",
    "source": "VARCHAR",
    "source_url": "VARCHAR",
    "seasonally_adjusted": "BOOLEAN",
    "annualized": "BOOLEAN",
    "retrieved_at": "VARCHAR",
    "revision_status": "VARCHAR",
    "is_approved": "BOOLEAN NOT NULL DEFAULT FALSE",
}


def _migrate_indicator_columns(database_engine):
    existing_columns = {
        column["name"]
        for column in inspect(database_engine).get_columns("indicator")
    }
    added_approval_column = "is_approved" not in existing_columns
    missing_columns = {
        name: sql_type
        for name, sql_type in _INDICATOR_COLUMN_TYPES.items()
        if name not in existing_columns
    }
    if not missing_columns:
        return

    with database_engine.begin() as connection:
        for name, sql_type in missing_columns.items():
            connection.execute(
                text(f"ALTER TABLE indicator ADD COLUMN {name} {sql_type}")
            )

    if added_approval_column:
        with Session(database_engine) as session:
            for indicator in session.exec(select(Indicator)).all():
                category = approved_indicator_category(
                    indicator.currency,
                    indicator.name,
                )
                indicator.is_approved = category is not None
                if category is not None:
                    indicator.category = category
            session.commit()


def _migrate_treasury_yield_columns(database_engine):
    existing_columns = {
        column["name"]
        for column in inspect(database_engine).get_columns("treasury_yield")
    }
    missing_columns = {
        "source": "VARCHAR",
        "source_url": "VARCHAR",
        "retrieved_at": "VARCHAR",
    }
    missing_columns = {
        name: sql_type
        for name, sql_type in missing_columns.items()
        if name not in existing_columns
    }
    if not missing_columns:
        return

    with database_engine.begin() as connection:
        for name, sql_type in missing_columns.items():
            connection.execute(
                text(f"ALTER TABLE treasury_yield ADD COLUMN {name} {sql_type}")
            )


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


def _optional_bool(value):
    if value is None or isinstance(value, bool):
        return value
    if value in (1, "1") or str(value).strip().lower() in {"true", "yes"}:
        return True
    if value in (0, "0") or str(value).strip().lower() in {"false", "no"}:
        return False
    raise ValueError(f"Expected a boolean-like source value, received {value!r}")


def store_events(
    events,
    source: str = "BiQuote economic calendar",
    source_url: str = "https://biquote.io/api/calendar",
):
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
                currency = str(
                    event.get("currency") or event.get("countryCode") or ""
                ).upper()
                name = event.get("name") or "Unknown"
                category = approved_indicator_category(currency, name)
                if category is None:
                    continue
                now = datetime.now(timezone.utc).isoformat()
                revised_previous = next(
                    (
                        event[key]
                        for key in (
                            "revisedPrevious",
                            "revised_previous",
                            "previousRevised",
                        )
                        if event.get(key) is not None
                    ),
                    None,
                )
                incoming = Indicator(
                    name=name,
                    country=event.get("country") or event.get("countryName"),
                    category=category,
                    currency=currency,
                    period=period,
                    measurement_period=(
                        event.get("measurementPeriod")
                        or event.get("measurement_period")
                        or event.get("referencePeriod")
                    ),
                    release_date=period,
                    release_timestamp=event.get("time"),
                    frequency=event.get("frequency"),
                    actual_value=event.get("actual"),
                    forecast_value=event.get("forecast"),
                    previous_value=event.get("previous"),
                    revised_previous_value=revised_previous,
                    unit=event.get("unit") or "",
                    source=event.get("source") or source,
                    source_url=event.get("sourceUrl") or source_url,
                    seasonally_adjusted=_optional_bool(
                        event.get("seasonallyAdjusted")
                    ),
                    annualized=_optional_bool(event.get("annualized")),
                    retrieved_at=now,
                    revision_status=(
                        "revised" if revised_previous is not None else "current"
                    ),
                    is_approved=True,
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
                    values_changed = any(
                        getattr(existing, field) != getattr(incoming, field)
                        for field in (
                            "actual_value",
                            "forecast_value",
                            "previous_value",
                            "revised_previous_value",
                        )
                    )
                    if values_changed:
                        session.add(
                            IndicatorRevision(
                                indicator_id=existing.id,
                                recorded_at=now,
                                actual_value=existing.actual_value,
                                forecast_value=existing.forecast_value,
                                previous_value=existing.previous_value,
                                revised_previous_value=existing.revised_previous_value,
                                source=existing.source,
                            )
                        )
                        incoming.revision_status = "revised"
                    existing.period = incoming.period
                    existing.country = incoming.country
                    existing.category = incoming.category
                    existing.measurement_period = incoming.measurement_period
                    existing.release_date = incoming.release_date
                    existing.release_timestamp = incoming.release_timestamp
                    existing.frequency = incoming.frequency
                    existing.actual_value = incoming.actual_value
                    existing.forecast_value = incoming.forecast_value
                    existing.previous_value = incoming.previous_value
                    existing.revised_previous_value = incoming.revised_previous_value
                    existing.unit = incoming.unit
                    existing.source = incoming.source
                    existing.source_url = incoming.source_url
                    existing.seasonally_adjusted = incoming.seasonally_adjusted
                    existing.annualized = incoming.annualized
                    existing.retrieved_at = incoming.retrieved_at
                    existing.revision_status = incoming.revision_status
                    existing.is_approved = True
                    updated += 1

            session.commit()
        if primary_result is None:
            primary_result = (created, updated, removed)

    return primary_result


def prune_unapproved_events() -> tuple[int, ...]:
    """Remove only economic-calendar rows excluded by the current indicator mapping."""
    create_write_db_and_tables()
    removals = []
    for database_engine in write_engines():
        with Session(database_engine) as session:
            rows = session.exec(select(Indicator)).all()
            excluded = [
                row for row in rows
                if approved_indicator_category(row.currency, row.name) is None
            ]
            for row in excluded:
                session.delete(row)
            session.commit()
        removals.append(len(excluded))
    return tuple(removals)