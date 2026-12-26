from sqlmodel import SQLModel, Field
from sqlalchemy import UniqueConstraint


class Indicator(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    category: str = Field(index=True)
    currency: str
    period: str
    actual_value: float | None = None
    forecast_value: float | None = None
    previous_value: float | None = None
    unit: str

    __table_args__ = (UniqueConstraint("name", "currency", "period"),)

