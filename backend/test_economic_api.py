import unittest
from datetime import date
from unittest.mock import patch

from api.economic_api import fetch_and_store_economic_event_history


class FakeResponse:
    def __init__(self, value):
        self.value = value

    def raise_for_status(self):
        pass

    def json(self):
        return self.value


class EconomicApiHistoryTests(unittest.TestCase):
    @patch("api.economic_api.db.store_events", return_value=(1, 0, 0))
    @patch("api.economic_api.requests.get")
    def test_fetches_all_currency_groups_and_stores_only_matching_indicators(
        self,
        mock_get,
        mock_store,
    ):
        country_rows = [
            {"code": "US", "currency": "USD"},
            {"code": "EU", "currency": "EUR"},
            {"code": "DE", "currency": "EUR"},
            {"code": "GB", "currency": "GBP"},
            {"code": "JP", "currency": "JPY"},
            {"code": "CA", "currency": "CAD"},
            {"code": "AU", "currency": "AUD"},
            {"code": "CH", "currency": "CHF"},
            {"code": "NZ", "currency": "NZD"},
            {"code": "CN", "currency": "CNY"},
        ]
        valid_event = {
            "currency": "USD",
            "name": "CPI",
            "type": "indicator",
            "time": "2026-06-26T12:00:00Z",
            "actual": 2.4,
        }

        def fake_get(url, **kwargs):
            if url.endswith("/countries"):
                return FakeResponse(country_rows)
            if kwargs["params"]["countries"] == "US":
                return FakeResponse([
                    valid_event,
                    {**valid_event, "name": "Treasury Auction"},
                    {**valid_event, "currency": "GBP"},
                    {**valid_event, "type": "holiday"},
                    {**valid_event, "time": "2026-06-25T12:00:00Z"},
                ])
            return FakeResponse([])

        mock_get.side_effect = fake_get

        result = fetch_and_store_economic_event_history(
            date(2026, 6, 26),
            date(2026, 6, 26),
        )

        self.assertEqual(result, (1, 0, 0))
        stored_events = mock_store.call_args.args[0]
        self.assertEqual(stored_events, [valid_event])
        eur_request = next(
            call for call in mock_get.call_args_list
            if call.kwargs.get("params", {}).get("countries") == "DE,EU"
        )
        self.assertEqual(eur_request.kwargs["params"]["from"], "2026-06-26")
        requested_countries = {
            call.kwargs.get("params", {}).get("countries")
            for call in mock_get.call_args_list
            if call.kwargs.get("params", {}).get("countries")
        }
        self.assertNotIn("CN", requested_countries)

    @patch("api.economic_api.requests.get")
    def test_rejects_reversed_date_range_before_fetching(self, mock_get):
        with self.assertRaisesRegex(ValueError, "start_date"):
            fetch_and_store_economic_event_history(
                date(2026, 6, 27),
                date(2026, 6, 26),
            )

        mock_get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
