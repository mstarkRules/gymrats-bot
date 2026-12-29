"""Do webhook até o núcleo, sem rede: o Bot do Telegram é falso."""

from unittest.mock import AsyncMock

import httpx
import pytest

from src.adapters.telegram import TelegramChannel
from src.core import messages
from src.core.models import Option
from src.main import app

SECRET = {"X-Telegram-Bot-Api-Secret-Token": "webhook-secret-123"}
USER = {"id": 1, "is_bot": False, "first_name": "Ana"}
MESSAGE = {"message_id": 5, "date": 1798556400, "chat": {"id": 1, "type": "private"}, "from": USER}


@pytest.fixture
def service():
    return AsyncMock()


@pytest.fixture
def telegram_bot():
    return AsyncMock(defaults=None)


@pytest.fixture
async def client(service, telegram_bot):
    app.state.bot = telegram_bot
    app.state.telegram = TelegramChannel(telegram_bot, service)
    app.state.webhook_secret = SECRET["X-Telegram-Bot-Api-Secret-Token"]
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as http:
        yield http


async def post(client, **update):
    return await client.post("/webhooks/telegram", json={"update_id": 1, **update}, headers=SECRET)


@pytest.mark.parametrize("headers", [{}, {"X-Telegram-Bot-Api-Secret-Token": "wrong"}])
async def test_rejects_calls_that_are_not_from_telegram(client, service, headers):
    response = await client.post("/webhooks/telegram", json={"update_id": 1}, headers=headers)
    assert response.status_code == 403
    service.handle.assert_not_awaited()


async def test_refuses_strangers_without_reading_the_body(client):
    async def body():
        raise AssertionError("leu o corpo antes de conferir a senha")
        yield b""

    assert (await client.post("/webhooks/telegram", content=body())).status_code == 403


@pytest.mark.parametrize(
    ("body", "status"), [(b"x" * 1_000_001, 413), (b"{", 400), (b"[]", 400), (b"\xff", 400)]
)
async def test_rejects_invalid_bodies(client, service, body, status):
    assert (await client.post("/webhooks/telegram", content=body, headers=SECRET)).status_code == status
    service.handle.assert_not_awaited()


async def test_text_message(client, service):
    assert (await post(client, message={**MESSAGE, "text": "oi"})).status_code == 200
    incoming = service.handle.await_args.args[0]
    assert (incoming.user_id, incoming.text, incoming.photo) == ("telegram:1", "oi", None)


async def test_photo_uses_largest_size(client, service, telegram_bot):
    sizes = [
        {"file_id": size, "file_unique_id": size, "width": width, "height": width}
        for size, width in (("small", 90), ("large", 1280))
    ]
    await post(client, message={**MESSAGE, "photo": sizes, "caption": "45", "media_group_id": "album"})
    incoming = service.handle.await_args.args[0]
    assert (incoming.text, incoming.photo.id, incoming.photo.from_album) == ("45", "large", True)
    telegram_bot.get_file.return_value.download_as_bytearray.return_value = bytearray(b"jpg")
    assert await incoming.photo.download() == b"jpg"


async def test_button(client, service, telegram_bot):
    query = {"id": "9", "from": USER, "chat_instance": "x", "message": MESSAGE, "data": "group:7"}
    await post(client, callback_query=query)
    assert service.handle.await_args.args[0].choice == "group:7"
    telegram_bot.answer_callback_query.assert_awaited_once()


async def test_ignores_groups_and_edits(client, service):
    await post(client, message={**MESSAGE, "chat": {"id": -1, "type": "group"}, "text": "oi"})
    await post(client, edited_message={**MESSAGE, "text": "oi"})
    service.handle.assert_not_awaited()


async def test_unexpected_error_answers_user_and_does_not_leak(client, service, telegram_bot, caplog):
    service.handle.side_effect = RuntimeError("dado secreto")
    # 200 de propósito: com erro, o Telegram reenviaria a mesma mensagem.
    assert (await post(client, message={**MESSAGE, "text": "oi"})).status_code == 200
    assert "Algo deu errado" in telegram_bot.send_message.await_args.args[1]
    assert "dado secreto" not in caplog.text


async def test_conversation_sends_buttons_and_deletes(client, service, telegram_bot):
    await post(client, message={**MESSAGE, "text": "oi"})
    chat = service.handle.await_args.args[1]
    await chat.send("Qual?", [Option("Firma", "group:8")])
    markup = telegram_bot.send_message.await_args.kwargs["reply_markup"]
    assert markup.inline_keyboard[0][0].callback_data == "group:8"
    await chat.send("Pronto", [Option("Abrir", url="https://example.com")])
    markup = telegram_bot.send_message.await_args.kwargs["reply_markup"]
    assert markup.inline_keyboard[0][0].url == "https://example.com"
    await chat.delete_received_message()
    telegram_bot.delete_message.assert_awaited_once_with(1, 5)


async def test_menu_stays_visible(client, service, telegram_bot):
    await post(client, message={**MESSAGE, "text": "oi"})
    chat = service.handle.await_args.args[1]
    await chat.send("Oi")
    keyboard = telegram_bot.send_message.await_args.kwargs["reply_markup"]
    assert keyboard.is_persistent
    assert [button.text for row in keyboard.keyboard for button in row] == list(messages.MENU)
    await chat.send("Tchau", menu=False)
    assert telegram_bot.send_message.await_args.kwargs["reply_markup"].remove_keyboard


async def test_health(client):
    assert (await client.get("/health")).json() == {"status": "ok"}
