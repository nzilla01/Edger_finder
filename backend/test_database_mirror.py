import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from api.central_bank_news import main as store_news
from api.treasury_yields import fetch_and_store_treasury_yields
from data import db
from model.cbdata import CentralBankNews
from model.data import Indicator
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
