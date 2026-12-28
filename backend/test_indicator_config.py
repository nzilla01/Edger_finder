import unittest

from data.indicator_config import (
    approved_indicator_category,
    supported_currencies,
)


class IndicatorConfigurationTests(unittest.TestCase):
    def test_approves_only_the_original_fourteen_indicators_per_economy(self):
        examples = {
            "USD": {
                "Monetary Policy": ("Federal Funds Rate",),
                "Inflation": (
                    "Core PCE Price Index", "PCE Price Index", "Core CPI",
                    "CPI", "Inflation Expectations",
                ),
                "Employment": (
                    "Nonfarm Payrolls", "Unemployment Rate",
                    "Average Hourly Earnings", "Employment Cost Index",
                    "Initial Jobless Claims",
                ),
                "Growth": ("GDP Growth Rate QoQ", "PCE Personal Spending", "ISM Services PMI"),
            },
            "EUR": {
                "Monetary Policy": (
                    "ECB Deposit Facility Rate", "Main Refinancing Operations Rate",
                    "Marginal Lending Facility Rate",
                ),
                "Inflation": (
                    "Headline HICP", "Core HICP", "Services Inflation",
                    "Inflation Expectations",
                ),
                "Employment": ("Negotiated Wage Growth", "Unemployment Rate"),
                "Growth": (
                    "GDP Growth Rate QoQ", "Retail Sales m/m",
                    "Industrial Production m/m", "Eurozone Services PMI",
                    "Eurozone Manufacturing PMI",
                ),
            },
            "GBP": {
                "Monetary Policy": ("Bank Rate",),
                "Inflation": (
                    "Headline CPI", "Core CPI", "Services CPI",
                    "Producer Input Prices", "Inflation Expectations",
                ),
                "Employment": (
                    "Average Weekly Earnings", "Unemployment Rate",
                    "Employment Change",
                ),
                "Growth": (
                    "GDP Growth Rate QoQ", "Retail Sales m/m",
                    "Services PMI", "Manufacturing PMI", "Household Consumption",
                ),
            },
            "JPY": {
                "Monetary Policy": ("BoJ Interest Rate Decision",),
                "Inflation": (
                    "National Core CPI", "National Headline CPI", "Tokyo Core CPI",
                    "Producer Price Index", "Inflation Expectations",
                ),
                "Employment": (
                    "Shunto", "Monthly Wage Growth", "Unemployment Rate",
                ),
                "Growth": (
                    "GDP Growth Rate QoQ", "Industrial Production m/m",
                    "Tankan Business Conditions", "Services PMI", "Manufacturing PMI",
                ),
            },
            "CHF": {
                "Monetary Policy": ("SNB Interest Rate Decision",),
                "Inflation": (
                    "Headline CPI", "Core CPI", "Producer and Import Prices",
                    "Inflation Expectations",
                ),
                "Employment": ("Unemployment Rate", "Wage Growth"),
                "Growth": (
                    "GDP Growth Rate QoQ", "Industrial Production y/y",
                    "Retail Sales y/y", "Manufacturing PMI", "Services Activity",
                    "Domestic Credit Growth",
                ),
                "External": ("Swiss Franc Exchange Rate",),
            },
            "CAD": {
                "Monetary Policy": ("BoC Overnight Rate",),
                "Inflation": (
                    "Headline CPI", "CPI-trim", "CPI-median",
                    "CPI excluding food and energy", "Consumer Inflation Expectations",
                ),
                "Employment": (
                    "Unemployment Rate", "Employment Change",
                    "Average Hourly Wages",
                ),
                "Growth": (
                    "GDP Growth Rate QoQ", "Retail Sales m/m", "Housing Starts",
                    "Business Outlook Survey", "Capacity Utilization",
                ),
            },
            "AUD": {
                "Monetary Policy": ("RBA Cash Rate Target",),
                "Inflation": (
                    "Headline CPI", "Trimmed Mean CPI", "Weighted Median CPI",
                    "Producer Price Index", "Wage Price Index",
                    "Inflation Expectations",
                ),
                "Employment": ("Unemployment Rate", "Employment Change"),
                "Growth": (
                    "GDP Growth Rate QoQ", "Household Consumption", "Retail Sales",
                    "Services PMI", "Manufacturing PMI",
                ),
            },
            "NZD": {
                "Monetary Policy": ("Official Cash Rate",),
                "Inflation": (
                    "Headline CPI", "Non-tradable Inflation", "Tradable Inflation",
                    "Core Inflation", "Producer Price Index",
                    "Inflation Expectations",
                ),
                "Employment": (
                    "Unemployment Rate", "Employment Change", "Labour Cost Index",
                ),
                "Growth": (
                    "GDP Growth Rate QoQ", "Retail Sales",
                    "Capacity Utilisation", "Business Confidence",
                ),
            },
        }

        self.assertEqual(
            set(supported_currencies()),
            {"USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD"},
        )
        for currency, categories in examples.items():
            with self.subTest(currency=currency):
                self.assertEqual(sum(map(len, categories.values())), 14)
            for expected_category, names in categories.items():
                for name in names:
                    with self.subTest(currency=currency, name=name):
                        self.assertEqual(
                            approved_indicator_category(currency, name),
                            expected_category,
                        )

    def test_excludes_releases_outside_the_original_allowlist(self):
        self.assertIsNone(approved_indicator_category("EUR", "US Core PCE"))
        self.assertIsNone(approved_indicator_category("CNY", "CPI"))
        self.assertIsNone(approved_indicator_category("USD", "Treasury Auction"))
        self.assertIsNone(
            approved_indicator_category("USD", "Exports m/m")
        )
        self.assertIsNone(
            approved_indicator_category("USD", "Continuing Jobless Claims")
        )
        self.assertIsNone(
            approved_indicator_category("USD", "Private Nonfarm Payrolls")
        )
        self.assertIsNone(
            approved_indicator_category("USD", "GDP Price Index q/q")
        )
        self.assertIsNone(
            approved_indicator_category("USD", "CPI n.s.a.")
        )
        self.assertIsNone(
            approved_indicator_category("EUR", "AIB Manufacturing PMI")
        )
        self.assertIsNone(
            approved_indicator_category("EUR", "NEVI Manufacturing PMI")
        )
        self.assertIsNone(
            approved_indicator_category("EUR", "UniCredit Bank Manufacturing PMI")
        )
        self.assertIsNone(
            approved_indicator_category("GBP", "BRC Retail Sales Monitor YoY")
        )
        self.assertIsNone(
            approved_indicator_category("JPY", "BoJ Tankan Large Industry Capex")
        )
        self.assertIsNone(
            approved_indicator_category("CHF", "Trade Balance")
        )
        self.assertIsNone(
            approved_indicator_category("CAD", "Common CPI y/y")
        )


if __name__ == "__main__":
    unittest.main()
