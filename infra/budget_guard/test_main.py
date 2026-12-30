import base64
import json

import pytest
from cloudevents.http import CloudEvent
from google.iam.v1.policy_pb2 import Binding, Policy

import main

SERVICE = "projects/p/locations/l/services/bot"


class FakeClient:
    def __init__(self, *bindings: Binding) -> None:
        self.policy = Policy(bindings=bindings, etag=b"v1")
        self.saved: list[Policy] = []

    def get_iam_policy(self, request):
        assert request == {"resource": SERVICE}
        return self.policy

    def set_iam_policy(self, request):
        assert request["resource"] == SERVICE
        self.saved.append(request["policy"])


@pytest.fixture
def client(monkeypatch):
    fake = FakeClient(Binding(role=main.INVOKER, members=["allUsers"]))
    monkeypatch.setenv("SERVICE", SERVICE)
    monkeypatch.setattr(main.run_v2, "ServicesClient", lambda: fake)
    return fake


def notify(cost: float) -> None:
    data = base64.b64encode(json.dumps({"costAmount": cost, "budgetAmount": 50.0}).encode()).decode()
    attributes = {"type": "google.cloud.pubsub.topic.v1.messagePublished", "source": "test"}
    main.handle_budget(CloudEvent(attributes, {"message": {"data": data}}))


def test_keeps_the_bot_online_within_budget(client):
    notify(49.99)
    assert client.saved == []


def test_closes_once_even_with_repeated_notifications(client):
    notify(50)
    notify(51)
    assert len(client.saved) == 1
    assert list(client.saved[0].bindings) == []
    assert client.saved[0].etag == b"v1"


def test_keeps_other_permissions():
    other = Binding(role="roles/run.viewer", members=["allUsers"])
    fake = FakeClient(Binding(role=main.INVOKER, members=["allUsers", "user:ana@example.com"]), other)
    assert main.close_service(fake, SERVICE)
    assert list(fake.saved[0].bindings) == [
        Binding(role=main.INVOKER, members=["user:ana@example.com"]),
        other,
    ]
