"""Normalize stored central-bank publication dates. Back up the DB before running."""

from sqlmodel import Session, select

from api.central_bank_news import to_iso
from data import db
from model.cbdata import CentralBankNews


def main() -> None:
    updated = 0
    with Session(db.engine) as session:
        for article in session.exec(select(CentralBankNews)).all():
            normalized = to_iso(article.published_at)
            if normalized != article.published_at:
                article.published_at = normalized
                updated += 1
        session.commit()

    print(f"Normalized publication dates for {updated} central-bank news item(s).")


if __name__ == "__main__":
    main()
