from collections.abc import Sequence
from datetime import UTC, datetime

from src.core.models import Account, IncomingMessage, Option, Photo, Workout

SENT_AT = datetime(2026, 12, 29, 15, tzinfo=UTC)
USER_ID = "telegram:1"


class FakeConversation:
    def __init__(self) -> None:
        self.sent: list[str] = []
        self.options: list[Option] = []
        self.menu = False
        self.deleted = False

    async def send(self, text: str, options: Sequence[Option] = (), menu: bool = True) -> None:
        self.sent.append(text)
        self.options = list(options)
        self.menu = menu

    async def delete_received_message(self) -> None:
        self.deleted = True


class FakeTracker:
    """Imita o GymRats. Uma exceção em `errors` faz o método de mesmo nome falhar."""

    def __init__(self) -> None:
        self.groups = {7: "Gym test", 8: "Firma"}
        self.errors: dict[str, Exception] = {}
        self.code_requests: list[str] = []
        self.published: list[tuple[int, Workout, datetime]] = []

    def _fail_if_asked(self, method: str) -> None:
        if method in self.errors:
            raise self.errors[method]

    async def request_login_code(self, email: str) -> str:
        self.code_requests.append(email)
        self._fail_if_asked("request_login_code")
        return "nonce"

    async def sign_in(self, nonce: str, code: str) -> tuple[str, str]:
        self._fail_if_asked("sign_in")
        return "secret-token", "Ana"

    async def get_account(self, token: str) -> Account:
        self._fail_if_asked("get_account")
        return Account("Ana", "ana.silva@example.com")

    async def list_groups(self, token: str) -> dict[int, str]:
        self._fail_if_asked("list_groups")
        return self.groups

    async def publish(self, token, group_id, workout, image, size, occurred_at) -> None:
        self._fail_if_asked("publish")
        self.published.append((group_id, workout, occurred_at))


def photo_message(
    photo_id: str = "photo", caption: str = "", user_id: str = USER_ID, from_album: bool = False
) -> IncomingMessage:
    async def download() -> bytes:
        return b"jpg"

    photo = Photo(photo_id, 10, 20, download, from_album)
    return IncomingMessage(user_id, SENT_AT, text=caption, photo=photo)
