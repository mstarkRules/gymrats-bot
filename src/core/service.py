"""Regras do bot. Não conhece Telegram, GymRats nem banco: só os contratos de ports.py."""

import hashlib
import hmac
import logging
import re
from datetime import UTC, datetime, timedelta

from src.core import messages
from src.core.activities import describe_catalog
from src.core.caption import choose_group, parse_caption
from src.core.errors import InvalidCaptionError, PhotoDownloadError, WorkoutTrackerError
from src.core.models import IncomingMessage, LoginSession, Option, Photo, User, Workout
from src.core.ports import Conversation, TokenCipher, UserRepository, WorkoutTracker
from src.core.rate_limit import RateLimiter

logger = logging.getLogger(__name__)

MAX_MESSAGES_PER_MINUTE = 20  # um álbum do Telegram tem até 10 fotos
MAX_CHECKINS_PER_DAY = 20  # por usuário, contando tentativas: cada uma chama o GymRats
MAX_CODES_PER_HOUR = 3  # por usuário
MAX_CODES_PER_USER = 5  # por dia
MAX_CODES_PER_EMAIL = 5  # por dia, somando todos os usuários
MAX_CODES_PER_DAY = 200  # no bot todo
MAX_CODE_ATTEMPTS = 3
LOGIN_TIMEOUT = timedelta(minutes=15)
TOKEN_IDLE_LIMIT = timedelta(days=60)  # o prazo também está escrito em messages.py
GROUP_CHOICE_PREFIX = "group:"
COMMANDS = {"start", "login", "cancelar", "grupo", "atividades", "ajuda", "conta", "dados", "sair"}


