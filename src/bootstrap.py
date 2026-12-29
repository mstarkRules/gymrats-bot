"""Único lugar que escolhe quais adaptadores usar."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from telegram import Bot

from src.adapters.encryption import FernetCipher
from src.adapters.gymrats import GymRatsClient
from src.adapters.telegram import TelegramChannel
from src.config import Settings
from src.core.ports import UserRepository
from src.core.service import CheckinService
from src.log_redaction import RedactingFormatter

logger = logging.getLogger(__name__)


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(RedactingFormatter("%(levelname)s %(name)s %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    for name in ("uvicorn", "uvicorn.error"):  # o uvicorn tem saída própria, sem a proteção acima
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True
    logging.getLogger("httpx").setLevel(logging.WARNING)  # o INFO dele mostra o token do bot na URL


def build_repository(settings: Settings) -> UserRepository:
    # Import tardio: quem usa SQLite não carrega o SDK do Google, e vice-versa.
    if settings.storage == "firestore":
        from google.cloud.firestore import AsyncClient

        from src.adapters.storage.firestore import FirestoreUserRepository

        return FirestoreUserRepository(AsyncClient(project=settings.google_cloud_project))

    from src.adapters.storage.sqlite import SqliteUserRepository

    return SqliteUserRepository(settings.sqlite_path)


@asynccontextmanager
async def telegram_channel(settings: Settings) -> AsyncIterator[tuple[Bot, TelegramChannel]]:
    async with (
        httpx.AsyncClient(timeout=20) as http,
        Bot(settings.telegram_bot_token.get_secret_value()) as bot,
    ):
        service = CheckinService(
            users=build_repository(settings),
            tracker=GymRatsClient(http),
            cipher=FernetCipher(settings.encryption_key.get_secret_value()),
            invite_code=settings.invite_code,
            alias_key=settings.encryption_key.get_secret_value(),
        )
        # O Cloud Run religa o servidor a cada período de uso, então isto roda com frequência.
        try:
            await service.remove_idle_tokens()
        except Exception as error:  # a limpeza não pode impedir o bot de subir
            logger.error("Falha ao apagar tokens sem uso: %s", type(error).__name__)
        yield bot, TelegramChannel(bot, service)
