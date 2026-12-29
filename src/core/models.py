from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal


@dataclass
class LoginSession:
    started_at: datetime
    step: Literal["email", "code"] = "email"
    nonce: str = ""
    attempts: int = 0


@dataclass
class User:
    id: str  # canal + ID no canal, ex.: "telegram:123"
    invited: bool = False
    encrypted_token: str | None = None
    default_group_id: int | None = None
    login: LoginSession | None = None
    code_requests: list[datetime] = field(default_factory=list)
    last_seen_at: datetime | None = None  # só de quem tem token; precisão de um dia


@dataclass(frozen=True)
class Account:
    name: str
    email: str


@dataclass(frozen=True)
class Workout:
    title: str
    activity_id: int
    activity_name: str
    minutes: int
    distance_km: float | None = None
    description: str | None = None


@dataclass(frozen=True)
class Photo:
    id: str  # estável para a mesma imagem: é o que evita check-in duplicado
    width: int
    height: int
    download: Callable[[], Awaitable[bytes]]
    from_album: bool = False


@dataclass(frozen=True)
class IncomingMessage:
    """Mensagem recebida, já sem nada específico do canal."""

    user_id: str
    sent_at: datetime
    text: str = ""  # texto ou legenda da foto
    photo: Photo | None = None
    choice: str | None = None  # valor do botão tocado
    has_file: bool = False


@dataclass(frozen=True)
class Option:
    label: str
    value: str = ""  # devolvido em IncomingMessage.choice
    url: str | None = None  # se houver, o botão abre este endereço
