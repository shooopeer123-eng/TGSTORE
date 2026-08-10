import enum
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Enum, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class CustomerSource(str, enum.Enum):
    PLAYEROK = "playerok"
    CHANNEL = "channel"
    REFERRAL = "referral"
    OTHER = "other"


class Customer(Base):
    """Telegram user who interacted with the bot.

    Full segmentation/LTV fields belong to V2 (TZ §32-37) — this table only
    carries what MVP order flow and antifraud actually need.
    """

    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source: Mapped[CustomerSource] = mapped_column(
        Enum(CustomerSource, name="customer_source"), default=CustomerSource.CHANNEL, nullable=False
    )
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    orders: Mapped[list["Order"]] = relationship(back_populates="customer")  # noqa: F821
