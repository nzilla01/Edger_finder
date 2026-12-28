from sqlmodel import SQLModel, Field
from sqlalchemy import UniqueConstraint


class Indicator(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    country: str | None = None
    name: str
    category: str = Field(index=True)
    currency: str
    period: str
    measurement_period: str | None = None
    release_date: str | None = None
    release_timestamp: str | None = None
    frequency: str | None = None
    actual_value: float | None = None
    forecast_value: float | None = None
    previous_value: float | None = None
    revised_previous_value: float | None = None
    unit: str
    source: str | None = None
    source_url: str | None = None
    seasonally_adjusted: bool | None = None
    annualized: bool | None = None
    retrieved_at: str | None = None
    revision_status: str | None = None
    is_approved: bool = Field(default=True, index=True)

    __table_args__ = (UniqueConstraint("name", "currency", "period"),)


class IndicatorRevision(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    indicator_id: int = Field(index=True)
    recorded_at: str
    actual_value: float | None = None
    forecast_value: float | None = None
    previous_value: float | None = None
    revised_previous_value: float | None = None
    source: str | None = None
    revision_status: str = "superseded"

