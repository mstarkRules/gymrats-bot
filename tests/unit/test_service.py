from datetime import timedelta

import pytest
from cryptography.fernet import Fernet

from src.adapters.encryption import FernetCipher
from src.adapters.storage.sqlite import SqliteUserRepository
from src.core import messages, service
from src.core.errors import WorkoutTrackerError
from src.core.models import IncomingMessage
from src.core.service import (
    LOGIN_TIMEOUT,
    MAX_CODES_PER_EMAIL,
    MAX_CODES_PER_USER,
    MAX_MESSAGES_PER_MINUTE,
    TOKEN_IDLE_LIMIT,
    CheckinService,
)
from tests.fakes import SENT_AT, USER_ID, FakeConversation, FakeTracker, photo_message


class Bot:
    """Atalhos para conversar com o serviço nos testes."""

    def __init__(self, invite_code: str | None = "invite-123") -> None:
        self.tracker = FakeTracker()
        self.users = SqliteUserRepository(":memory:")
        cipher = FernetCipher(Fernet.generate_key().decode())
        self.service = CheckinService(self.users, self.tracker, cipher, invite_code, "alias-key")

    async def send(self, message: IncomingMessage) -> FakeConversation:
        chat = FakeConversation()
        await self.service.handle(message, chat)
        return chat

    async def say(self, text: str, user_id: str = USER_ID) -> FakeConversation:
        return await self.send(IncomingMessage(user_id, SENT_AT, text=text))

    async def choose(self, value: str) -> FakeConversation:
        return await self.send(IncomingMessage(USER_ID, SENT_AT, choice=value))

    async def sign_in(self) -> FakeConversation:
        await self.say("/start invite-123")
        await self.say("/login")
        await self.say("ana@example.com")
        return await self.say("123456")


@pytest.fixture
def bot() -> Bot:
    return Bot()


@pytest.fixture
async def ready_bot(bot: Bot) -> Bot:
    await bot.sign_in()
    await bot.choose("group:7")
    return bot


@pytest.mark.parametrize("text", ["/start", "/start wrong", "/login", "/sair", "oi"])
async def test_without_invite_nothing_works(bot, text):
    assert (await bot.say(text)).sent == [messages.NOT_INVITED]
    assert (await bot.send(photo_message())).sent == [messages.NOT_INVITED]
    assert await bot.users.get(USER_ID) is None


async def test_open_bot_accepts_anyone():
    bot = Bot(invite_code=None)
    assert (await bot.say("/start")).sent == [messages.WELCOME]
    assert (await bot.send(photo_message(user_id="telegram:2"))).sent == [messages.LOGIN_FIRST]
    await bot.say("/sair")
    assert (await bot.say("/start")).sent == [messages.WELCOME]


async def test_guides_one_step_at_a_time(bot):
    assert (await bot.say("/start invite-123")).sent == [messages.WELCOME]
    chat = await bot.sign_in()
    assert [option.value for option in chat.options] == ["group:7", "group:8"]
    assert (await bot.say("oi")).sent == [messages.CHOOSE_GROUP_FIRST]
    await bot.choose("group:7")
    assert (await bot.say("oi")).sent == [messages.HOW_TO_USE]


async def test_login_encrypts_token_and_deletes_code(bot):
    chat = await bot.sign_in()
    user = await bot.users.get(USER_ID)
    assert chat.deleted
    assert user.login is None
    assert "secret-token" not in user.encrypted_token


async def test_login_stops_after_three_wrong_codes(bot):
    bot.tracker.errors["sign_in"] = WorkoutTrackerError("login", 422)
    assert "Código recusado" in (await bot.sign_in()).sent[0]
    await bot.say("000000")
    assert "Não consegui entrar" in (await bot.say("000000")).sent[0]
    assert (await bot.say("123456")).sent == [messages.WELCOME]


async def test_login_expires(bot):
    await bot.say("/start invite-123")
    await bot.say("/login")
    user = await bot.users.get(USER_ID)
    user.login.started_at -= LOGIN_TIMEOUT + timedelta(seconds=1)
    await bot.users.save(user)
    assert (await bot.say("ana@example.com")).sent == [messages.WELCOME]
    assert bot.tracker.code_requests == []


