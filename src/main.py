"""Servidor HTTP que recebe as mensagens por webhook (produção)."""

import hmac
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import FastAPI, Header, HTTPException, Request
from telegram import Update

from src.bootstrap import configure_logging, telegram_channel
from src.config import Settings

MAX_BODY_BYTES = 1_000_000  # as mensagens do Telegram têm poucos KB; as fotos vêm por outro caminho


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
    request: Request, x_telegram_bot_api_secret_token: Annotated[str, Header()] = ""
) -> dict[str, bool]:
    state = request.app.state
    # Antes de ler o corpo: quem não é o Telegram não gasta memória nem CPU do servidor.
    if not hmac.compare_digest(x_telegram_bot_api_secret_token.encode(), state.webhook_secret.encode()):
        raise HTTPException(status_code=403)
    payload = await _read_json(request)
    # Processa antes de responder: o Cloud Run pode cortar a CPU depois da resposta.
    await state.telegram.handle_update(Update.de_json(payload, state.bot))
    return {"ok": True}


async def _read_json(request: Request) -> dict[str, Any]:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY_BYTES:
            raise HTTPException(status_code=413)
    try:
        payload = json.loads(body)
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400)
    return payload
