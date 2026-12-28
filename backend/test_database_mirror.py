import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select
from sqlalchemy import text

from api.central_bank_news import main as store_news
from api.treasury_yields import fetch_and_store_treasury_yields
from data import db
from model.cbdata import CentralBankNews
from model.data import Indicator, IndicatorRevision
from model.treasury_yield import TreasuryYield


class DatabaseMirrorTests(unittest.TestCase):
    def setUp(self):
        self.engines = [
            create_engine(
                "sqlite://",
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
            )
            for _ in range(2)
        ]
        for engine in self.engines:
            SQLModel.metadata.create_all(engine)

    def tearDown(self):
        for engine in self.engines:
            engine.dispose()

    def _assert_rows(self, model, expected_count):
        for engine in self.engines:
            with Session(engine) as session:
                self.assertEqual(len(session.exec(select(model)).all()), expected_count)

    def test_economic_events_are_written_to_both_databases(self):
        event = {
            "name": "Consumer Price Index",
            "currency": "USD",
            "time": "2026-12-24",
            "actual": 3.1,
        }

        with (
            patch.object(db, "engine", self.engines[0]),
            patch.object(db, "secondary_engine", self.engines[1]),
        ):
            result = db.store_events([event])

        self.assertEqual(result, (1, 0, 0))
        self._assert_rows(Indicator, 1)

    def test_economic_revisions_preserve_superseded_values_and_filter_extras(self):
        first_event = {
            "name": "Core CPI",
            "currency": "USD",
            "time": "2026-12-24",
            "actual": 2.8,
            "forecast": 2.7,
            "previous": 2.6,
        }
        unrelated_event = {
            "name": "Treasury Auction",
            "currency": "USD",
            "time": "2026-12-24",
            "actual": 4.1,
        }

        with (
            patch.object(db, "engine", self.engines[0]),
            patch.object(db, "secondary_engine", self.engines[1]),
        ):
            first_result = db.store_events([first_event, unrelated_event])
            revised_result = db.store_events([{**first_event, "actual": 3.0}])

        self.assertEqual(first_result, (1, 0, 0))
        self.assertEqual(revised_result, (0, 1, 0))
        self._assert_rows(Indicator, 1)
        self._assert_rows(IndicatorRevision, 1)
        with Session(self.engines[0]) as session:
            revision = session.exec(select(IndicatorRevision)).one()
            current = session.exec(select(Indicator)).one()
        self.assertEqual(revision.actual_value, 2.8)
        self.assertEqual(current.actual_value, 3.0)
        self.assertEqual(current.source, "BiQuote economic calendar")
        self.assertTrue(current.is_approved)

    def test_pruning_removes_only_unmapped_indicator_rows_from_each_database(self):
        for database_engine in self.engines:
            with Session(database_engine) as session:
                session.add_all(
                    [
                        Indicator(
                            name="Core CPI",
                            category="Inflation",
                            currency="USD",
                            period="2026-12-01",
                            unit="%",
                            is_approved=True,
                        ),
                        Indicator(
                            name="Treasury Auction",
                            category="Other",
                            currency="USD",
                            period="2026-12-02",
                            unit="",
                            is_approved=False,
                        ),
                    ]
                )
                session.commit()

        with (
            patch.object(db, "engine", self.engines[0]),
            patch.object(db, "secondary_engine", self.engines[1]),
        ):
            deleted = db.prune_unapproved_events()

        self.assertEqual(deleted, (1, 1))
        self._assert_rows(Indicator, 1)

    def test_existing_indicator_table_gets_additive_schema_migration(self):
        legacy_engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        try:
            with legacy_engine.begin() as connection:
                connection.execute(
                    text(
                        "CREATE TABLE indicator ("
                        "id INTEGER PRIMARY KEY, name VARCHAR NOT NULL, "
                        "category VARCHAR NOT NULL, currency VARCHAR NOT NULL, "
                        "period VARCHAR NOT NULL, actual_value FLOAT, "
                        "forecast_value FLOAT, previous_value FLOAT, "
                        "unit VARCHAR NOT NULL, "
                        "UNIQUE(name, currency, period))"
                    )
                )
                connection.execute(
                    text(
                        "INSERT INTO indicator "
                        "(id, name, category, currency, period, unit) "
                        "VALUES (1, 'Core PCE', 'Other', 'USD', '2026-12-01', '%'), "
                        "(2, 'Treasury Auction', 'Other', 'USD', '2026-12-02', '')"
                    )
                )

            SQLModel.metadata.create_all(legacy_engine)
            db._migrate_indicator_columns(legacy_engine)

            with Session(legacy_engine) as session:
                rows = session.exec(select(Indicator).order_by(Indicator.id)).all()
            self.assertTrue(rows[0].is_approved)
            self.assertEqual(rows[0].category, "Inflation")
            self.assertFalse(rows[1].is_approved)
        finally:
            legacy_engine.dispose()

    @patch(
        "api.central_bank_news.FEEDS",
        {"USD": "https://example.com/feed"},
    )
    @patch(
        "api.central_bank_news.fetch",
        return_value=[
            {
                "currency": "USD",
                "title": "Policy rate decision",
                "date": "2026-12-24",
                "link": "https://example.com/rate",
                "summary": "Rate announcement",
                "text": "",
            }
        ],
    )
    def test_central_bank_news_is_written_to_both_databases(self, _mock_fetch):
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(db, "engine", self.engines[0]),
                patch.object(db, "secondary_engine", self.engines[1]),
                redirect_stdout(StringIO()),
            ):
                store_news(Path(directory) / "news.json")

        self._assert_rows(CentralBankNews, 1)

    @patch("api.treasury_yields.requests.get")
    def test_treasury_yields_are_written_to_both_databases(self, mock_get):
        def response_for_series(_url, params, timeout):
            self.assertEqual(timeout, 30)
            response = Mock()
            response.raise_for_status.return_value = None
            response.text = (
                f"observation_date,{params['id']}\n"
                "2026-12-17,4.10\n"
            )
            return response

        mock_get.side_effect = response_for_series

        with (
            patch.object(db, "engine", self.engines[0]),
            patch.object(db, "secondary_engine", self.engines[1]),
        ):
            result = fetch_and_store_treasury_yields()

        self.assertEqual(result, (3, 0))
        self._assert_rows(TreasuryYield, 3)


if __name__ == "__main__":
    unittest.main()
