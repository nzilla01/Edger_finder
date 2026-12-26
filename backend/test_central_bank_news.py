import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from api.central_bank_news import fetch, main, to_iso


class CentralBankNewsTests(unittest.TestCase):
    @patch("api.central_bank_news.page_text", return_value="Article text")
    @patch("api.central_bank_news.get")
    def test_fetch_filters_keywords_and_limits_results(self, mock_get, _mock_page_text):
        mock_response = mock_get.return_value
        mock_response.content = b"""<?xml version="1.0"?>
        <rss><channel>
          <item>
            <title>Policy rate decision</title>
            <link>https://example.com/rate</link>
            <pubDate>Wed, 24 Dec 2026 10:00:00 GMT</pubDate>
            <description>Rate announcement</description>
          </item>
          <item>
            <title>General announcement</title>
            <link>https://example.com/general</link>
            <description>Not relevant</description>
          </item>
          <item>
            <title>Monetary policy outlook</title>
            <link>https://example.com/outlook</link>
            <description>Policy outlook</description>
          </item>
        </channel></rss>"""

        items = fetch("USD", "https://example.com/feed", max_items=1)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["currency"], "USD")
        self.assertEqual(items[0]["title"], "Policy rate decision")
        self.assertEqual(items[0]["date"], "2026-12-24T10:00:00+00:00")
        self.assertEqual(items[0]["text"], "Article text")

    def test_to_iso_converts_rss_and_naive_dates_to_utc(self):
        self.assertEqual(
            to_iso("Fri, 18 Dec 2026 10:00:00 GMT"),
            "2026-12-18T10:00:00+00:00",
        )
        self.assertEqual(
            to_iso("2026-12-18T12:00:00+02:00"),
            "2026-12-18T10:00:00+00:00",
        )
        self.assertEqual(to_iso(""), "")
        self.assertEqual(to_iso("unrecognized date"), "unrecognized date")

    @patch("api.central_bank_news.get")
    def test_fetch_rejects_feeds_without_entries(self, mock_get):
        mock_get.return_value.content = b"<rss><channel></channel></rss>"

        with self.assertRaisesRegex(ValueError, "no entries"):
            fetch("USD", "https://example.com/empty-feed")

    @patch("api.central_bank_news.fetch", return_value=[])
    @patch("api.central_bank_news.FEEDS", {"USD": "https://example.com/feed", "CHF": None})
    @patch("sqlmodel.Session")
    @patch("data.db.create_write_db_and_tables")
    @patch("data.news_store.upsert_central_bank_news", return_value=(0, 0, 0))
    def test_main_saves_results_and_reports_unconfigured_feeds(
        self,
        _mock_store,
        _mock_create_tables,
        _mock_session,
        _mock_fetch,
    ):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "cb_news.json"

            main(output_path)

            data = json.loads(output_path.read_text(encoding="utf-8"))

        self.assertEqual(data["results"], {"USD": []})
        self.assertEqual(data["errors"], {"CHF": "no feed URL set"})

    @patch("data.news_store.upsert_central_bank_news", return_value=(1, 0, 0))
    @patch("data.db.create_write_db_and_tables")
    @patch("sqlmodel.Session")
    @patch(
        "api.central_bank_news.fetch",
        return_value=[
            {
                "currency": "USD",
                "title": "Policy rate decision",
                "date": "2026-12-24",
                "link": "https://example.com/rate",
                "summary": "Rate announcement",
                "text": "Article text",
            }
        ],
    )
    @patch("api.central_bank_news.FEEDS", {"USD": "https://example.com/feed"})
    def test_main_displays_and_stores_fetched_articles(
        self,
        _mock_fetch,
        _mock_session,
        _mock_create_tables,
        mock_store,
    ):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "cb_news.json"
            output = StringIO()

            with redirect_stdout(output):
                main(output_path)

        self.assertIn("Policy rate decision", output.getvalue())
        self.assertIn("https://example.com/rate", output.getvalue())
        mock_store.assert_called()


if __name__ == "__main__":
    unittest.main()
