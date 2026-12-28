from datetime import date

from sqlmodel import Field, SQLModel


class TreasuryYield(SQLModel, table=True):
    __tablename__ = "treasury_yield"

    series_id: str = Field(primary_key=True)
    observation_date: date = Field(primary_key=True)
    value: float
    source: str | None = None
    source_url: str | None = None
    retrieved_at: str | None = None


class TreasuryYieldRevision(SQLModel, table=True):
    __tablename__ = "treasury_yield_revision"

    id: int | None = Field(default=None, primary_key=True)
    series_id: str
    observation_date: date
    value: float
    recorded_at: str
    source: str | None = None
