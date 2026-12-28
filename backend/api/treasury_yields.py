import csv
import math
from datetime import datetime, timedelta, timezone
from io import StringIO

import requests
from sqlmodel import Session, select

try:
    from ..data import db
    from ..model.treasury_yield import TreasuryYield, TreasuryYieldRevision
except ImportError:
    from data import db
    from model.treasury_yield import TreasuryYield, TreasuryYieldRevision


FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
SERIES_IDS = ("DGS2", "DGS10", "DFII10")
LOOKBACK_DAYS = 730


def parse_fred_csv(
    content: str,
    series_ids: tuple[str, ...] = SERIES_IDS,
) -> list[TreasuryYield]:
    reader = csv.DictReader(StringIO(content))
    fieldnames = set(reader.fieldnames or ())
    missing_columns = {"observation_date", *series_ids} - fieldnames
    if missing_columns:
        raise RuntimeError(
            "FRED CSV is missing columns: " + ", ".join(sorted(missing_columns))
        )

    observations = []
    for row in reader:
        raw_date = (row.get("observation_date") or "").strip()
        if not raw_date:
            raise RuntimeError("FRED CSV contains a row without an observation date")
        try:
            observation_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError as exc:
            raise RuntimeError(f"FRED CSV contains an invalid date: {raw_date}") from exc

        for series_id in series_ids:
            raw_value = (row.get(series_id) or "").strip()
            if not raw_value or raw_value == ".":
                continue
            try:
                value = float(raw_value)
            except ValueError as exc:
                raise RuntimeError(
                    f"FRED returned an invalid {series_id} value on {raw_date}"
                ) from exc
            if not math.isfinite(value):
                raise RuntimeError(
                    f"FRED returned a non-finite {series_id} value on {raw_date}"
                )
            observations.append(
                TreasuryYield(
                    series_id=series_id,
                    observation_date=observation_date,
                    value=value,
                )
            )

    return observations


def fetch_and_store_treasury_yields() -> tuple[int, int]:
    start_date = datetime.now(timezone.utc).date() - timedelta(days=LOOKBACK_DAYS)
    end_date = datetime.now(timezone.utc).date()
    observations = []
    for series_id in SERIES_IDS:
        response = requests.get(
            FRED_CSV_URL,
            params={
                "id": series_id,
                "cosd": start_date.isoformat(),
                "coed": end_date.isoformat(),
            },
            timeout=30,
        )
        response.raise_for_status()
        observations.extend(parse_fred_csv(response.text, (series_id,)))

    db.create_write_db_and_tables()
    observation_values = [
        (observation.series_id, observation.observation_date, observation.value)
        for observation in observations
    ]
    retrieved_at = datetime.now(timezone.utc).isoformat()
    primary_result = None
    for database_engine in db.write_engines():
        created = 0
        updated = 0
        with Session(database_engine) as session:
            existing_rows = session.exec(
                select(TreasuryYield).where(
                    TreasuryYield.observation_date >= start_date
                )
            ).all()
            existing = {
                (row.series_id, row.observation_date): row
                for row in existing_rows
            }

            for series_id, observation_date, value in observation_values:
                key = (series_id, observation_date)
                current = existing.get(key)
                if current is None:
                    session.add(
                        TreasuryYield(
                            series_id=series_id,
                            observation_date=observation_date,
                            value=value,
                            source="Federal Reserve Bank of St. Louis FRED",
                            source_url=f"https://fred.stlouisfed.org/series/{series_id}",
                            retrieved_at=retrieved_at,
                        )
                    )
                    created += 1
                elif current.value != value:
                    session.add(
                        TreasuryYieldRevision(
                            series_id=current.series_id,
                            observation_date=current.observation_date,
                            value=current.value,
                            recorded_at=retrieved_at,
                            source=current.source,
                        )
                    )
                    current.value = value
                    current.source = "Federal Reserve Bank of St. Louis FRED"
                    current.source_url = (
                        f"https://fred.stlouisfed.org/series/{series_id}"
                    )
                    current.retrieved_at = retrieved_at
                    updated += 1
                elif current.source is None:
                    current.source = "Federal Reserve Bank of St. Louis FRED"
                    current.source_url = (
                        f"https://fred.stlouisfed.org/series/{series_id}"
                    )
                    current.retrieved_at = retrieved_at

            session.commit()
        if primary_result is None:
            primary_result = (created, updated)

    return primary_result
