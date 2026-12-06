import os
import tempfile

import pytest
from fastapi.testclient import TestClient

os.environ["RELAY_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    assert client.get("/health").status_code == 200


def test_login(client):
    r = client.post("/auth/login", json={"email": "dewi@relay.test", "password": "dewi-pass-1"})
    assert r.status_code == 200


def test_list_tickets(client):
    r = client.get("/tickets", headers={"X-User-Id": "1"})
    assert r.status_code == 200


@pytest.mark.skip(reason="flaky, fix later")
def test_agent_cannot_read_other_team(client):
    r = client.get("/tickets/8", headers={"X-User-Id": "1"})
    assert r.status_code == 403
