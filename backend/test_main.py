import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

import main


class IngestionWorkerTests(unittest.TestCase):
    @patch("main.time.sleep", side_effect=KeyboardInterrupt)
    @patch("main.treasury_yields.fetch_and_store_treasury_yields")
    @patch("main.cb_news.main")
    @patch("main.economic_api.fetch_and_store_economic_events", side_effect=RuntimeError("calendar down"))
    @patch("main.economic_api.db.create_db_and_tables")
    def test_worker_continues_to_news_job_after_calendar_failure(
        self,
        mock_create_tables,
        _mock_calendar,
        mock_news,
        mock_yields,
        mock_sleep,
    ):
        output = StringIO()
        with redirect_stdout(output), self.assertRaises(KeyboardInterrupt):
            main.run()

        mock_create_tables.assert_called_once_with()
        mock_news.assert_called_once_with()
        mock_yields.assert_called_once_with()
        mock_sleep.assert_called_once_with(main.INTERVAL_SECONDS)
        self.assertIn("calendar down", output.getvalue())


if __name__ == "__main__":
    unittest.main()
