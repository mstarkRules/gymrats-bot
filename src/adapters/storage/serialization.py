from dataclasses import asdict
from datetime import datetime
from typing import Any

from src.core.models import LoginSession, User


def user_to_dict(user: User) -> dict[str, Any]:
    data = asdict(user)
    data["code_requests"] = [moment.isoformat() for moment in user.code_requests]
    data["last_seen_at"] = user.last_seen_at.isoformat() if user.last_seen_at else None
    if user.login:
        data["login"]["started_at"] = user.login.started_at.isoformat()
    return data


def user_from_dict(data: dict[str, Any]) -> User:
    login = data["login"]
    if login:
        login = LoginSession(**{**login, "started_at": datetime.fromisoformat(login["started_at"])})
    requests = [datetime.fromisoformat(moment) for moment in data["code_requests"]]
    last_seen = data.get("last_seen_at")  # ausente em quem foi salvo antes deste campo existir
    return User(
        **{
            **data,
            "login": login,
            "code_requests": requests,
            "last_seen_at": datetime.fromisoformat(last_seen) if last_seen else None,
        }
    )
