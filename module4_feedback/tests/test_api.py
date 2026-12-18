import os
import tempfile
from pathlib import Path

# Use a temporary database and recordings folder. Set before the app is imported.
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["RECORDINGS_DIR"] = f"{_tmp}/recordings"
os.environ["GEMINI_API_KEY"] = ""

import pytest
from fastapi.testclient import TestClient

from app import config, feedback
from app.main import app

SESSION = {
    "duration_s": 245,
    "target_time_s": 240,
    "measurements": {"wpm": 168, "pause_count": 12, "avg_pause_s": 1.4,
                     "filler_per_min": 6.2, "facing_ratio": 0.72, "posture_stability": 0.81},
    "scores": {
        "pace": {"grade": "too fast", "score": 58, "rules": ["IF pace is fast THEN pace score is low"]},
        "fillers": {"grade": "some", "score": 49, "rules": []},
        "pauses": {"grade": "good", "score": 80, "rules": []},
        "eye_contact": {"grade": "fair", "score": 66, "rules": []},
        "posture": {"grade": "good", "score": 85, "rules": []},
        "readiness": 71,
    },
}


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def make_user(client, name="Aina"):
    r = client.post("/api/users", json={"name": name})
    assert r.status_code == 201
    return r.json()["id"]


def test_create_session_and_report(client):
    uid = make_user(client)
    r = client.post("/api/sessions", json={"user_id": uid, **SESSION})
    assert r.status_code == 201
    report = r.json()
    assert report["readiness"] == 71
    assert report["tips_source"] == "template"
    # weakest skill first
    assert [s["skill"] for s in report["skills"]][0] == "fillers"
    assert report["skills"][0]["measured"] == "6.2 filler words per minute"
    again = client.get(f"/api/sessions/{report['session_id']}/report")
    assert again.status_code == 200 and again.json() == report


def test_missing_parts_still_give_a_report(client):
    uid = make_user(client)
    body = {"user_id": uid,
            "measurements": {"wpm": 150},
            "scores": {"pace": {"grade": "good", "score": 80}}}
    r = client.post("/api/sessions", json=body)
    assert r.status_code == 201
    skills = {s["skill"]: s for s in r.json()["skills"]}
    assert skills["posture"]["measured"] == "not measured"
    assert skills["posture"]["score"] is None
    assert r.json()["readiness"] == 80  # fallback average when Module 3 sends none
    assert r.json()["skills"][-1]["score"] is None  # unmeasured skills come last


def test_rejects_bad_input(client):
    uid = make_user(client)
    bad = {"user_id": uid, "scores": {"pace": {"grade": "x", "score": 150}}}
    assert client.post("/api/sessions", json=bad).status_code == 422
    assert client.post("/api/sessions", json={"user_id": 99999}).status_code == 404
    assert client.get("/api/sessions/99999/report").status_code == 404


def test_progress(client):
    uid = make_user(client)
    for ready, pace in [(50, 30), (70, 60)]:
        body = {"user_id": uid, "scores": {"pace": {"grade": "g", "score": pace},
                                           "posture": {"grade": "g", "score": 90}, "readiness": ready}}
        client.post("/api/sessions", json=body)
    p = client.get(f"/api/users/{uid}/progress").json()
    assert [s["readiness"] for s in p["sessions"]] == [50, 70]
    assert p["change_in_readiness"] == 20
    assert p["weakest_skill"] == "pace"


def test_delete_session_and_recording(client):
    uid = make_user(client)
    config.RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    video = config.RECORDINGS_DIR / "a.webm"
    video.write_bytes(b"x")
    r = client.post("/api/sessions", json={"user_id": uid, "recording_path": str(video), **SESSION})
    sid = r.json()["session_id"]
    assert client.delete(f"/api/sessions/{sid}").status_code == 204
    assert not video.exists()
    assert client.get(f"/api/sessions/{sid}/report").status_code == 404


def test_delete_never_touches_files_outside_recordings_folder(client):
    uid = make_user(client)
    outside = Path(_tmp) / "keep.txt"
    outside.write_text("important")
    r = client.post("/api/sessions", json={"user_id": uid, "recording_path": str(outside), **SESSION})
    client.delete(f"/api/sessions/{r.json()['session_id']}")
    assert outside.exists()


def test_delete_all_user_data(client):
    uid = make_user(client)
    sid = client.post("/api/sessions", json={"user_id": uid, **SESSION}).json()["session_id"]
    assert client.delete(f"/api/users/{uid}/data").status_code == 204
    assert client.get(f"/api/users/{uid}/progress").status_code == 404
    assert client.get(f"/api/sessions/{sid}/report").status_code == 404


def test_gemini_prompt_has_scores_only():
    prompt = feedback.build_prompt(71, [("pace", "too fast", 58)])
    assert "Speaking pace" in prompt and "58" in prompt
    for forbidden in ["Aina", "recording", "transcript", "user_id"]:
        assert forbidden not in prompt


