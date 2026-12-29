from typing import Annotated, Literal

from pydantic import Field, SecretStr, StringConstraints
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    telegram_bot_token: SecretStr
    # Vazio: qualquer pessoa pode usar. O Telegram só aceita esses caracteres no link de convite.
    invite_code: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{8,64}$")] | None = None
    encryption_key: SecretStr

    storage: Literal["sqlite", "firestore"] = "sqlite"
    sqlite_path: str = "data/bot.db"
    google_cloud_project: str | None = None

    # Obrigatório só no modo webhook: prova que a chamada veio do Telegram.
    telegram_webhook_secret: SecretStr | None = Field(default=None, min_length=16)
