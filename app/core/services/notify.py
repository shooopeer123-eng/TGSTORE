"""Admin notifications: new order, errors, refund requests (TZ §28-29, §59-61).

Kept as a thin wrapper around the aiogram Bot instance so both the bot
process and the FastAPI process (which handles the payment webhook) can
push a Telegram message to the operator without depending on each other.
"""

import logging

from aiogram import Bot

from app.core.config import get_settings

logger = logging.getLogger("digitalhub.notify")

_bot: Bot | None = None


def get_notify_bot() -> Bot:
    global _bot
    if _bot is None:
        _bot = Bot(token=get_settings().bot_token)
    return _bot


async def notify_admins(text: str, reply_markup=None) -> None:
    settings = get_settings()
    bot = get_notify_bot()
    for admin_id in settings.admin_ids:
        try:
            await bot.send_message(admin_id, text, reply_markup=reply_markup)
        except Exception:
            logger.exception("Failed to notify admin %s", admin_id)


async def notify_error(context: str, error: Exception) -> None:
    """Best-effort error notification. Never raises — this runs inside
    exception handlers and must not itself crash the caller.
    """
    try:
        await notify_admins(f"⚠️ Ошибка [{context}]: {error!r}")
    except Exception:
        logger.exception("Failed to send error notification")