class CheckinService:
    def __init__(
        self,
        users: UserRepository,
        tracker: WorkoutTracker,
        cipher: TokenCipher,
        invite_code: str | None,  # None: aberto a qualquer pessoa
        alias_key: str,
    ) -> None:
        self._users = users
        self._tracker = tracker
        self._cipher = cipher
        self._invite_code = invite_code
        self._alias_key = alias_key.encode()
        self._limiter = RateLimiter(MAX_MESSAGES_PER_MINUTE)

    async def clean_up(self) -> None:
        await self._users.remove_old_counters(datetime.now(UTC) - timedelta(days=1))
        removed = await self._users.remove_idle_tokens(datetime.now(UTC) - TOKEN_IDLE_LIMIT)
        logger.info("Tokens apagados por falta de uso: %s", removed)

    async def handle(self, message: IncomingMessage, chat: Conversation) -> None:
        # Antes do banco: quem exagera não gera custo. Só a primeira mensagem extra tem resposta.
        if excess := self._limiter.excess(message.user_id):
            if excess == 1:
                self._log_event(User(message.user_id), "rate_limited")
                await chat.send(messages.TOO_MANY_MESSAGES)
            return
        user = await self._users.get(message.user_id) or User(message.user_id)
        await self._update_last_seen(user)
        command, argument = ("", "") if message.photo else _parse_command(message.text)

        self._log_event(user, _describe(message, command))
        if not user.invited and self._can_join(command, argument):
            self._log_event(user, "joined")
            user.invited = True
            await self._users.save(user)
        if not user.invited:
            self._log_event(user, "not_invited")
            await chat.send(messages.NOT_INVITED, menu=False)
        elif message.photo:
            await self._check_in(user, message, message.photo, chat)
        elif message.has_file:
            await chat.send("Mande como foto, não como arquivo.")
        elif message.choice is not None:
            await self._select_group(user, message.choice, chat)
        elif command:
            await self._run_command(command, user, chat)
        else:
            await self._handle_text(user, message.text.strip(), chat)

    def _can_join(self, command: str, argument: str) -> bool:
        if self._invite_code is None:
            return True
        return command == "start" and hmac.compare_digest(argument.encode(), self._invite_code.encode())

    async def _run_command(self, command: str, user: User, chat: Conversation) -> None:
        match command:
            case "login":
                user.login = LoginSession(started_at=datetime.now(UTC))
                await self._users.save(user)
                await chat.send(messages.ASK_EMAIL)
            case "cancelar":
                user.login = None
                await self._users.save(user)
                await chat.send("Ok, cancelado.")
            case "grupo":
                await self._ask_group(user, chat)
            case "atividades":
                await chat.send(describe_catalog())
            case "ajuda":
                await chat.send(messages.HELP)
            case "conta":
                await self._show_account(user, chat)
            case "dados":
                await chat.send(messages.MY_DATA)
            case "sair":
                await self._forget(user)
                await chat.send(messages.SIGNED_OUT, menu=False)
            case _:
                await self._guide(user, chat)

    async def _guide(self, user: User, chat: Conversation) -> None:
        """Mostra só o próximo passo de quem escreveu."""
        if not self._token(user):
            await chat.send(messages.WELCOME)
        elif user.default_group_id is None:
            await chat.send(messages.CHOOSE_GROUP_FIRST)
        else:
            await chat.send(messages.HOW_TO_USE)

    async def _forget(self, user: User) -> None:
        recent = _recent_requests(user)
        await self._users.delete(user.id)
        if recent:  # senão /sair zeraria o limite de códigos por hora
            await self._users.save(User(user.id, code_requests=recent))

    # Login

    async def _handle_text(self, user: User, text: str, chat: Conversation) -> None:
        if user.login is None or datetime.now(UTC) - user.login.started_at > LOGIN_TIMEOUT:
            await self._guide(user, chat)
        elif user.login.step == "email":
            await self._receive_email(user, user.login, text, chat)
        else:
            await self._receive_code(user, user.login, text, chat)

    async def _receive_email(self, user: User, login: LoginSession, email: str, chat: Conversation) -> None:
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            await chat.send("Isso não parece um e-mail. Tente de novo.")
            return
        recent = _recent_requests(user)
        if len(recent) >= MAX_CODES_PER_HOUR:
            await chat.send("Muitos códigos pedidos. Tente de novo daqui a uma hora.")
            return
        # Salva antes da chamada: um pedido que falha também conta no limite.
        user.code_requests = [*recent, datetime.now(UTC)]
        await self._users.save(user)
        if not await self._can_send_code(user, email):
            self._log_event(user, "code_limit")
            await chat.send(messages.CODE_LIMIT)
            return
        try:
            login.nonce = await self._tracker.request_login_code(email)
        except WorkoutTrackerError as error:
            user.login = None
            await self._users.save(user)
            await self._explain_error(user, error, chat)
            return
        login.step = "code"
        await self._users.save(user)
        await chat.send("O GymRats enviou um código para esse e-mail. Digite aqui.")

    async def _can_send_code(self, user: User, email: str) -> bool:
        """Impede encher a caixa de entrada de alguém ou gastar sozinho os códigos do dia."""
        today = datetime.now(UTC).date().isoformat()
        # O banco recebe só o HMAC: o e-mail não fica guardado.
        limits = [
            (self._hash(user.id), MAX_CODES_PER_USER),
            (self._hash(_mailbox(email)), MAX_CODES_PER_EMAIL),
            ("all", MAX_CODES_PER_DAY),
        ]
        for key, limit in limits:  # para no primeiro estouro: um pedido recusado não gasta o total do bot
            if await self._users.increment_counter(f"{today}:{key}") > limit:
                return False
        return True

    async def _receive_code(self, user: User, login: LoginSession, code: str, chat: Conversation) -> None:
        await chat.delete_received_message()  # tira o código do histórico
        try:
            token, account_name = await self._tracker.sign_in(login.nonce, code)
        except WorkoutTrackerError as error:
            login.attempts += 1
            can_retry = error.status == 422 and login.attempts < MAX_CODE_ATTEMPTS
            if not can_retry:
                user.login = None
            await self._users.save(user)
            await chat.send(
                "Código recusado. Confira e digite de novo."
                if can_retry
                else f"❌ Não consegui entrar ({error}). Use /login para recomeçar."
            )
            return
        user.login = None
        user.encrypted_token = self._cipher.encrypt(token)
        user.last_seen_at = datetime.now(UTC)
        user.default_group_id = None
        await self._users.save(user)
        self._log_event(user, "signed_in")
        await chat.send(f"✅ Você entrou como {account_name}. Se não for a sua conta de sempre, use /sair.")
        await self._ask_group(user, chat)

    async def _show_account(self, user: User, chat: Conversation) -> None:
        """Busca na hora: nome e e-mail não ficam guardados."""
        groups = await self._load_groups(user, chat)
        token = self._token(user)
        if groups is None or not token:
            return
        try:
            account = await self._tracker.get_account(token)
        except WorkoutTrackerError as error:
            await self._explain_error(user, error, chat)
            return
        group = groups.get(user.default_group_id or 0, "nenhum escolhido")
        await chat.send(
            f"👤 Sua conta GymRats\n\nNome: {account.name}\nE-mail: {_mask_email(account.email)}\n"
            f"Grupo padrão: {group}\n\n"
            "/grupo – trocar o grupo\n/login – entrar em outra conta\n/sair – sair e apagar meus dados"
        )

    # Grupo

    async def _ask_group(self, user: User, chat: Conversation) -> None:
        groups = await self._load_groups(user, chat)
        if groups is None:
            return
        if not groups:
            await chat.send("Essa conta não tem grupos. Entre em um pelo app e use /grupo.")
            return
        options = [Option(name, f"{GROUP_CHOICE_PREFIX}{group_id}") for group_id, name in groups.items()]
        await chat.send("Qual é o seu grupo padrão?", options)

    async def _select_group(self, user: User, choice: str, chat: Conversation) -> None:
        groups = await self._load_groups(user, chat)
        if groups is None:
            return
        value = choice.removeprefix(GROUP_CHOICE_PREFIX)
        group_id = int(value) if value.isdecimal() else None
        if group_id is None or group_id not in groups:
            await chat.send("Essa opção não vale mais. Use /grupo.")
            return
        user.default_group_id = group_id
        await self._users.save(user)
        await chat.send(f"✅ Grupo: {groups[group_id]}\n\n{messages.HOW_TO_USE}")

    async def _load_groups(self, user: User, chat: Conversation) -> dict[int, str] | None:
        """None se não deu para listar; nesse caso, o usuário já foi avisado."""
        token = self._token(user)
        if not token:
            await chat.send(messages.LOGIN_FIRST)
            return None
        try:
            return await self._tracker.list_groups(token)
        except WorkoutTrackerError as error:
            await self._explain_error(user, error, chat)
            return None

    # Check-in

    async def _check_in(self, user: User, message: IncomingMessage, photo: Photo, chat: Conversation) -> None:
        token = self._token(user)
        if not token:
            await chat.send(messages.LOGIN_FIRST)
            return
        if photo.from_album and not message.text:
            # Só a foto com legenda vale; senão cada foto do álbum viraria um check-in.
            await chat.send("Álbum: ignorei uma foto sem legenda. Mande uma foto por check-in.")
            return
        try:
            workout, group_query = parse_caption(message.text)
        except InvalidCaptionError as error:
            await chat.send(f"❌ {error}")
            return
        if not await self._users.claim_photo(user.id, photo.id):
            await chat.send("Essa foto já foi usada em um check-in.")
            return

        keep_claim = False
        try:
            today = datetime.now(UTC).date().isoformat()
            attempts = await self._users.increment_counter(f"{today}:checkin:{self._hash(user.id)}")
            if attempts > MAX_CHECKINS_PER_DAY:
                self._log_event(user, "checkin_limit")
                await chat.send(messages.CHECKIN_LIMIT)
                return
            groups = await self._tracker.list_groups(token)
            group_id = choose_group(groups, group_query, user.default_group_id)
            image = await photo.download()
            size = (photo.width, photo.height)
            await self._tracker.publish(token, group_id, workout, image, size, message.sent_at)
            keep_claim = True
            self._log_event(user, "checked_in")
        except WorkoutTrackerError as error:
            keep_claim = error.uncertain
            await self._explain_error(user, error, chat)
            return
        except InvalidCaptionError as error:
            await chat.send(f"❌ {error}")
            return
        except PhotoDownloadError:
            await chat.send("❌ Não consegui baixar a foto. Mande de novo.")
            return
        finally:
            if not keep_claim:
                await self._users.release_photo(user.id, photo.id)
        # O GymRats não tem página para cada check-in, então o botão só abre o app.
        open_app = Option("📱 Ver no GymRats", url=messages.APP_URL)
        await chat.send(f"✅ {_summarize(workout)} em {groups[group_id]}", [open_app])

    # Apoio

    def _log_event(self, user: User, event: str) -> None:
        """Registra o uso com um apelido: o log não permite descobrir quem é a pessoa."""
        logger.info("event=%s user=%s", event, self._hash(user.id)[:8])

    def _hash(self, text: str) -> str:
        return hmac.new(self._alias_key, text.encode(), hashlib.sha256).hexdigest()

    async def _update_last_seen(self, user: User) -> None:
        if not user.encrypted_token:
            return
        now = datetime.now(UTC)
        idle = now - user.last_seen_at if user.last_seen_at else None
        if idle and idle > TOKEN_IDLE_LIMIT:
            user.encrypted_token = user.last_seen_at = None
        elif idle is None or idle >= timedelta(days=1):  # evita gravar a cada mensagem
            user.last_seen_at = now
        else:
            return
        await self._users.save(user)

    def _token(self, user: User) -> str | None:
        return self._cipher.decrypt(user.encrypted_token) if user.encrypted_token else None

    async def _explain_error(self, user: User, error: WorkoutTrackerError, chat: Conversation) -> None:
        logger.warning("Falha no GymRats na etapa '%s' (HTTP %s)", error.step, error.status)
        if error.status == 401:
            user.encrypted_token = None
            await self._users.save(user)
            await chat.send("Seu acesso ao GymRats expirou. Use /login e tente de novo.")
        elif error.uncertain:
            await chat.send("⚠️ Não sei se publicou. Confira no app antes de mandar outra foto.")
        elif error.status:
            detail = f"\n{error.detail}" if error.detail else ""
            await chat.send(f"❌ O GymRats recusou em “{error.step}” (HTTP {error.status}).{detail}")
        else:
            await chat.send(f"❌ Falha de rede em “{error.step}”. Tente de novo.")


