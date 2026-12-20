"""Checks that main.py serves every page and the API. Run from the project root: python -m pytest -q tests"""
import os
import tempfile

# Use a temporary database and recordings folder. Set before the app is imported.
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["RECORDINGS_DIR"] = f"{_tmp}/recordings"
os.environ["GEMINI_API_KEY"] = ""

import pytest
from fastapi.testclient import TestClient

from main import PAGES, app


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.mark.parametrize("path, text", [
    ("/", "Sign in"),
    ("/analyse", "Analysing your presentation"),
    ("/progress", "Your speaking progress"),
    ("/settings", "Settings"),
])
def test_pages(client, path, text):
    r = client.get(path)
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert text in r.text and "/shared/nav.js" in r.text


def test_every_page_is_tested():
    assert set(PAGES) == {"/", "/analyse", "/progress", "/settings"}


@pytest.mark.parametrize("path", [
    "/shared/nav.js", "/shared/style.css", "/module2/analysing.js",
    "/module4/login.js", "/module4/app.js", "/module4/common.js", "/module4/settings.js", "/module4/report.css",
])
def test_files_the_pages_use(client, path):
    assert client.get(path).status_code == 200


def test_api_and_hidden_input(client):
    r = client.post("/api/auth/register", json={"name": "Aina", "email": "aina@example.com", "password": "s3cret-pass"})
    assert r.status_code == 201
    uid = r.json()["id"]
    assert client.get(f"/api/users/{uid}/progress").status_code == 200
    bad = client.post("/api/auth/register", json={"name": "A", "email": "nope", "password": "s3cret-pass"})
    assert bad.status_code == 422 and "s3cret-pass" not in bad.text  # the error never repeats the input
    assert client.get("/api/sessions/7/status").json()["report_url"] == "/progress?session_id=7"
