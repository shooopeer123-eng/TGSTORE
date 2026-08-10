import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, ErrorEvent

from app.bot.handlers import admin, catalog, order, refund, review, start
from app.bot.middlewares.db import DbSessionMiddleware
from app.core.config import get_settings
from app.core.services.notify import notify_error

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("digitalhub.bot")


async def set_commands(bot: Bot) -> None:
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Начать"),
            BotCommand(command="catalog", description="Каталог товаров"),
            BotCommand(command="orders", description="Мои заказы"),
        ]
    )


async def on_error(event: ErrorEvent) -> None:
    """Catch-all so an unhandled exception in any handler is logged and
    surfaced to the operator instead of silently failing an update
    (TZ §59-61: error notifications are baseline, not optional).
    """
    logger.exception("Unhandled error in update %s", event.update.update_id, exc_info=event.exception)
    await notify_error("bot_update", event.exception)


async def main() -> None:
    settings = get_settings()
    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())

    dp.update.middleware(DbSessionMiddleware())
    dp.errors.register(on_error)

    # admin router first so operator-only commands (/stats, /reviews, adm:* callbacks)
    # are claimed before the generic catalog/order routers see them
    dp.include_router(admin.router)
    dp.include_router(start.router)
    dp.include_router(catalog.router)
    dp.include_router(order.router)
    dp.include_router(refund.router)
    dp.include_router(review.router)

    await set_commands(bot)
    await bot.delete_webhook(drop_pending_updates=True)
    logger.info("Bot starting (polling)")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
