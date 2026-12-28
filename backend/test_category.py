import unittest

from data.category import category_from_event_name


class EventCategoryTests(unittest.TestCase):
    def test_infers_category_from_event_name(self):
        examples = {
            "US CPI y/y": "Inflation",
            "Inflation Rate": "Inflation",
            "Nonfarm Payrolls": "Employment",
            "Federal Reserve Interest Rate Decision": "Monetary Policy",
            "ECB Deposit Facility Rate": "Monetary Policy",
            "BoC Overnight Rate": "Monetary Policy",
            "Trade Balance": "Trade",
            "Swiss Franc Exchange Rate": "Trade",
            "Housing Starts": "Housing",
            "Consumer Confidence": "Sentiment",
            "GDP q/q": "Growth",
            "Household Consumption": "Growth",
            "Unmapped event": "Other",
        }

        for event_name, expected_category in examples.items():
            with self.subTest(event_name=event_name):
                self.assertEqual(category_from_event_name(event_name), expected_category)
