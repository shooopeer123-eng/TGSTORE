import logging

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse

from app.api.ratelimit import limit_webhook
from app.core.services.fulfillment import confirm_and_notify
from app.core.services.notify import notify_error

logger = logging.getLogger("digitalhub.webhook")

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/yookassa", dependencies=[Depends(limit_webhook)])
async def yookassa_webhook(request: Request) -> JSONResponse:
    """YooKassa payment notification endpoint (TZ §19-23).

    Security note: the request body is NEVER trusted for the payment
    status. We only use it to learn which payment id to look up, then
    re-fetch that payment from the YooKassa API with our own shop
    credentials (see payments/yookassa.get_payment) before doing anything.
    This makes a forged webhook body harmless — only YooKassa's own
    "succeeded" status, read back with our secret key, can trigger delivery.

    In production, additionally restrict this path to YooKassa's published
    notification IP ranges at the reverse proxy (see README).
    """
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"error": "invalid json"})

    payment_id = (body.get("object") or {}).get("id")
    if not payment_id:
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"error": "missing object.id"})

    try:
        await confirm_and_notify(payment_id)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to process YooKassa webhook for payment %s", payment_id)
        await notify_error("yookassa_webhook", exc)
        # still return 200 so YooKassa doesn't hammer retries for a
        # transient error on our side; we already alerted the operator
        return JSONResponse(status_code=status.HTTP_200_OK, content={"ok": False})

    return JSONResponse(status_code=status.HTTP_200_OK, content={"ok": True})
