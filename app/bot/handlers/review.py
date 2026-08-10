from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.states import ReviewForm
from app.core.models import Customer
from app.core.services import review_service
from app.core.services.analytics_service import log_event

router = Router(name="review")

SKIP_TEXT_KEYBOARD = InlineKeyboardMarkup(
    inline_keyboard=[[InlineKeyboardButton(text="Пропустить", callback_data="review:skip")]]
)


@router.callback_query(F.data.startswith("rev:"))
async def cb_review_rating(callback: CallbackQuery, state: FSMContext) -> None:
    _, order_id, rating = callback.data.split(":")
    await state.update_data(order_id=int(order_id), rating=int(rating))
    await state.set_state(ReviewForm.waiting_text)
    await callback.message.answer(
        "Спасибо! Хотите добавить комментарий к отзыву?", reply_markup=SKIP_TEXT_KEYBOARD
    )
    await callback.answer()


async def _save_review(session: AsyncSession, telegram_id: int, order_id: int, rating: int, text: str | None) -> None:
    customer = await session.scalar(select(Customer).where(Customer.telegram_id == telegram_id))
    if customer is None:
        return
    await review_service.submit_review(session, customer.id, rating, text, order_id)
    await log_event(session, "review_submitted", telegram_id=telegram_id, payload={"order_id": order_id, "rating": rating})


@router.callback_query(F.data == "review:skip")
async def cb_review_skip(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    await state.clear()
    await _save_review(session, callback.from_user.id, data["order_id"], data["rating"], None)
    await callback.message.answer("Спасибо за оценку! Она будет опубликована после проверки.")
    await callback.answer()


@router.message(ReviewForm.waiting_text)
async def on_review_text(message: Message, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    await state.clear()
    await _save_review(session, message.from_user.id, data["order_id"], data["rating"], message.text)
    await message.answer("Спасибо за отзыв! Он будет опубликован после проверки.")
