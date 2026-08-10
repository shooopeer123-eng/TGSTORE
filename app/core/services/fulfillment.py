"""Shared "payment confirmed" path, used by both the bot's manual check
button and the YooKassa webhook so there is exactly one place that marks an
order paid and notifies the operator (TZ §19-23, §28-29).
"""

from app.bot.keyboards import admin_order_keyboard
from app.core.db import async_session_factory
from app.core.models import Order
from app.core.services import order_service, payment_service
from app.core.services.analytics_service import log_event
from app.core.services.notify import notify_admins


async def confirm_and_notify(provider_payment_id: str) -> Order | None:
    async with async_session_factory() as session:
        order = await payment_service.confirm_payment_by_provider_id(session, provider_payment_id)
        if order is None:
            return None

        await order_service.mark_paid(session, order)
        order = await order_service.get_order(session, order.id)
        await log_event(session, "order_paid", telegram_id=order.customer.telegram_id, payload={"order_id": order.id})

        await notify_admins(
            f"💰 Оплачен заказ #{order.id}\n{order.items[0].title_snapshot}\n"
            f"Сумма: {order.revenue:.0f}₽ | Себестоимость: {order.cost:.0f}₽ | Прибыль: {order.profit:.0f}₽\n"
            f"Покупатель: @{order.customer.username or order.customer.telegram_id}",
            reply_markup=admin_order_keyboard(order.id),
        )
        return order
