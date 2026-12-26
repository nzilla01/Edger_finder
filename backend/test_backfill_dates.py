import unittest
from unittest.mock import patch

from sqlmodel import Session, SQLModel, create_engine, select

import backfill_dates
from model.cbdata import CentralBankNews


class BackfillDateTests(unittest.TestCase):
    def test_backfill_normalizes_existing_rows_and_commits(self):
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)
        with Session(engine) as session:
            session.add_all(
                [
                    CentralBankNews(
                        currency="USD",
                        title="RSS date",
                        published_at="Fri, 18 Dec 2026 10:00:00 GMT",
                    ),
                    CentralBankNews(
                        currency="EUR",
                        title="ISO date",
                        published_at="2026-12-18T12:00:00+02:00",
                    ),
                ]
            )
            session.commit()

        with patch("backfill_dates.db.engine", engine):
            backfill_dates.main()

        with Session(engine) as session:
            rows = session.exec(select(CentralBankNews).order_by(CentralBankNews.currency)).all()
        engine.dispose()

        self.assertEqual(
            [row.published_at for row in rows],
            [
                "2026-12-18T10:00:00+00:00",
                "2026-12-18T10:00:00+00:00",
            ],
        )


if __name__ == "__main__":
    unittest.main()
