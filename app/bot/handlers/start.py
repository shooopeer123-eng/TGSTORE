from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.services.analytics_service import log_event
from app.core.services.customer_service import get_or_create_customer

router = Router(name="start")

WELCOME_TEXT = (
    "👋 Добро пожаловать в <b>Digital Services & Subscriptions</b>!\n\n"
    "Мы помогаем получить доступ к AI-сервисам, которые сложно приобрести из РФ: "
    "Claude, ChatGPT, Suno, Krea, Midjourney и другие.\n\n"
    "⭐ 2000+ отзывов на Playerok: см. закреплённое сообщение в канале.\n\n"
    "Нажмите /catalog, чтобы посмотреть каталог."
)


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession) -> None:
    await get_or_create_customer(
        session,
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        full_name=message.from_user.full_name,
    )
    await log_event(session, "bot_start", telegram_id=message.from_user.id)
    await message.answer(WELCOME_TEXT)
