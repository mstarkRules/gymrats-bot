"""Roda o bot sem endereço público, buscando as mensagens no Telegram (desenvolvimento)."""

import asyncio
import logging

from telegram.error import NetworkError

from src.adapters.telegram import ALLOWED_UPDATES, COMMANDS
from src.bootstrap import configure_logging, telegram_channel
from src.config import Settings

logger = logging.getLogger(__name__)

RETRY_SECONDS = 3


async def run(settings: Settings) -> None:
    async with telegram_channel(settings) as (bot, channel):
        if (await bot.get_webhook_info()).url:
            raise SystemExit("Este bot já usa webhook. Para desenvolver, use o token de outro bot.")
        await bot.set_my_commands(COMMANDS)
        print(f"Bot no ar. Link de convite: https://t.me/{bot.username}?start={settings.invite_code}")
        offset = None
        while True:
            try:
                updates = await bot.get_updates(offset, timeout=30, allowed_updates=ALLOWED_UPDATES)
            except NetworkError as error:
                logger.warning("Sem contato com o Telegram: %s", type(error).__name__)
                await asyncio.sleep(RETRY_SECONDS)
                continue
            for update in updates:
                offset = update.update_id + 1
                await channel.handle_update(update)


def main() -> None:
    configure_logging()
    try:
        asyncio.run(run(Settings()))  # type: ignore[call-arg]  # os valores vêm do ambiente
    except KeyboardInterrupt:
        print("Bot encerrado.")


if __name__ == "__main__":
    main()
