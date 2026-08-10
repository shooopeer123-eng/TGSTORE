from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import admin_refund_keyboard
from app.bot.states import RefundForm
from app.core.models import OrderStatus
from app.core.services import order_service, refund_service
from app.core.services.analytics_service import log_event
from app.core.services.notify import notify_admins

router = Router(name="refund")


@router.callback_query(F.data.startswith("refund:start:"))
async def cb_refund_start(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.split(":")[2])
    await state.update_data(order_id=order_id)
    await state.set_state(RefundForm.waiting_reason)
    await callback.message.answer("Опишите причину возврата одним сообщением:")
    await callback.answer()


@router.message(RefundForm.waiting_reason)
async def on_refund_reason(message: Message, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    order_id = data["order_id"]
    await state.clear()

    order = await order_service.get_order(session, order_id)
    if order is None or order.status not in (OrderStatus.PAID, OrderStatus.DELIVERED):
        await message.answer("Возврат для этого заказа сейчас недоступен.")
        return

    refund = await refund_service.request_refund(session, order, reason=message.text or "(без описания)")
    await log_event(session, "refund_requested", telegram_id=message.from_user.id, payload={"order_id": order_id})
    await message.answer("Заявка на возврат отправлена, мы свяжемся с вами в ближайшее время.")
    await notify_admins(
        f"↩️ Запрос на возврат по заказу #{order.id}\nПричина: {refund.reason}\n"
        f"Покупатель: @{order.customer.username or order.customer.telegram_id}",
        reply_markup=admin_refund_keyboard(refund.id),
    )
