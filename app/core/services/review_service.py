from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Review, ReviewStatus


async def submit_review(
    session: AsyncSession, customer_id: int, rating: int, text: str | None, order_id: int | None = None
) -> Review:
    rating = max(1, min(5, rating))
    review = Review(customer_id=customer_id, order_id=order_id, rating=rating, text=text)
    session.add(review)
    await session.commit()
    await session.refresh(review)
    return review


async def moderate_review(session: AsyncSession, review: Review, publish: bool) -> None:
    review.status = ReviewStatus.PUBLISHED if publish else ReviewStatus.HIDDEN
    await session.commit()


async def list_pending_reviews(session: AsyncSession) -> list[Review]:
    result = await session.scalars(select(Review).where(Review.status == ReviewStatus.PENDING))
    return list(result)
