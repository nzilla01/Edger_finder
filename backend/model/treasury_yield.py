from datetime import date

from sqlmodel import Field, SQLModel


class TreasuryYield(SQLModel, table=True):
    __tablename__ = "treasury_yield"

    series_id: str = Field(primary_key=True)
    observation_date: date = Field(primary_key=True)
    value: float
