import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from src.adapters.storage.serialization import user_from_dict, user_to_dict
from src.core.models import User


class SqliteUserRepository:
    """Para rodar localmente, em um processo só."""

    def __init__(self, path: str) -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))  # só o dono do arquivo lê
        self._db = sqlite3.connect(path, isolation_level=None)
        self._db.execute("PRAGMA secure_delete=ON")  # apaga de fato o conteúdo removido
        self._db.execute("CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS photos (user_id TEXT, photo_id TEXT, PRIMARY KEY (user_id, photo_id))"
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS counters (key TEXT PRIMARY KEY, total INTEGER, updated_at TEXT)"
        )

    async def get(self, user_id: str) -> User | None:
        row = self._db.execute("SELECT data FROM users WHERE id = ?", (user_id,)).fetchone()
        return user_from_dict(json.loads(row[0])) if row else None

    async def save(self, user: User) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO users (id, data) VALUES (?, ?)", (user.id, json.dumps(user_to_dict(user)))
        )

    async def delete(self, user_id: str) -> None:
        self._db.execute("DELETE FROM photos WHERE user_id = ?", (user_id,))
        self._db.execute("DELETE FROM users WHERE id = ?", (user_id,))

    async def remove_idle_tokens(self, idle_since: datetime) -> int:
        cursor = self._db.execute(
            "UPDATE users SET data = json_set(data, '$.encrypted_token', NULL, '$.last_seen_at', NULL)"
            " WHERE json_extract(data, '$.last_seen_at') < ?",
            (idle_since.isoformat(),),
        )
        return cursor.rowcount

    async def increment_counter(self, key: str) -> int:
        row = self._db.execute(
            "INSERT INTO counters VALUES (?, 1, ?) ON CONFLICT (key)"
            " DO UPDATE SET total = total + 1, updated_at = excluded.updated_at RETURNING total",
            (key, datetime.now(UTC).isoformat()),
        ).fetchone()
        return int(row[0])

    async def remove_old_counters(self, unused_since: datetime) -> None:
        self._db.execute("DELETE FROM counters WHERE updated_at < ?", (unused_since.isoformat(),))

    async def claim_photo(self, user_id: str, photo_id: str) -> bool:
        cursor = self._db.execute("INSERT OR IGNORE INTO photos VALUES (?, ?)", (user_id, photo_id))
        return cursor.rowcount == 1

    async def release_photo(self, user_id: str, photo_id: str) -> None:
        self._db.execute("DELETE FROM photos WHERE user_id = ? AND photo_id = ?", (user_id, photo_id))
