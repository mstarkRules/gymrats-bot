"""Aponta o Telegram para o servidor: uv run python -m src.scripts.set_webhook https://servidor"""

import asyncio
import sys

from telegram import Bot

from src.adapters.telegram import ALLOWED_UPDATES, COMMANDS
from src.config import Settings


async def set_webhook(base_url: str) -> None:
    settings = Settings()  # type: ignore[call-arg]  # os valores vêm do ambiente
    if settings.telegram_webhook_secret is None:
        raise SystemExit("Defina TELEGRAM_WEBHOOK_SECRET.")
    async with Bot(settings.telegram_bot_token.get_secret_value()) as bot:
        await bot.set_webhook(
            f"{base_url.rstrip('/')}/webhooks/telegram",
            secret_token=settings.telegram_webhook_secret.get_secret_value(),
            allowed_updates=ALLOWED_UPDATES,
        )
        await bot.set_my_commands(COMMANDS)
        print(f"Webhook configurado. Convite: https://t.me/{bot.username}?start={settings.invite_code}")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].startswith("https://"):
        raise SystemExit(__doc__)
    asyncio.run(set_webhook(sys.argv[1]))
