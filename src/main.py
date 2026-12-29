"""Servidor HTTP que recebe as mensagens por webhook (produção)."""

import hmac
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import FastAPI, Header, HTTPException, Request
from telegram import Update

from src.bootstrap import configure_logging, telegram_channel
from src.config import Settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    settings = Settings()  # type: ignore[call-arg]  # os valores vêm do ambiente
    if settings.telegram_webhook_secret is None:
        raise RuntimeError("Defina TELEGRAM_WEBHOOK_SECRET para usar o webhook.")
    async with telegram_channel(settings) as (bot, channel):
        app.state.bot = bot
        app.state.telegram = channel
        app.state.webhook_secret = settings.telegram_webhook_secret.get_secret_value()
        yield


app = FastAPI(title="gymrats-bot", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/webhooks/telegram")
async def telegram_webhook(
    request: Request,
    payload: dict[str, Any],
    x_telegram_bot_api_secret_token: Annotated[str, Header()] = "",
) -> dict[str, bool]:
    state = request.app.state
    if not hmac.compare_digest(x_telegram_bot_api_secret_token.encode(), state.webhook_secret.encode()):
        raise HTTPException(status_code=403)
    # Processa antes de responder: o Cloud Run pode cortar a CPU depois da resposta.
    await state.telegram.handle_update(Update.de_json(payload, state.bot))
    return {"ok": True}
