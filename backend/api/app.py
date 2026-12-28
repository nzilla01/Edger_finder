import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict
from sqlmodel import Session, select

try:
    from ..data import db
    from ..data.indicator_config import approved_indicator_category
    from ..model.cbdata import CentralBankNews
    from ..model.data import Indicator, IndicatorRevision
    from ..model.treasury_yield import TreasuryYield, TreasuryYieldRevision
except ImportError:
    from data import db
    from data.indicator_config import approved_indicator_category
    from model.cbdata import CentralBankNews
    from model.data import Indicator, IndicatorRevision
    from model.treasury_yield import TreasuryYield, TreasuryYieldRevision


def _to_camel_case(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(part.capitalize() for part in rest)


class IndicatorResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=_to_camel_case,
        populate_by_name=True,
    )

    id: int
    name: str
    category: str
    currency: str
    period: str
    country: str | None
    measurement_period: str | None
    release_date: str | None
    release_timestamp: str | None
    frequency: str | None
    actual_value: float | None
    forecast_value: float | None
    previous_value: float | None
    revised_previous_value: float | None
    unit: str
    source: str | None
    source_url: str | None
    seasonally_adjusted: bool | None
    annualized: bool | None
    retrieved_at: str | None
    revision_status: str | None
    is_approved: bool


class IndicatorRevisionResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=_to_camel_case,
        populate_by_name=True,
    )

    id: int
    indicator_id: int
    recorded_at: str
    actual_value: float | None
    forecast_value: float | None
    previous_value: float | None
    revised_previous_value: float | None
    source: str | None
    revision_status: str


class CentralBankNewsResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=_to_camel_case,
        populate_by_name=True,
    )

    id: int
    currency: str
    title: str
    published_at: str
    link: str | None
    summary: str
    stance: int | None


class TreasuryYieldResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=_to_camel_case,
        populate_by_name=True,
    )

    series_id: str
    observation_date: date
    value: float
    source: str | None
    source_url: str | None
    retrieved_at: str | None


class TreasuryYieldRevisionResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=_to_camel_case,
        populate_by_name=True,
    )

    id: int
    series_id: str
    observation_date: date
    value: float
    recorded_at: str
    source: str | None


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    db.create_db_and_tables()
    yield


app = FastAPI(
    title="Edge Finder API",
    description="Read-only API for stored economic events, central-bank news, and Treasury yields.",
    version="1.0.0",
    lifespan=lifespan,
)

allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://localhost:5000,https://localhost:5001,https://nzilla-edger-finder.onrender.com",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["health"])
def health(session: Session = Depends(db.get_session)) -> dict[str, str]:
    session.exec(select(1)).one()
    return {"status": "ok"}


@app.get("/api/events", response_model=list[IndicatorResponse], tags=["market data"])
def list_events(
    limit: Annotated[int, Query(ge=1, le=5000)] = 100,
    currency: str | None = None,
    category: str | None = None,
    session: Session = Depends(db.get_session),
) -> list[Indicator]:
    statement = select(Indicator)
    if currency and currency.strip():
        statement = statement.where(Indicator.currency == currency.strip().upper())

    rows = list(
        session.exec(
            statement.order_by(Indicator.period.desc(), Indicator.name)
        ).all()
    )
    approved_rows = []
    for row in rows:
        approved_category = approved_indicator_category(row.currency, row.name)
        if approved_category is None:
            continue
        if category and category.strip() and approved_category != category.strip():
            continue
        row.category = approved_category
        row.is_approved = True
        approved_rows.append(row)
    return approved_rows[:limit]


@app.get(
    "/api/event-revisions/{indicator_id}",
    response_model=list[IndicatorRevisionResponse],
    tags=["market data"],
)
def list_event_revisions(
    indicator_id: int,
    limit: Annotated[int, Query(ge=1, le=5000)] = 100,
    session: Session = Depends(db.get_session),
) -> list[IndicatorRevision]:
    return list(
        session.exec(
            select(IndicatorRevision)
            .where(IndicatorRevision.indicator_id == indicator_id)
            .order_by(IndicatorRevision.recorded_at.desc())
            .limit(limit)
        ).all()
    )


@app.get("/api/news", response_model=list[CentralBankNewsResponse], tags=["market data"])
def list_news(
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    currency: str | None = None,
    session: Session = Depends(db.get_session),
) -> list[CentralBankNews]:
    statement = select(CentralBankNews)
    if currency and currency.strip():
        statement = statement.where(
            CentralBankNews.currency == currency.strip().upper()
        )

    return list(
        session.exec(
            statement.order_by(CentralBankNews.published_at.desc()).limit(limit)
        ).all()
    )


@app.get("/api/yields", response_model=list[TreasuryYieldResponse], tags=["market data"])
def list_yields(
    limit: Annotated[int, Query(ge=1, le=2000)] = 2000,
    before: date | None = None,
    series_id: Literal["DGS2", "DGS10", "DFII10"] | None = None,
    session: Session = Depends(db.get_session),
) -> list[TreasuryYield]:
    statement = select(TreasuryYield)
    if before is not None:
        statement = statement.where(TreasuryYield.observation_date < before)
    if series_id is not None:
        statement = statement.where(TreasuryYield.series_id == series_id)

    return list(
        session.exec(
            statement.order_by(
                TreasuryYield.observation_date.desc(),
                TreasuryYield.series_id,
            ).limit(limit)
        ).all()
    )


@app.get(
    "/api/yield-revisions/{series_id}/{observation_date}",
    response_model=list[TreasuryYieldRevisionResponse],
    tags=["market data"],
)
def list_yield_revisions(
    series_id: Literal["DGS2", "DGS10", "DFII10"],
    observation_date: date,
    limit: Annotated[int, Query(ge=1, le=5000)] = 100,
    session: Session = Depends(db.get_session),
) -> list[TreasuryYieldRevision]:
    return list(
        session.exec(
            select(TreasuryYieldRevision)
            .where(TreasuryYieldRevision.series_id == series_id)
            .where(TreasuryYieldRevision.observation_date == observation_date)
            .order_by(TreasuryYieldRevision.recorded_at.desc())
            .limit(limit)
        ).all()
    )
