from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class CentralBankNews(SQLModel, table=True):
    __tablename__ = "centralbanknews"

    id: int | None = Field(default=None, primary_key=True)
    currency: str = Field(index=True)
    title: str
    published_at: str = Field(default="", index=True)
    link: str | None = Field(default=None)
    summary: str = Field(default="")
    text: str = Field(default="")
    stance: int | None = Field(default=None)

    __table_args__ = (
        UniqueConstraint("currency", "link", name="uq_central_bank_news_currency_link"),
    )