async def test_code_limit_survives_sign_out(bot):
    for _ in range(4):
        await bot.sign_in()
        await bot.say("/sair")
    assert len(bot.tracker.code_requests) == 3


async def test_check_in(ready_bot):
    chat = await ready_bot.send(photo_message(caption="Bora!\ncansado\ncorrida 30 2,5 #firma"))
    assert chat.sent == ["✅ Bora! (Corrida), 30 min, 2,5 km em Firma"]
    assert [option.url for option in chat.options] == [messages.APP_URL]
    group_id, workout, occurred_at = ready_bot.tracker.published[0]
    assert (group_id, workout.description, occurred_at) == (8, "cansado", SENT_AT)


async def test_same_photo_is_published_once(ready_bot):
    await ready_bot.send(photo_message())
    assert "já foi usada" in (await ready_bot.send(photo_message())).sent[0]
    assert len(ready_bot.tracker.published) == 1


async def test_refused_photo_can_be_sent_again(ready_bot):
    ready_bot.tracker.errors["publish"] = WorkoutTrackerError("validar", 422, "recusado")
    assert "recusado" in (await ready_bot.send(photo_message())).sent[0]
    ready_bot.tracker.errors.clear()
    assert "✅" in (await ready_bot.send(photo_message())).sent[0]


async def test_uncertain_publish_blocks_the_photo(ready_bot):
    ready_bot.tracker.errors["publish"] = WorkoutTrackerError("publicar", uncertain=True)
    assert "Não sei se publicou" in (await ready_bot.send(photo_message())).sent[0]
    ready_bot.tracker.errors.clear()
    assert "já foi usada" in (await ready_bot.send(photo_message())).sent[0]


async def test_expired_token_asks_for_login(ready_bot):
    ready_bot.tracker.errors["list_groups"] = WorkoutTrackerError("grupos", 401)
    assert "expirou" in (await ready_bot.send(photo_message())).sent[0]
    assert (await ready_bot.say("oi")).sent == [messages.WELCOME]


async def test_album_photo_without_caption_is_ignored(ready_bot):
    await ready_bot.send(photo_message(from_album=True))
    assert ready_bot.tracker.published == []


async def test_invalid_group_choice(ready_bot):
    for value in ("group:99", "group:x", "7x"):
        assert "não vale mais" in (await ready_bot.choose(value)).sent[0]


async def test_log_shows_usage_without_personal_data(bot, caplog):
    caplog.set_level("INFO")
    await bot.sign_in()
    await bot.choose("group:7")
    await bot.send(photo_message(caption="legenda privada"))
    await bot.say("/segredo")
    lines = [record.getMessage() for record in caplog.records]
    events = [line.split()[0].removeprefix("event=") for line in lines]
    assert events == [
        *("command_start", "joined", "command_login", "text", "text", "signed_in"),
        *("button", "photo", "checked_in", "command_unknown"),
    ]
    assert len({line.split()[1] for line in lines}) == 1
    for private in (USER_ID, "ana@", "Ana", "123456", "legenda", "segredo", "secret-token"):
        assert private not in caplog.text


async def test_users_are_isolated(ready_bot):
    await ready_bot.say("/start invite-123", user_id="telegram:2")
    assert (await ready_bot.send(photo_message(user_id="telegram:2"))).sent == [messages.LOGIN_FIRST]
    await ready_bot.say("/sair")
    assert (await ready_bot.say("oi")).sent == [messages.NOT_INVITED]
    assert (await ready_bot.users.get("telegram:2")).invited


async def test_menu_buttons_run_commands(ready_bot):
    assert (await ready_bot.say("❓ Ajuda")).sent == [messages.HELP]
    assert (await ready_bot.say("🔒 Privacidade")).sent == [messages.MY_DATA]
    assert "Muay Thai" in (await ready_bot.say("🏋️ Atividades")).sent[0]
    assert (await ready_bot.say("👥 Trocar grupo")).options


async def test_menu_does_not_interrupt_login(bot):
    await bot.say("/start invite-123")
    await bot.say("/login")
    assert (await bot.say("❓ Ajuda")).sent == [messages.HELP]
    await bot.say("ana@example.com")
    assert bot.tracker.code_requests == ["ana@example.com"]


async def test_menu_is_only_for_invited_users(bot):
    assert not (await bot.say("❓ Ajuda")).menu
    assert (await bot.say("/start invite-123")).menu
    assert not (await bot.say("/sair")).menu


