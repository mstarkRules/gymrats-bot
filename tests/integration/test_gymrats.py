"""Cliente do GymRats contra uma API falsa: confere o formato exato das chamadas."""

import json

import httpx
import pytest

from src.adapters.gymrats import GymRatsClient
from src.core.errors import WorkoutTrackerError
from src.core.models import Account, Workout
from tests.fakes import SENT_AT

WORKOUT = Workout("Bora!", 55, "Corrida", 30, 5.0, "cansado")


class FakeApi:
    def __init__(self) -> None:
        self.requests: dict[str, httpx.Request] = {}
        self.overrides: dict[str, httpx.Response | Exception] = {}
        self.data = {
            "/api/accounts/email_confirmation": {"nonce": "N"},
            "/api/accounts/sign_in": {"token": "T", "full_name": "Ana"},
            "/api/account": {"full_name": "Ana", "email": "ana@example.com", "token": "novo"},
            "/api/challenges/": [{"id": 7, "name": "Gym test"}],
            "/api/media_content": {"upload_url": "https://s3.test/up", "eventual_read_url": "https://cdn/x"},
        }

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.requests[path] = request
        override = self.overrides.get(path)
        if isinstance(override, Exception):
            raise override
        return override or httpx.Response(200, json={"status": "success", "data": self.data.get(path, {})})

    def body(self, path: str) -> dict:
        return json.loads(self.requests[path].content)


@pytest.fixture
def api() -> FakeApi:
    return FakeApi()


@pytest.fixture
async def client(api):
    async with httpx.AsyncClient(transport=httpx.MockTransport(api)) as http:
        yield GymRatsClient(http)


async def publish(client):
    await client.publish("T", 7, WORKOUT, b"jpg", (10, 20), SENT_AT)


async def test_account(client, api):
    assert await client.get_account("T") == Account("Ana", "ana@example.com")
    assert api.requests["/api/account"].headers["Authorization"] == "T"


async def test_login(client, api):
    assert await client.request_login_code("ana@example.com") == "N"
    assert await client.sign_in("N", "123456") == ("T", "Ana")
    assert api.body("/api/accounts/sign_in") == {
        "nonce": "N",
        "token": "123456",
        "region_code": "BR",
        "language_locale": "pt-BR",
    }


async def test_list_groups(client, api):
    assert await client.list_groups("T") == {7: "Gym test"}
    assert api.requests["/api/challenges/"].headers["authorization"] == "T"


async def test_publish(client, api):
    await publish(client)
    body = api.body("/api/workouts")
    assert (body["title"], body["description"], body["challenges"]) == ("Bora!", "cansado", [7])
    assert body["occurred_at"] == "2026-12-29T15:00:00.000000"
    assert body["media"][0]["url"] == "https://cdn/x"
    activity = body["workout_activities"][0]
    assert (activity["platform_activity_id"], activity["duration_millis"]) == (55, 1_800_000)
    assert activity["distance"] == "5.0"


async def test_token_is_not_sent_to_storage(client, api):
    await publish(client)
    assert "authorization" not in api.requests["/up"].headers


async def test_refusal_carries_status_and_detail(client, api):
    api.overrides["/api/workouts/validate"] = httpx.Response(422, json={"status": "failure", "error": "não"})
    with pytest.raises(WorkoutTrackerError) as raised:
        await publish(client)
    assert (raised.value.status, raised.value.detail, raised.value.uncertain) == (422, "não", False)
    assert "/api/workouts" not in api.requests


@pytest.mark.parametrize(
    "failure", [httpx.ReadTimeout("x"), httpx.Response(502), httpx.Response(200, text="<html>")]
)
async def test_unclear_answer_when_publishing_is_uncertain(client, api, failure):
    api.overrides["/api/workouts"] = failure
    with pytest.raises(WorkoutTrackerError) as raised:
        await publish(client)
    assert raised.value.uncertain


async def test_storage_refusal_is_not_an_expired_login(client, api):
    api.overrides["/up"] = httpx.Response(401)
    with pytest.raises(WorkoutTrackerError) as raised:
        await publish(client)
    assert raised.value.status is None
