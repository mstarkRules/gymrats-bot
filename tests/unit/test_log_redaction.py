import logging
import sys

import pytest
from cryptography.fernet import Fernet

from src.log_redaction import REDACTED, RedactingFormatter

JWT = "eyJhbGciOi.eyJ1c2VyX2lk.c2lnbmF0dXJl"
BOT_TOKEN = "1234567890:" + "a" * 35


def log(message: str, exc_info=None) -> str:
    record = logging.LogRecord("test", logging.ERROR, "", 0, message, None, exc_info)
    return RedactingFormatter("%(message)s").format(record)


@pytest.mark.parametrize(
    "secret",
    ["ana.silva+gym@example.com.br", "ana%40example.com", JWT, BOT_TOKEN, "telegram:123"]
    + [Fernet(Fernet.generate_key()).encrypt(b"token").decode()],
)
def test_hides_sensitive_data(secret):
    assert log(f"falha: {secret} fim") == f"falha: {REDACTED} fim"


def test_hides_sensitive_data_in_tracebacks():
    try:
        raise ValueError("ana@example.com")
    except ValueError:
        text = log("erro", sys.exc_info())
    assert "ValueError" in text
    assert "ana@" not in text


def test_keeps_useful_messages():
    for message in ("event=checked_in user=1a2b3c4d", "Falha no GymRats na etapa 'login' (HTTP 422)"):
        assert log(message) == message
