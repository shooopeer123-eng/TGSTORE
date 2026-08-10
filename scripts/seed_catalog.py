"""Seed the starting showcase (TZ §75): AI subscriptions only, no Gaming/Digital
categories on day one. Prices/costs are placeholders — edit real numbers in
the admin panel (/admin/products) before going live; see TZ §0.3 on real
unit economics.

Idempotent: skips any SKU that already exists, so it's safe to re-run.

Usage:
    python -m scripts.seed_catalog
"""

import asyncio

from sqlalchemy import select

from app.core.db import async_session_factory
from app.core.models import Product, ProductVariant, Stock

STARTING_SHOWCASE = [
    {"sku": "claude-1m", "title": "Claude Pro", "variant": "1 месяц", "price": 1490, "cost": 1100},
    {"sku": "chatgpt-plus-1m", "title": "ChatGPT Plus", "variant": "1 месяц", "price": 1490, "cost": 1100},
    {"sku": "suno-pro-1m", "title": "Suno AI Pro", "variant": "1 месяц", "price": 999, "cost": 720},
    {"sku": "krea-1m", "title": "Krea AI", "variant": "1 месяц", "price": 1290, "cost": 950},
    {"sku": "midjourney-1m", "title": "Midjourney", "variant": "1 месяц", "price": 1990, "cost": 1500},
]


async def main() -> None:
    async with async_session_factory() as session:
        for i, item in enumerate(STARTING_SHOWCASE):
            existing = await session.scalar(select(Product).where(Product.sku == item["sku"]))
            if existing:
                print(f"skip (exists): {item['sku']}")
                continue

            product = Product(sku=item["sku"], title=item["title"], category="ai", sort_order=i)
            session.add(product)
            await session.flush()

            variant = ProductVariant(
                product_id=product.id, name=item["variant"], price=item["price"], cost=item["cost"]
            )
            session.add(variant)
            await session.flush()

            session.add(Stock(variant_id=variant.id, quantity=0))
            print(f"created: {item['sku']} ({item['title']})")

        await session.commit()
    print("Done. Set real prices/costs and stock quantities in /admin/products.")


if __name__ == "__main__":
    asyncio.run(main())
