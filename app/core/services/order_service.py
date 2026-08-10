from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.models import Customer, Order, OrderItem, OrderSource, OrderStatus, Product, ProductVariant, Stock


class OutOfStock(Exception):
    pass


class RateLimited(Exception):
    pass


async def create_order(
    session: AsyncSession,
    customer: Customer,
    variant: ProductVariant,
    source: OrderSource = OrderSource.CHANNEL,
) -> Order:
    """Create an order for a single variant, snapshotting price/cost (TZ §17-23).

    Stock is only checked, not decremented, here — it is decremented once
    payment is confirmed (see mark_paid) so an abandoned checkout never
    locks up inventory.

    Fetches the product title directly instead of relying on `variant.product`
    being eagerly loaded by the caller — a service function shouldn't depend
    on the caller's query shape.
    """
    stock = await session.scalar(select(Stock).where(Stock.variant_id == variant.id))
    if stock is not None and stock.quantity <= 0:
        raise OutOfStock(f"variant {variant.id} is out of stock")

    product_title = await session.scalar(select(Product.title).where(Product.id == variant.product_id))

    order = Order(customer_id=customer.id, status=OrderStatus.AWAITING_PAYMENT, source=source)
    order.items.append(
        OrderItem(
            variant_id=variant.id,
            title_snapshot=f"{product_title} — {variant.name}",
            quantity=1,
            price=variant.price,
            cost=variant.cost,
        )
    )
    session.add(order)
    await session.commit()
    # plain session.refresh() would expire (not reload) the `items`
    # relationship, and AsyncSession cannot lazy-load it afterward
    # (MissingGreenlet) — re-fetch through the eager-loaded query instead.
    return await get_order(session, order.id)


async def get_order(session: AsyncSession, order_id: int) -> Order | None:
    return await session.scalar(
        select(Order)
        .where(Order.id == order_id)
        .options(selectinload(Order.items), selectinload(Order.customer), selectinload(Order.payments))
    )


async def mark_paid(session: AsyncSession, order: Order) -> None:
    if order.status != OrderStatus.AWAITING_PAYMENT:
        return  # idempotent: already processed by a previous webhook delivery
    order.status = OrderStatus.PAID
    order.paid_at = datetime.now(timezone.utc)
    for item in order.items:
        stock = await session.scalar(select(Stock).where(Stock.variant_id == item.variant_id))
        if stock is not None:
            stock.quantity = max(0, stock.quantity - item.quantity)
    await session.commit()


async def mark_delivered(session: AsyncSession, order: Order) -> None:
    order.status = OrderStatus.DELIVERED
    order.delivered_at = datetime.now(timezone.utc)
    await session.commit()


async def mark_cancelled(session: AsyncSession, order: Order) -> None:
    order.status = OrderStatus.CANCELLED
    await session.commit()
