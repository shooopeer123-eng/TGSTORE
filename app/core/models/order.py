import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class OrderStatus(str, enum.Enum):
    AWAITING_PAYMENT = "awaiting_payment"
    PAID = "paid"
    DELIVERED = "delivered"
    REFUND_REQUESTED = "refund_requested"
    REFUNDED = "refunded"
    CANCELLED = "cancelled"


class OrderSource(str, enum.Enum):
    PLAYEROK = "playerok"
    CHANNEL = "channel"
    REFERRAL = "referral"
    OTHER = "other"


class Order(Base):
    """Order lifecycle kept to the states MVP actually uses (TZ §19-23).

    Full status-machine engine with transition guards is not built here —
    the service layer enforces the (small) set of valid transitions.
    """

    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[OrderStatus] = mapped_column(
        Enum(OrderStatus, name="order_status"), default=OrderStatus.AWAITING_PAYMENT, nullable=False
    )
    source: Mapped[OrderSource] = mapped_column(
        Enum(OrderSource, name="order_source"), default=OrderSource.CHANNEL, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    customer: Mapped["Customer"] = relationship(back_populates="orders")  # noqa: F821
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    payments: Mapped[list["Payment"]] = relationship(back_populates="order", cascade="all, delete-orphan")  # noqa: F821

    @property
    def revenue(self) -> float:
        return sum(float(i.price) * i.quantity for i in self.items)

    @property
    def cost(self) -> float:
        return sum(float(i.cost) * i.quantity for i in self.items)

    @property
    def profit(self) -> float:
        return self.revenue - self.cost


class OrderItem(Base):
    """Snapshot of price/cost at order time — required for profit reporting
    to stay correct even if the product's price changes later (TZ §17-18).
    """

    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False)
    title_snapshot: Mapped[str] = mapped_column(nullable=False)
    quantity: Mapped[int] = mapped_column(default=1, nullable=False)
    price: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    cost: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")
    variant: Mapped["ProductVariant"] = relationship()  # noqa: F821
