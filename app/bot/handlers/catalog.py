from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.bot.keyboards import catalog_keyboard, product_card_keyboard
from app.core.models import Product
from app.core.services.analytics_service import log_event

router = Router(name="catalog")


async def _active_products(session: AsyncSession) -> list[Product]:
    result = await session.scalars(
        select(Product)
        .where(Product.is_active.is_(True))
        .options(selectinload(Product.variants))
        .order_by(Product.sort_order, Product.id)
    )
    return list(result)


async def _send_catalog(target_message: Message, session: AsyncSession, telegram_id: int) -> None:
    products = await _active_products(session)
    if not products:
        await target_message.answer("Каталог временно пуст, загляните чуть позже.")
        return
    await log_event(session, "catalog_view", telegram_id=telegram_id)
    await target_message.answer("🛍 Выберите товар:", reply_markup=catalog_keyboard(products))


@router.message(Command("catalog"))
async def cmd_catalog(message: Message, session: AsyncSession) -> None:
    await _send_catalog(message, session, message.from_user.id)


@router.callback_query(F.data == "cat:back")
async def cb_catalog_back(callback: CallbackQuery, session: AsyncSession) -> None:
    await _send_catalog(callback.message, session, callback.from_user.id)
    await callback.answer()


@router.callback_query(F.data.startswith("cat:product:"))
async def cb_product_card(callback: CallbackQuery, session: AsyncSession) -> None:
    product_id = int(callback.data.split(":")[2])
    product = await session.scalar(
        select(Product).where(Product.id == product_id).options(selectinload(Product.variants))
    )
    if product is None or not product.is_active:
        await callback.answer("Товар недоступен", show_alert=True)
        return

    active_variants = [v for v in product.variants if v.is_active]
    text = f"<b>{product.title}</b>\n\n{product.description or ''}".strip()
    await log_event(session, "product_view", telegram_id=callback.from_user.id, payload={"product_id": product_id})
    await callback.message.answer(text, reply_markup=product_card_keyboard(active_variants))
    await callback.answer()
