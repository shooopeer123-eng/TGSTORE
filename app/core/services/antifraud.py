from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.models import Order


async def is_rate_limited(session: AsyncSession, customer_id: int) -> bool:
    """Basic per-customer order rate limit (TZ §46).

    Suspicious-activity flags and manual review of large orders are V2 —
    this only stops rapid-fire order creation from a single account.
    """
    settings = get_settings()
    since = datetime.now(timezone.utc) - timedelta(hours=1)
    count = await session.scalar(
        select(func.count(Order.id)).where(Order.customer_id == customer_id, Order.created_at >= since)
    )
    return (count or 0) >= settings.max_orders_per_hour
