from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Order, Payment, PaymentStatus
from app.core.payments import yookassa
from app.core.services import order_service


async def create_payment_for_order(session: AsyncSession, order: Order) -> tuple[Payment, str]:
    """Create a YooKassa payment for an order and return (Payment, confirmation_url)."""
    amount = order.revenue
    description = "; ".join(item.title_snapshot for item in order.items)[:128]
    data = await yookassa.create_payment(amount, "RUB", description, order.id)

    payment = Payment(
        order_id=order.id,
        provider="yookassa",
        provider_payment_id=data["id"],
        idempotency_key=data["_idempotency_key"],
        status=PaymentStatus.PENDING,
        amount=amount,
        currency="RUB",
        raw_payload=data,
    )
    session.add(payment)
    await session.commit()
    await session.refresh(payment)

    confirmation_url = data["confirmation"]["confirmation_url"]
    return payment, confirmation_url


async def confirm_payment_by_provider_id(session: AsyncSession, provider_payment_id: str) -> Order | None:
    """Re-verify a payment against the YooKassa API and mark it succeeded.

    Called from the webhook handler. Never trusts the webhook body's
    status field — always re-fetches from YooKassa with our own
    credentials first (see payments/yookassa.get_payment docstring).
    Returns the Order if this call is what confirmed it, else None
    (already confirmed / not yet succeeded) so the caller can decide
    whether to run delivery notifications.
    """
    remote = await yookassa.get_payment(provider_payment_id)
    if remote.get("status") != "succeeded":
        return None

    payment = await session.scalar(select(Payment).where(Payment.provider_payment_id == provider_payment_id))
    if payment is None:
        return None
    if payment.status == PaymentStatus.SUCCEEDED:
        return None  # already processed — idempotent no-op

    payment.status = PaymentStatus.SUCCEEDED
    payment.raw_payload = remote
    payment.confirmed_at = datetime.now(timezone.utc)
    await session.commit()

    return await order_service.get_order(session, payment.order_id)
