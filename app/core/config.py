from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central settings, loaded from environment / .env.

    Only MVP-relevant knobs live here. Do not add settings for features
    that are not built yet (V2 payment providers, RBAC, etc.).
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Telegram bot ---
    bot_token: str = Field(..., alias="BOT_TOKEN")
    admin_telegram_ids: str = Field(..., alias="ADMIN_TELEGRAM_IDS")  # comma-separated ids

    # --- Database ---
    database_url: str = Field(..., alias="DATABASE_URL")

    # --- YooKassa (single MVP payment provider, see TZ §19-23) ---
    yookassa_shop_id: str = Field(default="", alias="YOOKASSA_SHOP_ID")
    yookassa_secret_key: str = Field(default="", alias="YOOKASSA_SECRET_KEY")
    yookassa_return_url: str = Field(default="https://t.me/", alias="YOOKASSA_RETURN_URL")

    # --- Web admin panel (single role, HTTP Basic Auth, see TZ §52-58) ---
    admin_username: str = Field(default="admin", alias="ADMIN_USERNAME")
    admin_password: str = Field(..., alias="ADMIN_PASSWORD")

    # --- Security ---
    secret_key: str = Field(..., alias="SECRET_KEY")  # for encrypting sensitive fields
    webhook_base_url: str = Field(default="", alias="WEBHOOK_BASE_URL")

    # --- Antifraud (basic rate limit, see TZ §46) ---
    max_orders_per_hour: int = Field(default=5, alias="MAX_ORDERS_PER_HOUR")

    @property
    def admin_ids(self) -> set[int]:
        return {int(x.strip()) for x in self.admin_telegram_ids.split(",") if x.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
