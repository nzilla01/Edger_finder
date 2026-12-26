import unittest

from sqlmodel import Session, SQLModel, create_engine, select

from model.cbdata import CentralBankNews
from data.news_store import upsert_central_bank_news


class CentralBankNewsStoreTests(unittest.TestCase):
    def test_upsert_updates_an_existing_article(self):
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)
        article = {
            "currency": "USD",
            "title": "Rate decision",
            "date": "2026-12-24",
            "link": "https://example.com/rate",
            "summary": "Initial summary",
            "text": "Initial text",
        }

        with Session(engine) as session:
            self.assertEqual(upsert_central_bank_news(session, [article]), (1, 0, 0))
            updated_article = {**article, "summary": "Updated summary"}
            self.assertEqual(upsert_central_bank_news(session, [updated_article]), (0, 1, 0))

            stored = session.exec(
                select(CentralBankNews).where(CentralBankNews.link == article["link"])
            ).one()
        engine.dispose()

        self.assertIn("Rate decision", stored.summary)
        self.assertIn("Updated summary", stored.summary)
        self.assertIn("Central-bank focus:", stored.summary)
        self.assertEqual(stored.text, "Initial text")

    def test_upsert_deduplicates_repeated_links_in_one_batch(self):
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)
        article = {
            "currency": "USD",
            "title": "Rate decision",
            "date": "2026-12-24",
            "link": "https://example.com/rate",
            "summary": "Policy rate update",
            "text": "",
        }

        with Session(engine) as session:
            created, updated, removed = upsert_central_bank_news(session, [article, article])
            stored = session.exec(select(CentralBankNews)).all()
        engine.dispose()

        self.assertEqual((created, updated, removed), (1, 0, 0))
        self.assertEqual(len(stored), 1)

    def test_upsert_deduplicates_links_with_tracking_parameters(self):
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)
        first = {
            "currency": "EUR",
            "title": "Policy outlook",
            "date": "Wed, 24 Dec 2026 10:00:00 GMT",
            "link": "https://Example.com/news?utm_source=feed&id=1#article",
            "summary": "Outlook update",
        }
        second = {
            **first,
            "date": "2026-12-24T10:00:00Z",
            "link": "http://example.com/news?id=1",
        }

        with Session(engine) as session:
            created, updated, removed = upsert_central_bank_news(session, [first, second])
            stored = session.exec(select(CentralBankNews)).all()
        engine.dispose()

        self.assertEqual((created, updated, removed), (1, 1, 0))
        self.assertEqual(len(stored), 1)

    def test_upsert_removes_legacy_http_https_duplicates(self):
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)

        with Session(engine) as session:
            session.add_all(
                [
                    CentralBankNews(
                        currency="JPY",
                        title="Policy meeting minutes",
                        published_at="2026-12-24",
                        link="https://example.com/minutes.pdf",
                    ),
                    CentralBankNews(
                        currency="JPY",
                        title="Policy meeting minutes",
                        published_at="2026-12-24",
                        link="http://example.com/minutes.pdf",
                    ),
                ]
            )
            session.commit()

            created, updated, removed = upsert_central_bank_news(session, [])
            stored = session.exec(select(CentralBankNews)).all()

        engine.dispose()
        self.assertEqual((created, updated, removed), (0, 1, 1))
        self.assertEqual(len(stored), 1)
        self.assertEqual(stored[0].link, "https://example.com/minutes.pdf")

    def test_upsert_copies_stance_from_duplicate_to_surviving_row(self):
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)

        with Session(engine) as session:
            session.add_all(
                [
                    CentralBankNews(
                        currency="JPY",
                        title="Policy meeting minutes",
                        published_at="2026-12-24",
                        link="https://example.com/minutes.pdf",
                    ),
                    CentralBankNews(
                        currency="JPY",
                        title="Policy meeting minutes",
                        published_at="2026-12-24",
                        link="http://example.com/minutes.pdf",
                        stance=-1,
                    ),
                ]
            )
            session.commit()

            created, updated, removed = upsert_central_bank_news(session, [])
            stored = session.exec(select(CentralBankNews)).one()

        engine.dispose()
        self.assertEqual((created, updated, removed), (0, 1, 1))
        self.assertEqual(stored.link, "https://example.com/minutes.pdf")
        self.assertEqual(stored.stance, -1)

    def test_upsert_deduplicates_articles_without_links_by_title_and_date(self):
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)
        article = {
            "currency": "JPY",
            "title": "Monetary policy meeting minutes",
            "date": "Wed, 24 Dec 2026 10:00:00 GMT",
            "summary": "Meeting minutes published",
        }
        duplicate = {
            **article,
            "date": "2026-12-24T10:00:00Z",
        }

        with Session(engine) as session:
            created, updated, removed = upsert_central_bank_news(session, [article, duplicate])
            stored = session.exec(select(CentralBankNews)).all()
        engine.dispose()

        self.assertEqual((created, updated, removed), (1, 1, 0))
        self.assertEqual(len(stored), 1)

    def test_upsert_backfills_existing_rows_when_there_are_no_new_items(self):
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)

        with Session(engine) as session:
            session.add(
                CentralBankNews(
                    currency="EUR",
                    title="ECB monetary policy outlook",
                    summary="",
                    text="",
                )
            )
            session.commit()

            created, updated, removed = upsert_central_bank_news(session, [])
            stored = session.exec(select(CentralBankNews)).one()
        engine.dispose()

        self.assertEqual(created, 0)
        self.assertEqual(updated, 1)
        self.assertEqual(removed, 0)
        self.assertIn("Central-bank focus:", stored.summary)
        self.assertIn("economic outlook and growth", stored.summary)


if __name__ == "__main__":
    unittest.main()
