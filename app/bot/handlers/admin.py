from datetime import datetime, time, timezone

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.bot.filters import IsAdmin
from app.bot.keyboards import admin_review_keyboard, review_rating_keyboard
from app.core.models import Order, OrderStatus, RefundRequest, Review
from app.core.services import order_service, refund_service, review_service
from app.core.services.analytics_service import log_event

router = Router(name="admin")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.callback_query(F.data.startswith("adm:done:"))
async def cb_admin_done(callback: CallbackQuery, session: AsyncSession) -> None:
    order_id = int(callback.data.split(":")[2])
    order = await order_service.get_order(session, order_id)
    if order is None or order.status != OrderStatus.PAID:
        await callback.answer("Заказ не в статусе оплаты", show_alert=True)
        return

    await order_service.mark_delivered(session, order)
    await log_event(session, "order_delivered", telegram_id=order.customer.telegram_id, payload={"order_id": order.id})

    await callback.bot.send_message(
        order.customer.telegram_id,
        f"✅ Ваш заказ #{order.id} выполнен! Спасибо за покупку.\nОцените, пожалуйста, покупку:",
        reply_markup=review_rating_keyboard(order.id),
    )
    await callback.message.edit_text(callback.message.text + "\n\n✅ Отмечено как выполнено")
    await callback.answer()


@router.callback_query(F.data.startswith("adm:refund:"))
async def cb_admin_refund(callback: CallbackQuery, session: AsyncSession) -> None:
    order_id = int(callback.data.split(":")[2])
    order = await order_service.get_order(session, order_id)
    if order is None or order.status not in (OrderStatus.PAID, OrderStatus.DELIVERED):
        await callback.answer("Возврат для этого заказа недоступен", show_alert=True)
        return

    refund = await refund_service.request_refund(session, order, reason="Инициировано оператором")
    order = await order_service.get_order(session, order_id)
    await refund_service.resolve_refund(session, refund, order, approved=True, admin_comment="Возврат оператором")
    await log_event(session, "order_refunded", telegram_id=order.customer.telegram_id, payload={"order_id": order.id})

    await callback.bot.send_message(order.customer.telegram_id, f"💸 По заказу #{order.id} оформлен возврат.")
    await callback.message.edit_text(callback.message.text + "\n\n💸 Оформлен возврат")
    await callback.answer()


@router.callback_query(F.data.startswith("adm:refund_ok:"))
async def cb_admin_refund_ok(callback: CallbackQuery, session: AsyncSession) -> None:
    await _resolve_customer_refund(callback, session, approved=True)


@router.callback_query(F.data.startswith("adm:refund_no:"))
async def cb_admin_refund_no(callback: CallbackQuery, session: AsyncSession) -> None:
    await _resolve_customer_refund(callback, session, approved=False)


async def _resolve_customer_refund(callback: CallbackQuery, session: AsyncSession, approved: bool) -> None:
    refund_id = int(callback.data.split(":")[2])
    refund = await session.scalar(select(RefundRequest).where(RefundRequest.id == refund_id))
    if refund is None:
        await callback.answer("Заявка не найдена", show_alert=True)
        return
    order = await order_service.get_order(session, refund.order_id)
    await refund_service.resolve_refund(session, refund, order, approved=approved)
    await log_event(
        session,
        "refund_resolved",
        telegram_id=order.customer.telegram_id,
        payload={"order_id": order.id, "approved": approved},
    )

    text = (
        f"💸 Ваш возврат по заказу #{order.id} одобрен."
        if approved
        else f"❌ Ваш возврат по заказу #{order.id} отклонён."
    )
    await callback.bot.send_message(order.customer.telegram_id, text)
    suffix = "\n\n✅ Возврат одобрен" if approved else "\n\n❌ Возврат отклонён"
    await callback.message.edit_text(callback.message.text + suffix)
    await callback.answer()


@router.message(Command("reviews"))
async def cmd_pending_reviews(message: Message, session: AsyncSession) -> None:
    reviews = await review_service.list_pending_reviews(session)
    if not reviews:
        await message.answer("Нет отзывов на модерации.")
        return
    for review in reviews:
        stars = "⭐" * review.rating
        text = f"Отзыв #{review.id}: {stars}\n{review.text or '(без текста)'}"
        await message.answer(text, reply_markup=admin_review_keyboard(review.id))


@router.callback_query(F.data.startswith("adm:rev_pub:"))
async def cb_review_publish(callback: CallbackQuery, session: AsyncSession) -> None:
    await _moderate_review(callback, session, publish=True)


@router.callback_query(F.data.startswith("adm:rev_hide:"))
async def cb_review_hide(callback: CallbackQuery, session: AsyncSession) -> None:
    await _moderate_review(callback, session, publish=False)


async def _moderate_review(callback: CallbackQuery, session: AsyncSession, publish: bool) -> None:
    review_id = int(callback.data.split(":")[2])
    review = await session.scalar(select(Review).where(Review.id == review_id))
    if review is None:
        await callback.answer("Отзыв не найден", show_alert=True)
        return
    await review_service.moderate_review(session, review, publish=publish)
    suffix = "\n\n✅ Опубликован" if publish else "\n\n🚫 Скрыт"
    await callback.message.edit_text(callback.message.text + suffix)
    await callback.answer()


@router.message(Command("stats"))
async def cmd_stats(message: Message, session: AsyncSession) -> None:
    """Quick today's numbers straight from the bot, mirrors the web dashboard (TZ §52-58)."""
    today_start = datetime.combine(datetime.now(timezone.utc).date(), time.min, tzinfo=timezone.utc)
    orders = await session.scalars(
        select(Order)
        .where(Order.status != OrderStatus.CANCELLED, Order.created_at >= today_start)
        .options(selectinload(Order.items))
    )
    orders = list(orders)
    paid_orders = [o for o in orders if o.status in (OrderStatus.PAID, OrderStatus.DELIVERED, OrderStatus.REFUNDED)]
    revenue = sum(o.revenue for o in paid_orders)
    profit = sum(o.profit for o in paid_orders)
    await message.answer(
        f"📊 Сегодня:\nЗаказов: {len(orders)}\nОплачено: {len(paid_orders)}\n"
        f"Оборот: {revenue:.0f}₽\nПрибыль: {profit:.0f}₽"
    )
