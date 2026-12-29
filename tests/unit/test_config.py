import pytest
from pydantic import ValidationError

from src.config import Settings


@pytest.fixture(autouse=True)
def required(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token")
    monkeypatch.setenv("ENCRYPTION_KEY", "key")
    monkeypatch.delenv("INVITE_CODE", raising=False)


def test_invite_code_is_optional(monkeypatch):
    assert Settings(_env_file=None).invite_code is None
    monkeypatch.setenv("INVITE_CODE", "")
    assert Settings(_env_file=None).invite_code is None
    monkeypatch.setenv("INVITE_CODE", "invite-123")
    assert Settings(_env_file=None).invite_code == "invite-123"


def test_weak_invite_code_is_refused(monkeypatch):
    monkeypatch.setenv("INVITE_CODE", "abc")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
