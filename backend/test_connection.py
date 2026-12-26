from sqlmodel import Session, select

if __package__ == "backend":
    from .data.db import create_db_and_tables, engine
    from .model.data import Indicator
else:
    from data.db import create_db_and_tables, engine
    from model.data import Indicator

create_db_and_tables()

with Session(engine) as session:
    session.exec(select(Indicator).limit(1)).all()

print("Database connection and Indicator model query succeeded.")