def test_gemini_prompt_has_earlier_readiness():
    prompt = feedback.build_prompt(77, [("pace", "good", 85)], [52, 61, 68])
    assert "Earlier overall readiness: 52, 61, 68" in prompt and "progress" in prompt
    assert "Earlier" not in feedback.build_prompt(77, [("pace", "good", 85)], [])


def test_gemini_gets_earlier_scores_but_no_name(client, monkeypatch):
    uid = make_user(client, "Siti Nurhaliza")
    other = make_user(client, "Someone Else")
    post_scores(client, other, readiness=13, pace=50)
    for readiness in (52, 61):
        post_scores(client, uid, readiness=readiness, pace=50)
    seen = []
    monkeypatch.setattr(feedback, "ask_gemini", lambda prompt: seen.append(prompt))
    post_scores(client, uid, readiness=77, pace=60)
    assert "Earlier overall readiness: 52, 61\n" in seen[0]  # not this session, not other users
    assert "Siti" not in seen[0] and "Nurhaliza" not in seen[0]


@pytest.mark.parametrize("duration, target, expected", [
    (240, 240, "You finished on time."),
    (264, 240, "You finished on time."),  # exactly 10% over
    (50, 60, "You finished on time."),  # 10 s is always allowed
    (100, 120, "You finished 20 s early."),
    (150, 120, "You went 30 s over the time you set."),
    (235, 300, "You finished 1 min 5 s early."),
    (420, 300, "You went 2 min over the time you set."),
    (None, 240, None),
    (240, None, None),
])
def test_time_note(client, duration, target, expected):
    uid = make_user(client)
    body = {"user_id": uid, "duration_s": duration, "target_time_s": target}
    assert client.post("/api/sessions", json=body).json()["time_note"] == expected


def post_scores(client, uid, readiness=50, **scores):
    body = {"user_id": uid, "scores": {"readiness": readiness,
                                       **{k: {"grade": "g", "score": v} for k, v in scores.items()}}}
    r = client.post("/api/sessions", json=body)
    assert r.status_code == 201
    return r.json()


def trends(report):
    return {s["skill"]: s["trend"] for s in report["skills"]}


def test_trend_up_down_same_none(client):
    uid = make_user(client)
    first = post_scores(client, uid, pace=41, fillers=70, pauses=60)
    assert set(trends(first).values()) == {None}
    post_scores(client, uid, pace=90, fillers=90, pauses=90)  # only the first earlier score counts
    t = trends(post_scores(client, uid, pace=62, fillers=62, pauses=64, posture=80))
    assert t["pace"] == "Up 21 points since your first session (41 to 62)."
    assert t["fillers"] == "Down 8 points since your first session (70 to 62). Worth a look."
    assert t["pauses"] == "About the same as your first session."
    assert t["posture"] is None  # scored now, but never before
    assert t["eye_contact"] is None  # not scored


def test_trend_of_old_report_ignores_later_sessions(client):
    uid = make_user(client)
    first = post_scores(client, uid, pace=40)
    second = post_scores(client, uid, pace=50)
    post_scores(client, uid, pace=95)
    for old in (first, second):
        assert client.get(f"/api/sessions/{old['session_id']}/report").json() == old
    assert trends(first)["pace"] is None
    assert trends(second)["pace"] == "Up 10 points since your first session (40 to 50)."


def test_gemini_failure_uses_templates(client, monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "fake-key")
    monkeypatch.setattr(config, "GEMINI_TIMEOUT_S", 0.5)

    def boom(*a, **k):
        raise RuntimeError("network down")

    monkeypatch.setattr(feedback.httpx, "post", boom)
    uid = make_user(client)
    r = client.post("/api/sessions", json={"user_id": uid, **SESSION})
    assert r.status_code == 201 and r.json()["tips_source"] == "template"


def test_gemini_success_is_used(client, monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "fake-key")

    class Resp:
        def raise_for_status(self): pass
        def json(self):
            text = "Good effort overall.\n- Slow down a little.\n- Replace fillers with pauses."
            return {"candidates": [{"content": {"parts": [{"text": text}]}}]}

    seen = {}

    def fake_post(url, headers, json, timeout):
        seen["body"] = str(json)
        return Resp()

    monkeypatch.setattr(feedback.httpx, "post", fake_post)
    uid = make_user(client, "Siti Nurhaliza")
    r = client.post("/api/sessions", json={"user_id": uid, "recording_path": "/x/y.webm", **SESSION}).json()
    assert r["tips_source"] == "gemini"
    assert r["summary"] == "Good effort overall."
    assert r["ai_tips"] == ["Slow down a little.", "Replace fillers with pauses."]
    assert "Siti" not in seen["body"] and "y.webm" not in seen["body"]


def test_home_page_is_served(client):
    r = client.get("/")
    assert r.status_code == 200 and "ReadyTalk" in r.text