async def test_using_the_bot_keeps_the_token(ready_bot):
    user = await ready_bot.users.get(USER_ID)
    user.last_seen_at -= TOKEN_IDLE_LIMIT - timedelta(days=1)
    await ready_bot.users.save(user)
    await ready_bot.say("oi")
    await ready_bot.service.clean_up()
    assert (await ready_bot.say("oi")).sent == [messages.HOW_TO_USE]


@pytest.mark.parametrize("cleanup", [True, False])
async def test_idle_user_must_sign_in_again(ready_bot, cleanup):
    user = await ready_bot.users.get(USER_ID)
    user.last_seen_at -= TOKEN_IDLE_LIMIT + timedelta(days=1)
    await ready_bot.users.save(user)
    if cleanup:
        await ready_bot.service.clean_up()
    assert (await ready_bot.send(photo_message())).sent == [messages.LOGIN_FIRST]
    assert (await ready_bot.users.get(USER_ID)).encrypted_token is None


async def test_flood_is_ignored_after_one_warning(ready_bot):
    replies = [(await ready_bot.say("oi")).sent for _ in range(MAX_MESSAGES_PER_MINUTE + 5)]
    assert replies.count([messages.TOO_MANY_MESSAGES]) == 1
    assert replies[-1] == []
    assert (await ready_bot.say("oi", user_id="telegram:2")).sent == [messages.NOT_INVITED]


async def ask_code(bot: Bot, user_id: str, email: str) -> list[str]:
    for text in ("/start invite-123", "/login"):
        await bot.say(text, user_id)
    return (await bot.say(email, user_id)).sent


async def test_many_users_cannot_flood_one_mailbox(bot):
    addresses = ["ana@gmail.com", "Ana+1@gmail.com", "a.n.a@gmail.com"] * 3
    replies = [await ask_code(bot, f"telegram:{i}", email) for i, email in enumerate(addresses)]
    assert len(bot.tracker.code_requests) == MAX_CODES_PER_EMAIL
    assert replies[-1] == [messages.CODE_LIMIT]
    assert await ask_code(bot, "telegram:99", "bia@gmail.com") != [messages.CODE_LIMIT]


async def test_daily_code_limit_for_the_whole_bot(bot, monkeypatch):
    monkeypatch.setattr(service, "MAX_CODES_PER_DAY", 2)
    replies = [await ask_code(bot, f"telegram:{i}", f"user{i}@example.com") for i in range(3)]
    assert [reply == [messages.CODE_LIMIT] for reply in replies] == [False, False, True]


async def test_one_user_cannot_spend_the_daily_codes(bot):
    for i in range(MAX_CODES_PER_USER + 1):
        reply = await ask_code(bot, USER_ID, f"user{i}@example.com")
        user = await bot.users.get(USER_ID)
        user.code_requests = []  # como se tivesse passado uma hora
        await bot.users.save(user)
    assert reply == [messages.CODE_LIMIT]
    assert len(bot.tracker.code_requests) == MAX_CODES_PER_USER


async def test_daily_check_in_limit(ready_bot, monkeypatch):
    monkeypatch.setattr(service, "MAX_CHECKINS_PER_DAY", 2)
    replies = [(await ready_bot.send(photo_message(f"photo{i}"))).sent for i in range(3)]
    assert replies[-1] == [messages.CHECKIN_LIMIT]
    assert len(ready_bot.tracker.published) == 2
    assert await ready_bot.users.claim_photo(USER_ID, "photo2")  # a foto recusada fica livre para amanhã


async def test_shows_the_connected_account(ready_bot):
    text = (await ready_bot.say("👤 Minha conta")).sent[0]
    for expected in ("Ana", "an***@example.com", "Gym test"):
        assert expected in text
    assert "ana.silva" not in text


async def test_account_needs_login_and_handles_expired_token(bot):
    await bot.say("/start invite-123")
    assert (await bot.say("/conta")).sent == [messages.LOGIN_FIRST]
    await bot.sign_in()
    assert "nenhum escolhido" in (await bot.say("/conta")).sent[0]
    bot.tracker.errors["get_account"] = WorkoutTrackerError("conta", 401)
    assert "expirou" in (await bot.say("/conta")).sent[0]
