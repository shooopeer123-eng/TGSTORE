from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Order, OrderStatus, RefundRequest, RefundStatus


async def request_refund(session: AsyncSession, order: Order, reason: str) -> RefundRequest:
    """Log a refund request and flip the order to REFUND_REQUESTED (TZ §31).

    The actual decision (approve/reject) is made by the operator manually;
    a full status-machine Refund Engine is V2.
    """
    refund = RefundRequest(order_id=order.id, customer_id=order.customer_id, reason=reason)
    order.status = OrderStatus.REFUND_REQUESTED
    session.add(refund)
    await session.commit()
    await session.refresh(refund)
    return refund


async def resolve_refund(
    session: AsyncSession, refund: RefundRequest, order: Order, approved: bool, admin_comment: str | None = None
) -> None:
    refund.status = RefundStatus.APPROVED if approved else RefundStatus.REJECTED
    refund.admin_comment = admin_comment
    refund.resolved_at = datetime.now(timezone.utc)
    order.status = OrderStatus.REFUNDED if approved else OrderStatus.DELIVERED
    await session.commit()
