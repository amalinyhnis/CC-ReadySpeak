"""Accounts, sign in and profile. Uses the temporary database set up in test_api.py."""
import uuid

import pytest
from sqlalchemy import select

from tests.test_api import SESSION, client, make_user  # noqa: F401  (sets the environment first)

from app import auth, config, models
from app.database import SessionLocal

PASSWORD = "correct horse"


def new_email():
    return f"{uuid.uuid4().hex}@example.com"


def register(client, email=None, password=PASSWORD, name="Aina"):
    return client.post("/api/auth/register", json={"name": name, "email": email or new_email(), "password": password})


def login(client, email, password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_register_and_login(client):
    email = new_email()
    r = register(client, email.upper())
    assert r.status_code == 201
    assert r.json() == {"id": r.json()["id"], "name": "Aina", "email": email}  # and no password_hash
    ok = login(client, f" {email.title()} ")
    assert ok.status_code == 200 and ok.json() == r.json()


def test_register_rejects_duplicates_and_bad_input(client):
    email = new_email()
    assert register(client, email).status_code == 201
    assert register(client, email.upper()).status_code == 409
    for bad in ({"password": "short12"}, {"password": "x" * 129}, {"email": "not-an-email"}, {"name": "   "}):
        assert register(client, **bad).status_code == 422
    assert register(client, password="x" * 8).status_code == 201


def test_errors_do_not_repeat_the_password(client):
    assert "s3cret" not in register(client, password="s3cret").text
    missing_name = client.post("/api/auth/register", json={"email": new_email(), "password": "s3cret-long"})
    assert missing_name.status_code == 422 and "s3cret" not in missing_name.text


def test_wrong_password_and_unknown_email_look_the_same(client):
    email = new_email()
    register(client, email)
    answers = [login(client, email, "wrong password"), login(client, new_email()), login(client, "", "")]
    assert [a.status_code for a in answers] == [401, 401, 401]
    assert all(a.json() == {"detail": "Wrong email or password."} for a in answers)


def test_user_without_password_cannot_sign_in(client):
    uid, email = make_user(client), new_email()
    assert client.patch(f"/api/users/{uid}", json={"email": email}).status_code == 200
    for password in ("", "None", PASSWORD):
        assert login(client, email, password).status_code == 401


def test_password_is_stored_hashed_and_never_returned(client):
    email = new_email()
    uid = register(client, email).json()["id"]
    with SessionLocal() as db:
        stored = db.scalar(select(models.User.password_hash).where(models.User.id == uid))
    salt, digest = stored.split("$")
    assert PASSWORD not in stored and len(bytes.fromhex(salt)) == 16
    assert auth.hash_password(PASSWORD) != stored  # random salt
    answers = [login(client, email), client.get(f"/api/users/{uid}"),
               client.patch(f"/api/users/{uid}", json={"name": "B"}), client.get(f"/api/users/{uid}/progress"),
               client.get("/openapi.json")]
    for a in answers:
        assert a.status_code == 200 and "password_hash" not in a.text and digest not in a.text


def test_get_user(client):
    account = register(client).json()
    r = client.get(f"/api/users/{account['id']}")
    assert r.status_code == 200
    assert {k: r.json()[k] for k in ("id", "name", "email")} == account
    assert r.json()["created_at"].endswith("Z")
    old = client.get(f"/api/users/{make_user(client)}")  # made without an email
    assert old.status_code == 200 and old.json()["email"] is None
    assert client.get("/api/users/99999").status_code == 404


def test_patch_user(client):
    taken = new_email()
    register(client, taken)
    email = new_email()
    url = f"/api/users/{register(client, email).json()['id']}"
    r = client.patch(url, json={"name": " Siti "})
    assert r.status_code == 200 and r.json()["name"] == "Siti" and r.json()["email"] == email
    changed = new_email()
    r = client.patch(url, json={"email": changed.upper()})
    assert r.json()["email"] == changed and r.json()["name"] == "Siti"
    assert client.patch(url, json={"email": taken}).status_code == 409
    for bad in ({"email": "nope"}, {"email": "a@b"}, {"name": ""}, {"name": "x" * 101}, {"name": None}):
        assert client.patch(url, json=bad).status_code == 422
    assert client.get(url).json()["email"] == changed  # the failed changes were not saved
    assert client.patch(url, json={"email": None}).json()["email"] is None
    assert client.patch("/api/users/99999", json={"name": "x"}).status_code == 404


@pytest.mark.parametrize("on", [True, False])
def test_demo_mode(client, monkeypatch, on):
    monkeypatch.setattr(config, "DEMO_MODE", on)
    r = client.get("/api/demo")
    if on:
        assert r.status_code == 200
        assert r.json() == {"email": config.DEMO_EMAIL, "password": config.DEMO_PASSWORD}
    else:
        assert r.status_code == 404 and config.DEMO_PASSWORD not in r.text


def test_seeded_demo_user_can_sign_in(client):
    from scripts import seed_demo
    seed_demo.main()
    seed_demo.main()  # a second run adds nothing
    r = login(client, config.DEMO_EMAIL, config.DEMO_PASSWORD)
    assert r.status_code == 200
    sessions = client.get(f"/api/users/{r.json()['id']}/progress").json()["sessions"]
    assert [s["readiness"] for s in sessions] == [52, 61, 68, 77]


def test_delete_all_data_removes_the_account(client):
    email = new_email()
    uid = register(client, email).json()["id"]
    sid = client.post("/api/sessions", json={"user_id": uid, **SESSION}).json()["session_id"]
    assert client.delete(f"/api/users/{uid}/data").status_code == 204
    assert client.get(f"/api/users/{uid}").status_code == 404
    assert client.get(f"/api/sessions/{sid}/report").status_code == 404
    assert login(client, email).status_code == 401
    assert register(client, email).status_code == 201  # the email is free again
