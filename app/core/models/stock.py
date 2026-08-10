from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Stock(Base):
    """Simple remaining-quantity counter per variant (TZ §24-27: "простая таблица").

    Not a per-credential pool — MVP delivery is manual, the operator decides
    what to send. This just prevents overselling.
    """

    __tablename__ = "stock"

    id: Mapped[int] = mapped_column(primary_key=True)
    variant_id: Mapped[int] = mapped_column(
        ForeignKey("product_variants.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    quantity: Mapped[int] = mapped_column(default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    variant: Mapped["ProductVariant"] = relationship(back_populates="stock")  # noqa: F821
