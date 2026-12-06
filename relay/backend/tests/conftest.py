import os
import tempfile

# Must be set before the app is imported: each test session gets a fresh database.
os.environ["RELAY_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

PASSWORDS = {"dewi": "dewi-pass-1", "arif": "arif-pass-2", "maya": "maya-pass-3",
             "bima": "bima-pass-4", "admin": "admin-pass-5"}


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def auth(client):
    """auth("dewi") -> headers for that seed user."""
    cache: dict[str, dict] = {}

    def headers(name: str) -> dict:
        if name not in cache:
            r = client.post("/auth/login", json={"email": f"{name}@relay.test",
                                                 "password": PASSWORDS[name]})
            cache[name] = {"Authorization": f"Bearer {r.json()['token']}"}
        return cache[name]

    return headers
