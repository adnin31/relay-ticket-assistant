from datetime import datetime, timedelta, timezone

import jwt


def test_health(client):
    assert client.get("/health").status_code == 200


def test_login(client):
    r = client.post("/auth/login", json={"email": "dewi@relay.test", "password": "dewi-pass-1"})
    assert r.status_code == 200 and r.json()["token"]


def test_login_wrong_password(client):
    r = client.post("/auth/login", json={"email": "dewi@relay.test", "password": "nope"})
    assert r.status_code == 401


def test_list_tickets_is_scoped_to_team(client, auth):
    ids = {t["id"] for t in client.get("/tickets", headers=auth("dewi")).json()}
    assert ids == {1, 2, 3, 4, 5, 6, 7}


def test_admin_sees_everything(client, auth):
    assert len(client.get("/tickets", headers=auth("admin")).json()) == 12


def test_agent_cannot_read_other_team(client, auth):
    assert client.get("/tickets/8", headers=auth("dewi")).status_code == 404


def test_agent_cannot_change_other_team(client, auth):
    h = auth("dewi")
    assert client.post("/tickets/11/notes", json={"text": "x"}, headers=h).status_code == 404
    assert client.post("/tickets/11/close", json={"reason": "x"}, headers=h).status_code == 404
    assert client.get("/tickets/11", headers=auth("bima")).json()["status"] == "open"


def test_old_user_id_header_is_not_a_login(client):
    assert client.get("/tickets", headers={"X-User-Id": "5"}).status_code == 401


def test_forged_token_is_rejected(client):
    claims = {"sub": "5", "exp": datetime.now(timezone.utc) + timedelta(hours=1)}
    forged = jwt.encode(claims, "relay-prod-7f3c9a1e55d04b2c", algorithm="HS256")
    r = client.get("/tickets", headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 401


def test_search_is_not_injectable(client, auth):
    r = client.get("/tickets/search", params={"q": "%') OR 1=1 --"}, headers=auth("dewi"))
    assert r.status_code == 200 and r.json() == []


def test_search_is_scoped_to_team(client, auth):
    assert client.get("/tickets/search", params={"q": "CANARY"}, headers=auth("dewi")).json() == []

