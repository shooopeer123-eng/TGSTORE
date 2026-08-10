import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class DeliveryType(str, enum.Enum):
    MANUAL = "manual"
    AUTO_API = "auto_api"


class Supplier(Base):
    """A single supplier row for MVP (TZ §24-27).

    Failover / multi-supplier routing (SupplierService with adapters A/B/C)
    is explicitly V2 — do not build an abstraction here until a second
    supplier actually exists.
    """

    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    delivery_type: Mapped[DeliveryType] = mapped_column(
        Enum(DeliveryType, name="delivery_type"), default=DeliveryType.MANUAL, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
