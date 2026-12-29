"""O mesmo contrato vale para todos os bancos. O Firestore exige o emulador (veja o README)."""

import asyncio
import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from src.adapters.storage.sqlite import SqliteUserRepository
from src.core.models import LoginSession, User


@pytest.fixture(params=["sqlite", "firestore"])
async def users(request, tmp_path):
    if request.param == "sqlite":
        return SqliteUserRepository(str(tmp_path / "bot.db"))
    if not os.environ.get("FIRESTORE_EMULATOR_HOST"):
        pytest.skip("FIRESTORE_EMULATOR_HOST não definido")
    from google.cloud.firestore import AsyncClient

    from src.adapters.storage.firestore import FirestoreUserRepository

    return FirestoreUserRepository(AsyncClient(project="demo-gymrats"))


@pytest.fixture
def user() -> User:
    now = datetime.now(UTC)
    login = LoginSession(now, "code", "nonce", 1)
    return User(f"telegram:{uuid4()}", True, "encrypted", 7, login, [now])


async def test_save_and_get(users, user):
    assert await users.get(user.id) is None
    await users.save(user)
    assert await users.get(user.id) == user
    user.login = None
    await users.save(user)
    assert await users.get(user.id) == user


async def test_photo_is_claimed_once_even_in_parallel(users, user):
    claims = await asyncio.gather(*(users.claim_photo(user.id, "photo") for _ in range(5)))
    assert sorted(claims) == [False] * 4 + [True]
    await users.release_photo(user.id, "photo")
    assert await users.claim_photo(user.id, "photo")


async def test_delete_removes_user_and_photos(users, user):
    await users.save(user)
    await users.claim_photo(user.id, "photo")
    await users.delete(user.id)
    assert await users.get(user.id) is None
    assert await users.claim_photo(user.id, "photo")
