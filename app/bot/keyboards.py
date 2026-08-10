from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.core.models import Product, ProductVariant


def catalog_keyboard(products: list[Product]) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=p.title, callback_data=f"cat:product:{p.id}")] for p in products]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def product_card_keyboard(variants: list[ProductVariant]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"{v.name} — {v.price:.0f}₽", callback_data=f"buy:{v.id}")] for v in variants
    ]
    rows.append([InlineKeyboardButton(text="⬅️ К каталогу", callback_data="cat:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def pay_keyboard(confirmation_url: str, order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💳 Оплатить", url=confirmation_url)],
            [InlineKeyboardButton(text="✅ Я оплатил(а)", callback_data=f"order:check:{order_id}")],
        ]
    )


def order_status_keyboard(order_id: int, can_refund: bool) -> InlineKeyboardMarkup:
    rows = []
    if can_refund:
        rows.append([InlineKeyboardButton(text="↩️ Запросить возврат", callback_data=f"refund:start:{order_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_order_keyboard(order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Выполнено", callback_data=f"adm:done:{order_id}"),
                InlineKeyboardButton(text="↩️ Возврат", callback_data=f"adm:refund:{order_id}"),
            ]
        ]
    )


def admin_refund_keyboard(refund_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Одобрить", callback_data=f"adm:refund_ok:{refund_id}"),
                InlineKeyboardButton(text="❌ Отклонить", callback_data=f"adm:refund_no:{refund_id}"),
            ]
        ]
    )


def review_rating_keyboard(order_id: int) -> InlineKeyboardMarkup:
    stars = [InlineKeyboardButton(text="⭐" * n, callback_data=f"rev:{order_id}:{n}") for n in range(1, 6)]
    return InlineKeyboardMarkup(inline_keyboard=[stars])


def admin_review_keyboard(review_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Опубликовать", callback_data=f"adm:rev_pub:{review_id}"),
                InlineKeyboardButton(text="🚫 Скрыть", callback_data=f"adm:rev_hide:{review_id}"),
            ]
        ]
    )
