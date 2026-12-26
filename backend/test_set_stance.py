import unittest
from unittest.mock import patch

from sqlmodel import Session, SQLModel, create_engine

from model.cbdata import CentralBankNews
from set_stance import set_stance


class SetStanceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(self.engine)
        with Session(self.engine) as session:
            article = CentralBankNews(
                currency="USD",
                title="Policy statement",
                published_at="2026-12-24T10:00:00+00:00",
            )
            session.add(article)
            session.commit()
            self.article_id = article.id

    def tearDown(self):
        self.engine.dispose()

    def test_sets_a_valid_stance(self):
        with patch("set_stance.db.engine", self.engine):
            set_stance(self.article_id, 2)

        with Session(self.engine) as session:
            article = session.get(CentralBankNews, self.article_id)
        self.assertEqual(article.stance, 2)

    def test_rejects_non_integer_or_out_of_range_stance(self):
        with self.assertRaises(ValueError):
            set_stance(self.article_id, 3)
        with self.assertRaises(ValueError):
            set_stance(self.article_id, 1.5)

    def test_rejects_missing_article(self):
        with patch("set_stance.db.engine", self.engine):
            with self.assertRaises(LookupError):
                set_stance(999, 0)


if __name__ == "__main__":
    unittest.main()
