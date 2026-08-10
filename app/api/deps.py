import secrets

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.ratelimit import RateLimiter
from app.core.config import get_settings
from app.core.db import async_session_factory

_basic_auth = HTTPBasic()

# Brute-force guard on the single admin login (TZ §62-64: rate limiting is
# baseline hygiene). Keyed by client IP, independent of the webhook limiter.
_login_limiter = RateLimiter(max_requests=20, window_seconds=300)


async def get_session() -> AsyncSession:
    async with async_session_factory() as session:
        yield session


def require_admin(request: Request, credentials: HTTPBasicCredentials = Depends(_basic_auth)) -> str:
    """Single-operator HTTP Basic Auth (TZ §52-58: one role on MVP, no RBAC)."""
    client_ip = request.client.host if request.client else "unknown"
    _login_limiter.check(client_ip)

    settings = get_settings()
    correct_username = secrets.compare_digest(credentials.username, settings.admin_username)
    correct_password = secrets.compare_digest(credentials.password, settings.admin_password)
    if not (correct_username and correct_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username
