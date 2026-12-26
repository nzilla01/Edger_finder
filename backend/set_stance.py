import argparse

from sqlmodel import Session

from data import db
from model.cbdata import CentralBankNews


def set_stance(article_id: int, stance: int) -> None:
    if not isinstance(stance, int) or isinstance(stance, bool) or stance not in range(-2, 3):
        raise ValueError("stance must be an integer from -2 to 2")

    with Session(db.engine) as session:
        article = session.get(CentralBankNews, article_id)
        if article is None:
            raise LookupError(f"central-bank news article {article_id} was not found")
        article.stance = stance
        session.add(article)
        session.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description="Rate a central-bank statement's policy stance.")
    parser.add_argument("article_id", type=int)
    parser.add_argument("stance", type=int, choices=range(-2, 3))
    args = parser.parse_args()

    try:
        set_stance(args.article_id, args.stance)
    except LookupError as exc:
        parser.error(str(exc))

    print(f"Set article {args.article_id} stance to {args.stance}.")


if __name__ == "__main__":
    main()
