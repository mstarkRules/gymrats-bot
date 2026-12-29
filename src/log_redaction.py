"""Última barreira contra dados sensíveis nos logs, inclusive em erros que o código não previu."""

import logging
import re

REDACTED = "[REDACTED]"
SENSITIVE = re.compile(
    r"[\w.+-]+(?:@|%40)[\w-]+(?:\.[\w-]+)+"  # e-mail
    r"|eyJ[\w-]+\.[\w-]+(?:\.[\w-]*)?"  # token do GymRats (JWT)
    r"|gAAAA[\w=-]+"  # token criptografado (Fernet)
    r"|\d{6,}:[\w-]{30,}"  # token do bot do Telegram
    r"|telegram:\d+"  # ID de usuário
)


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return SENSITIVE.sub(REDACTED, super().format(record))  # já inclui o traceback
