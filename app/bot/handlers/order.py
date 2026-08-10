from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.bot.keyboards import order_status_keyboard, pay_keyboard
from app.core.models import Customer, Order, OrderStatus, ProductVariant
from app.core.services import order_service, payment_service
from app.core.services.analytics_service import log_event
from app.core.services.antifraud import is_rate_limited
from app.core.services.customer_service import get_or_create_customer
from app.core.services.fulfillment import confirm_and_notify
from app.core.services.notify import notify_error

router = Router(name="order")

STATUS_LABELS = {
    OrderStatus.AWAITING_PAYMENT: "⏳ Ожидает оплаты",
    OrderStatus.PAID: "💰 Оплачен, выдаём",
    OrderStatus.DELIVERED: "✅ Выполнен",
    OrderStatus.REFUND_REQUESTED: "↩️ Возврат запрошен",
    OrderStatus.REFUNDED: "💸 Возврат выполнен",
    OrderStatus.CANCELLED: "🚫 Отменён",
}


@router.callback_query(F.data.startswith("buy:"))
async def cb_buy(callback: CallbackQuery, session: AsyncSession) -> None:
    variant_id = int(callback.data.split(":")[1])
    variant = await session.scalar(select(ProductVariant).where(ProductVariant.id == variant_id))
    if variant is None or not variant.is_active:
        await callback.answer("Вариант недоступен", show_alert=True)
        return

    customer = await get_or_create_customer(
        session,
        telegram_id=callback.from_user.id,
        username=callback.from_user.username,
        full_name=callback.from_user.full_name,
    )

    if await is_rate_limited(session, customer.id):
        await callback.answer("Слишком много заказов за последний час. Попробуйте позже.", show_alert=True)
        return

    try:
        order = await order_service.create_order(session, customer, variant)
    except order_service.OutOfStock:
        await callback.answer("Товар временно закончился", show_alert=True)
        return

    await log_event(session, "order_created", telegram_id=callback.from_user.id, payload={"order_id": order.id})

    try:
        payment, confirmation_url = await payment_service.create_payment_for_order(session, order)
    except Exception as exc:  # noqa: BLE001
        await notify_error("create_payment", exc)
        await callback.message.answer("Не удалось создать платёж, мы уже разбираемся. Попробуйте позже.")
        await callback.answer()
        return

    await callback.message.answer(
        f"Заказ #{order.id}: {order.items[0].title_snapshot}\nК оплате: {order.revenue:.0f}₽",
        reply_markup=pay_keyboard(confirmation_url, order.id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("order:check:"))
async def cb_check_payment(callback: CallbackQuery, session: AsyncSession) -> None:
    order_id = int(callback.data.split(":")[2])
    order = await order_service.get_order(session, order_id)
    if order is None:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    if order.status == OrderStatus.AWAITING_PAYMENT and order.payments:
        try:
            confirmed_order = await confirm_and_notify(order.payments[-1].provider_payment_id)
        except Exception as exc:  # noqa: BLE001
            await notify_error("confirm_payment", exc)
            confirmed_order = None
        if confirmed_order:
            order = await order_service.get_order(session, order_id)

    label = STATUS_LABELS.get(order.status, order.status.value)
    can_refund = order.status in (OrderStatus.PAID, OrderStatus.DELIVERED)
    await callback.message.answer(
        f"Заказ #{order.id}: {label}", reply_markup=order_status_keyboard(order.id, can_refund)
    )
    await callback.answer()


@router.message(Command("orders"))
async def cmd_orders(message: Message, session: AsyncSession) -> None:
    customer = await session.scalar(select(Customer).where(Customer.telegram_id == message.from_user.id))
    if customer is None:
        await message.answer("У вас пока нет заказов.")
        return

    orders = await session.scalars(
        select(Order)
        .where(Order.customer_id == customer.id)
        .options(selectinload(Order.items))
        .order_by(Order.created_at.desc())
        .limit(10)
    )
    orders = list(orders)
    if not orders:
        await message.answer("У вас пока нет заказов.")
        return

    for order in orders:
        label = STATUS_LABELS.get(order.status, order.status.value)
        items = ", ".join(i.title_snapshot for i in order.items)
        can_refund = order.status in (OrderStatus.PAID, OrderStatus.DELIVERED)
        await message.answer(
            f"Заказ #{order.id}: {items}\nСтатус: {label}",
            reply_markup=order_status_keyboard(order.id, can_refund),
        )
