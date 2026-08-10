from aiogram.filters import Filter
from aiogram.types import CallbackQuery, Message

from app.core.config import get_settings


class IsAdmin(Filter):
    async def __call__(self, event: Message | CallbackQuery) -> bool:
        return event.from_user.id in get_settings().admin_ids
