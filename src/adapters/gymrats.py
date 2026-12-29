"""Cliente da API privada do GymRats, que pode mudar sem aviso."""

from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

import httpx

from src.core.errors import WorkoutTrackerError
from src.core.models import Account, Workout

BASE_URL = "https://www.gymrats.app/api"
USER_AGENT = "gymrats-bot/0.1"
LOCALE, REGION = "pt-BR", "BR"
PUBLISH_STEP = "publicar"


class GymRatsClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def request_login_code(self, email: str) -> str:
        step = "pedir código"
        data = await self._call(
            "POST", "/accounts/email_confirmation", step, body={"email": email, "locale": LOCALE}
        )
        return _require(data, "nonce", step)

    async def sign_in(self, nonce: str, code: str) -> tuple[str, str]:
        step = "login"
        body = {"nonce": nonce, "token": code, "region_code": REGION, "language_locale": LOCALE}
        data = await self._call("POST", "/accounts/sign_in", step, body=body)
        return _require(data, "token", step), data.get("full_name") or "(sem nome)"

    async def get_account(self, token: str) -> Account:
        step = "conta"
        data = await self._call("GET", "/account", step, token=token)
        return Account(data.get("full_name") or "(sem nome)", _require(data, "email", step))

    async def list_groups(self, token: str) -> dict[int, str]:
        step = "grupos"
        data = await self._call("GET", "/challenges/", step, token=token)
        if not isinstance(data, list):
            raise WorkoutTrackerError(step, 200, "formato inesperado")
        return {group["id"]: group.get("name") or "(sem nome)" for group in data}

    async def publish(
        self,
        token: str,
        group_id: int,
        workout: Workout,
        image: bytes,
        size: tuple[int, int],
        occurred_at: datetime,
    ) -> None:
        moment = occurred_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")
        media = {
            "url": "pending",
            "thumbnail_url": "pending",
            "medium_type": "image/jpg",
            "width": size[0],
            "height": size[1],
            "source": "library",
            "exif_datetime": None,  # os canais removem o EXIF: a data da foto é desconhecida
        }
        body = {
            "title": workout.title,
            "description": workout.description,
            "profile": True,
            "occurred_at": moment,
            "challenges": [group_id],
            "media": [media],
            "workout_activities": [],
            "timezone": "GMT",
        }
        await self._call("POST", "/workouts/validate", "validar", token=token, version="3", body=body)

        media["url"] = media["thumbnail_url"] = await self._upload(token, image)
        activity: dict[str, Any] = {
            "start_time": moment,
            "platform_activity_id": workout.activity_id,
            "challenge_activity_types": {},
            "duration_millis": workout.minutes * 60_000,
        }
        if workout.distance_km is not None:
            activity["distance"] = str(workout.distance_km)
        body["workout_activities"] = [activity]
        await self._call("POST", "/workouts", PUBLISH_STEP, token=token, version="2", body=body)

    async def _upload(self, token: str, image: bytes) -> str:
        """Envia a foto e devolve o endereço de leitura."""
        step = "criar mídia"
        urls = await self._call(
            "POST", "/media_content", step, token=token, version="2", body={"content_type": "image/jpg"}
        )
        upload_url, read_url = _require(urls, "upload_url", step), _require(urls, "eventual_read_url", step)
        step = "enviar foto"
        if urlparse(upload_url).scheme != "https":
            raise WorkoutTrackerError(step, 200, "endereço sem HTTPS")
        headers = {"Content-Type": "image/jpg", "User-Agent": USER_AGENT}  # sem o token: é outro servidor
        try:
            response = await self._http.put(upload_url, content=image, headers=headers)
        except httpx.HTTPError as error:
            raise WorkoutTrackerError(step) from error
        if not response.is_success:
            # Um 401/403 aqui é do armazenamento, não do login do usuário.
            raise WorkoutTrackerError(step, detail=f"armazenamento respondeu {response.status_code}")
        return read_url

    async def _call(
        self,
        method: str,
        path: str,
        step: str,
        *,
        token: str | None = None,
        version: str | None = None,
        body: dict[str, Any] | None = None,
    ) -> Any:
        """Uma tentativa só: repetir um POST poderia duplicar o check-in."""
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        if token:
            headers["Authorization"] = token  # token cru, sem "Bearer"
        if version:
            headers["api-version"] = version
        publishing = step == PUBLISH_STEP
        try:
            response = await self._http.request(method, BASE_URL + path, headers=headers, json=body)
        except httpx.HTTPError as error:
            raise WorkoutTrackerError(step, uncertain=publishing) from error
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if not response.is_success or not isinstance(payload, dict) or payload.get("status") == "failure":
            detail = payload.get("error") if isinstance(payload, dict) else ""
            # Erro 5xx ou resposta ilegível com 200: não dá para saber se publicou.
            unclear = response.status_code >= 500 or (response.is_success and payload is None)
            raise WorkoutTrackerError(
                step, response.status_code, str(detail or "")[:200], uncertain=publishing and unclear
            )
        return payload.get("data", payload)


def _require(data: Any, field: str, step: str) -> str:
    value = data.get(field) if isinstance(data, dict) else None
    if not value:
        raise WorkoutTrackerError(step, 200, f"resposta sem o campo {field}")
    return value
