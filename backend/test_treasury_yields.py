import unittest
from unittest.mock import Mock, patch

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from api.treasury_yields import fetch_and_store_treasury_yields, parse_fred_csv
from model.treasury_yield import TreasuryYield, TreasuryYieldRevision


class TreasuryYieldTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        SQLModel.metadata.create_all(self.engine)

    def tearDown(self):
        self.engine.dispose()

    def test_parser_skips_missing_fred_values(self):
        csv_content = (
            "observation_date,DGS2,DGS10,DFII10\n"
            "2026-12-17,4.10,4.20,1.80\n"
            "2026-12-18,.,4.25,\n"
        )

        observations = parse_fred_csv(csv_content)

        self.assertEqual(
            [(row.series_id, row.observation_date.isoformat(), row.value)
             for row in observations],
            [
                ("DGS2", "2026-12-17", 4.1),
                ("DGS10", "2026-12-17", 4.2),
                ("DFII10", "2026-12-17", 1.8),
                ("DGS10", "2026-12-18", 4.25),
            ],
        )

    @patch("api.treasury_yields.requests.get")
    def test_fetch_persists_values_and_updates_revisions_idempotently(self, mock_get):
        dgs2_fetches = 0

        def response_for_series(_url, params, timeout):
            nonlocal dgs2_fetches
            self.assertEqual(timeout, 30)
            series_id = params["id"]
            if series_id == "DGS2":
                dgs2_fetches += 1
                values = ("4.10", "4.05") if dgs2_fetches == 1 else ("4.20", "4.10")
            else:
                values = ("4.10", "4.05")
            response = Mock()
            response.raise_for_status.return_value = None
            response.text = (
                f"observation_date,{series_id}\n"
                f"2026-12-17,{values[0]}\n"
                f"2026-12-18,{values[1]}\n"
            )
            return response

        mock_get.side_effect = response_for_series

        with (
            patch("api.treasury_yields.db.engine", self.engine),
            patch("api.treasury_yields.db.secondary_engine", None),
        ):
            first_result = fetch_and_store_treasury_yields()
            second_result = fetch_and_store_treasury_yields()
            third_result = fetch_and_store_treasury_yields()
            with Session(self.engine) as session:
                rows = session.exec(select(TreasuryYield)).all()
                revisions = session.exec(select(TreasuryYieldRevision)).all()

        self.assertEqual(first_result, (6, 0))
        self.assertEqual(second_result, (0, 2))
        self.assertEqual(third_result, (0, 0))
        self.assertEqual(len(rows), 6)
        self.assertEqual(len(revisions), 2)
        self.assertEqual(mock_get.call_count, 9)
        self.assertEqual(
            {(row.series_id, row.value) for row in rows if row.series_id == "DGS2"},
            {("DGS2", 4.2), ("DGS2", 4.1)},
        )
        self.assertEqual(
            {(row.series_id, row.value) for row in revisions},
            {("DGS2", 4.1), ("DGS2", 4.05)},
        )
        self.assertTrue(all(row.source == "Federal Reserve Bank of St. Louis FRED" for row in rows))


if __name__ == "__main__":
    unittest.main()
