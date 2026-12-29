import logging
from collections.abc import Sequence
from contextlib import suppress
from datetime import UTC, datetime

from telegram import (
    Bot,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LinkPreviewOptions,
    Message,
    PhotoSize,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    Update,
)
from telegram.constants import ChatType
from telegram.error import TelegramError

from src.core import messages
from src.core.errors import PhotoDownloadError
from src.core.models import IncomingMessage, Option, Photo
from src.core.service import CheckinService

logger = logging.getLogger(__name__)

ALLOWED_UPDATES = [Update.MESSAGE, Update.CALLBACK_QUERY]
COMMANDS = [
    ("ajuda", "Exemplos de legenda"),
    ("atividades", "Atividades aceitas"),
    ("grupo", "Trocar o grupo"),
    ("conta", "Ver a conta conectada"),
    ("dados", "O que o bot guarda"),
    ("login", "Entrar na conta"),
    ("sair", "Apagar meus dados"),
]

_labels = list(messages.MENU)
MENU_KEYBOARD = ReplyKeyboardMarkup(
    [_labels[i : i + 2] for i in range(0, len(_labels), 2)],
    resize_keyboard=True,
    is_persistent=True,
    input_field_placeholder="Mande a foto do treino",
)


def bot_link(username: str, invite_code: str | None) -> str:
    return f"https://t.me/{username}" + (f"?start={invite_code}" if invite_code else "")


class TelegramConversation:
    def __init__(self, bot: Bot, chat_id: int, message_id: int | None) -> None:
        self._bot = bot
        self._chat_id = chat_id
        self._message_id = message_id

    async def send(self, text: str, options: Sequence[Option] = (), menu: bool = True) -> None:
        # O Telegram aceita um teclado por mensagem; o menu já enviado continua na tela.
        markup: InlineKeyboardMarkup | ReplyKeyboardMarkup | ReplyKeyboardRemove
        if options:
            markup = InlineKeyboardMarkup([[_to_button(o)] for o in options])
        else:
            markup = MENU_KEYBOARD if menu else ReplyKeyboardRemove()
        await self._bot.send_message(
            self._chat_id,
            text,
            reply_markup=markup,
            link_preview_options=LinkPreviewOptions(is_disabled=True),
        )

    async def delete_received_message(self) -> None:
        if self._message_id is not None:
            with suppress(TelegramError):
                await self._bot.delete_message(self._chat_id, self._message_id)


class TelegramChannel:
    """Traduz atualizações do Telegram para o núcleo. Serve ao webhook e ao polling."""

    def __init__(self, bot: Bot, service: CheckinService) -> None:
        self._bot = bot
        self._service = service

    async def handle_update(self, update: Update) -> None:
        user, chat = update.effective_user, update.effective_chat
        if user is None or chat is None or chat.type != ChatType.PRIVATE:
            return
        user_id = f"telegram:{user.id}"
        if update.callback_query:
            with suppress(TelegramError):  # só tira o "carregando" do botão
                await self._bot.answer_callback_query(update.callback_query.id)
            incoming = IncomingMessage(user_id, datetime.now(UTC), choice=update.callback_query.data or "")
            conversation = TelegramConversation(self._bot, chat.id, None)
        elif update.message:
            incoming = _to_incoming(user_id, update.message)
            conversation = TelegramConversation(self._bot, chat.id, update.message.message_id)
        else:
            return
        try:
            await self._service.handle(incoming, conversation)
        except Exception as error:
            # Só o tipo do erro: a mensagem poderia conter dados do usuário.
            logger.error("Erro inesperado: %s", type(error).__name__)
            with suppress(TelegramError):
                await conversation.send(messages.UNEXPECTED_ERROR)


def _to_button(option: Option) -> InlineKeyboardButton:
    if option.url:
        return InlineKeyboardButton(option.label, url=option.url)
    return InlineKeyboardButton(option.label, callback_data=option.value)


def _to_incoming(user_id: str, message: Message) -> IncomingMessage:
    return IncomingMessage(
        user_id=user_id,
        sent_at=message.date,
        text=message.text or message.caption or "",
        photo=_to_photo(message.photo[-1], message.media_group_id) if message.photo else None,
        has_file=message.document is not None,
    )


def _to_photo(photo: PhotoSize, album_id: str | None) -> Photo:
    async def download() -> bytes:
        try:
            file = await photo.get_file()
            return bytes(await file.download_as_bytearray())
        except TelegramError as error:
            raise PhotoDownloadError from error

    return Photo(photo.file_unique_id, photo.width, photo.height, download, from_album=album_id is not None)
