import unittest

from data.news_summary import summarize_news


class NewsSummaryTests(unittest.TestCase):
    def test_summary_includes_headline_and_cleans_feed_markup(self):
        summary = summarize_news(
            "The bank held its policy rate steady",
            "<p>Inflation remains elevated.</p><p>Growth is slowing.</p>",
        )

        self.assertIn("Central-bank focus:", summary)
        self.assertIn("interest rates and monetary policy", summary)
        self.assertIn("inflation and price stability", summary)
        self.assertIn("held its policy rate steady", summary)
        self.assertNotIn("<p>", summary)

    def test_summary_falls_back_to_article_text_then_headline(self):
        summary = summarize_news("Bank outlook", article_text="Inflation risks remain the key concern.")
        self.assertIn("Inflation risks", summary)
        self.assertIn("economic outlook and growth", summary)
        self.assertIn("Central-bank focus:", summarize_news("Bank outlook"))

    def test_summary_respects_maximum_length(self):
        summary = summarize_news("Bank outlook", "A long description. " * 50, max_length=80)

        self.assertLessEqual(len(summary), 80)


if __name__ == "__main__":
    unittest.main()
