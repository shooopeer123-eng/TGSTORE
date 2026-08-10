"""Direct YooKassa REST client.

Intentionally NOT behind a PaymentProvider interface (TZ §19-23): the spec
is explicit about not building a multi-provider abstraction until a second
payment method actually exists. If/when that happens, this module becomes
one adapter behind that interface — don't pre-build the interface now.

API docs: https://yookassa.ru/developers/api
"""

import uuid

import httpx

from app.core.config import get_settings

API_BASE = "https://api.yookassa.ru/v3"


def _auth() -> tuple[str, str]:
    settings = get_settings()
    return settings.yookassa_shop_id, settings.yookassa_secret_key


async def create_payment(amount: float, currency: str, description: str, order_id: int) -> dict:
    """Create a YooKassa payment and return the raw API response.

    The Idempotence-Key is derived from the order id so a retried request
    (e.g. bot restart before the response was saved) never double-charges.
    """
    settings = get_settings()
    idempotency_key = str(uuid.uuid5(uuid.NAMESPACE_URL, f"digitalhub-order-{order_id}"))
    payload = {
        "amount": {"value": f"{amount:.2f}", "currency": currency},
        "capture": True,
        "confirmation": {"type": "redirect", "return_url": settings.yookassa_return_url},
        "description": description,
        "metadata": {"order_id": str(order_id)},
    }
    async with httpx.AsyncClient(base_url=API_BASE, auth=_auth(), timeout=15) as client:
        response = await client.post(
            "/payments", json=payload, headers={"Idempotence-Key": idempotency_key}
        )
        response.raise_for_status()
        data = response.json()
        data["_idempotency_key"] = idempotency_key
        return data


async def get_payment(payment_id: str) -> dict:
    """Fetch payment status directly from YooKassa.

    Webhook bodies are never trusted on their own — the webhook handler
    re-fetches the payment by id using our shop credentials before marking
    an order paid. This is the standard way to authenticate a YooKassa
    notification without a shared HMAC secret.
    """
    async with httpx.AsyncClient(base_url=API_BASE, auth=_auth(), timeout=15) as client:
        response = await client.get(f"/payments/{payment_id}")
        response.raise_for_status()
        return response.json()
