from datetime import date, timedelta

import unittest

from sqlmodel import Session, SQLModel, create_engine
from sqlalchemy.pool import StaticPool

from api.app import (
    CentralBankNewsResponse,
    IndicatorResponse,
    TreasuryYieldResponse,
    list_events,
    list_news,
    list_yields,
)
from api.central_bank_news import to_iso
from model.cbdata import CentralBankNews
from model.data import Indicator
from model.treasury_yield import TreasuryYield


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        SQLModel.metadata.create_all(self.engine)
        self.session = Session(self.engine)

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_event_endpoint_filters_and_serializes_camel_case_values(self):
        self.session.add_all(
            [
                Indicator(
                    name="CPI",
                    category="Inflation",
                    currency="USD",
                    period="2026-12-01",
                    actual_value=3.1,
                    forecast_value=3.0,
                    previous_value=2.9,
                    unit="%",
                ),
                Indicator(
                    name="GDP",
                    category="Growth",
                    currency="USD",
                    period="2026-12-02",
                    unit="%",
                ),
                Indicator(
                    name="CPI",
                    category="Inflation",
                    currency="EUR",
                    period="2026-12-03",
                    unit="%",
                ),
            ]
        )
        self.session.commit()

        events = list_events(
            limit=10,
            currency="usd",
            category="Inflation",
            session=self.session,
        )
        response = IndicatorResponse.model_validate(events[0]).model_dump(by_alias=True)

        self.assertEqual(len(events), 1)
        self.assertEqual(response["currency"], "USD")
        self.assertEqual(response["actualValue"], 3.1)
        self.assertIn("forecastValue", response)

    def test_event_endpoint_returns_backfill_batches_over_500_rows(self):
        start = date(2026, 1, 1)
        self.session.add_all(
            [
                Indicator(
                    name="CPI",
                    category="Inflation",
                    currency="USD",
                    period=(start + timedelta(days=index)).isoformat(),
                    unit="%",
                )
                for index in range(501)
            ]
        )
        self.session.commit()

        events = list_events(
            limit=5000,
            currency="USD",
            category=None,
            session=self.session,
        )

        self.assertEqual(len(events), 501)

    def test_news_endpoint_limits_results_and_uses_frontend_field_names(self):
        self.session.add_all(
            [
                CentralBankNews(
                    currency="USD",
                    title="Rate update",
                    published_at="2026-12-24",
                    link="https://example.com/rates",
                    summary="Policy update",
                    stance=1,
                ),
                CentralBankNews(
                    currency="EUR",
                    title="Policy update",
                    published_at="2026-12-23",
                    summary="ECB update",
                ),
            ]
        )
        self.session.commit()

        news = list_news(limit=1, currency="usd", session=self.session)
        response = CentralBankNewsResponse.model_validate(news[0]).model_dump(by_alias=True)

        self.assertEqual(len(news), 1)
        self.assertEqual(response["publishedAt"], "2026-12-24")
        self.assertEqual(response["link"], "https://example.com/rates")
        self.assertEqual(response["stance"], 1)

    def test_news_endpoint_sorts_utc_iso_dates_chronologically(self):
        self.session.add_all(
            [
                CentralBankNews(
                    currency="USD",
                    title="Wednesday March",
                    published_at=to_iso("Wed, 4 Mar 2026 10:00:00 GMT"),
                ),
                CentralBankNews(
                    currency="USD",
                    title="Wednesday December",
                    published_at=to_iso("Wed, 16 Dec 2026 10:00:00 GMT"),
                ),
                CentralBankNews(
                    currency="USD",
                    title="Friday December",
                    published_at=to_iso("Fri, 18 Dec 2026 10:00:00 GMT"),
                ),
            ]
        )
        self.session.commit()

        news = list_news(limit=10, currency="USD", session=self.session)

        self.assertEqual(
            [item.title for item in news],
            ["Friday December", "Wednesday December", "Wednesday March"],
        )

    def test_yields_endpoint_filters_before_date_and_serializes_camel_case(self):
        self.session.add_all(
            [
                TreasuryYield(
                    series_id="DGS2",
                    observation_date=date(2026, 12, 17),
                    value=4.1,
                ),
                TreasuryYield(
                    series_id="DGS2",
                    observation_date=date(2026, 12, 18),
                    value=4.0,
                ),
                TreasuryYield(
                    series_id="DGS10",
                    observation_date=date(2026, 12, 18),
                    value=4.2,
                ),
            ]
        )
        self.session.commit()

        yields = list_yields(
            limit=10,
            before=date(2026, 12, 18),
            series_id="DGS2",
            session=self.session,
        )
        response = TreasuryYieldResponse.model_validate(yields[0]).model_dump(
            by_alias=True
        )

        self.assertEqual(len(yields), 1)
        self.assertEqual(response["seriesId"], "DGS2")
        self.assertEqual(response["observationDate"], date(2026, 12, 17))
        self.assertEqual(response["value"], 4.1)


if __name__ == "__main__":
    unittest.main()
