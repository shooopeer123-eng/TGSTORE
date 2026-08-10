from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Customer, CustomerSource


async def get_or_create_customer(
    session: AsyncSession,
    telegram_id: int,
    username: str | None,
    full_name: str | None,
    source: CustomerSource = CustomerSource.CHANNEL,
) -> Customer:
    customer = await session.scalar(select(Customer).where(Customer.telegram_id == telegram_id))
    if customer:
        # keep the profile fresh, but never downgrade an already-attributed source
        customer.username = username
        customer.full_name = full_name
        await session.commit()
        return customer

    customer = Customer(telegram_id=telegram_id, username=username, full_name=full_name, source=source)
    session.add(customer)
    await session.commit()
    await session.refresh(customer)
    return customer
