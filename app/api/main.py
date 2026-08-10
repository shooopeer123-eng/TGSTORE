import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.routers import admin, webhook
from app.core.services.notify import notify_error

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("digitalhub.api")

app = FastAPI(title="Digital Hub API", docs_url=None, redoc_url=None)

app.include_router(webhook.router)
app.include_router(admin.router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all so a bug never fails silently (TZ §59-61: error notifications
    are baseline, not optional). HTTPException (401/404/etc.) never reaches
    here — only genuine bugs.
    """
    logger.exception("Unhandled error on %s", request.url.path)
    await notify_error(f"api:{request.url.path}", exc)
    return JSONResponse(status_code=500, content={"error": "internal_error"})


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