def _parse_command(text: str) -> tuple[str, str]:
    """ "/start abc" -> ("start", "abc"). No Telegram, o comando pode vir como /start@nome_do_bot."""
    if text in messages.MENU:
        return messages.MENU[text], ""
    if not text.startswith("/"):
        return "", ""
    command, _, argument = text[1:].partition(" ")
    return command.partition("@")[0].lower(), argument.strip()


def _describe(message: IncomingMessage, command: str) -> str:
    """Tipo da mensagem, sem o conteúdo."""
    if message.photo:
        return "photo"
    if message.choice is not None:
        return "button"
    if command:
        return f"command_{command}" if command in COMMANDS else "command_unknown"
    return "file" if message.has_file else "text"


def _mask_email(email: str) -> str:
    """ana.silva@gmail.com -> an***@gmail.com: dá para reconhecer, sem expor em um print."""
    name, _, domain = email.rpartition("@")
    return f"{name[:2]}***@{domain}"


def _mailbox(email: str) -> str:
    """Junta os endereços que caem na mesma caixa: Ana+gym@gmail.com e ana@gmail.com."""
    name, _, domain = email.lower().rpartition("@")
    name = name.partition("+")[0]
    return f"{name.replace('.', '') if domain == 'gmail.com' else name}@{domain}"


def _recent_requests(user: User) -> list[datetime]:
    one_hour_ago = datetime.now(UTC) - timedelta(hours=1)
    return [moment for moment in user.code_requests if moment > one_hour_ago]


def _summarize(workout: Workout) -> str:
    activity = f" ({workout.activity_name})" if workout.title != workout.activity_name else ""
    distance = f", {workout.distance_km:g} km".replace(".", ",") if workout.distance_km else ""
    return f"{workout.title}{activity}, {workout.minutes} min{distance}"
