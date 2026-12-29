"""Contratos que o núcleo exige. Trocar de canal ou de banco é escrever outro adaptador."""

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from src.core.models import Account, Option, User, Workout


class Conversation(Protocol):
    """Conversa com um usuário em qualquer canal (Telegram, WhatsApp...)."""

    async def send(self, text: str, options: Sequence[Option] = (), menu: bool = True) -> None:
        """Com `menu`, deixa as ações rápidas (messages.MENU) à mão; sem ele, as esconde."""

    async def delete_received_message(self) -> None:
        """Apaga a mensagem recebida, se o canal permitir."""


class UserRepository(Protocol):
    async def get(self, user_id: str) -> User | None: ...

    async def save(self, user: User) -> None: ...

    async def delete(self, user_id: str) -> None:
        """Apaga o usuário e as fotos reservadas por ele."""

    async def remove_idle_tokens(self, idle_since: datetime) -> int:
        """Apaga o token de quem não usa o bot desde essa data e devolve quantos foram."""
        ...

    async def increment_counter(self, key: str) -> int:
        """Soma 1 de forma atômica e devolve o total."""
        ...

    async def remove_old_counters(self, unused_since: datetime) -> None: ...

    async def claim_photo(self, user_id: str, photo_id: str) -> bool:
        """Reserva a foto de forma atômica. False se ela já foi usada."""
        ...

    async def release_photo(self, user_id: str, photo_id: str) -> None: ...


class WorkoutTracker(Protocol):
    async def request_login_code(self, email: str) -> str:
        """Envia o código por e-mail e devolve o nonce que identifica o pedido."""
        ...

    async def sign_in(self, nonce: str, code: str) -> tuple[str, str]:
        """Devolve (token, nome da conta)."""
        ...

    async def get_account(self, token: str) -> Account: ...

    async def list_groups(self, token: str) -> dict[int, str]: ...

    async def publish(
        self,
        token: str,
        group_id: int,
        workout: Workout,
        image: bytes,
        size: tuple[int, int],
        occurred_at: datetime,
    ) -> None: ...


class TokenCipher(Protocol):
    def encrypt(self, token: str) -> str: ...

    def decrypt(self, encrypted: str) -> str | None:
        """None se a chave mudou e o token não pode mais ser lido."""
        ...
