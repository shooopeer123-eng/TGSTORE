from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import AnalyticsEvent


async def log_event(
    session: AsyncSession,
    event_type: str,
    telegram_id: int | None = None,
    payload: dict | None = None,
    *,
    commit: bool = True,
) -> None:
    """Append-only event log (TZ §65-66).

    Called from every meaningful step of the funnel (start, catalog view,
    order created, paid, delivered, refund, review) even though dashboards
    over this data are V2 — the data cannot be backfilled later.
    """
    session.add(AnalyticsEvent(telegram_id=telegram_id, event_type=event_type, payload=payload))
    if commit:
        await session.commit()
