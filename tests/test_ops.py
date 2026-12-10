"""Running the site: health tells whether the model answers, sign-in limits, the session cookie, photo size."""
import asyncio
import io
import os

import pytest

os.environ["PORTLENS_AUTOSTART"] = "0"

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from core import auth  # noqa: E402
from core.common import DomainError  # noqa: E402


@pytest.fixture
def app(tmp_path):
    a = main.create_app(tmp_path / "ops.rl")
    auth.create_user(a.state.db, "tech1", "tech1-password", "technician")
    auth.create_user(a.state.db, "tech2", "tech2-password", "technician")
    yield a
    a.state.db.close()


def test_health_asks_the_model_server_and_remembers_the_answer(app, monkeypatch):
    calls = []

    class Answer:
        status = 200
        __enter__ = lambda s: s  # noqa: E731
        __exit__ = lambda s, *x: None  # noqa: E731

    def fake(req, timeout):
        calls.append(req.full_url)
        return Answer()

    main._model_seen.clear()
    monkeypatch.delenv("PORTLENS_VLM_URL", raising=False)
    v = TestClient(app).get("/api/health").json()["view"]
    assert v["vlm"] is False and v["model_answers"] is False and "meaning_search" in v and v["ready"] is True
    monkeypatch.setenv("PORTLENS_VLM_URL", "http://model.invalid")
    monkeypatch.setattr(main.urllib.request, "urlopen", fake)
    for _ in range(3):
        assert TestClient(app).get("/api/health").json()["view"]["model_answers"] is True
    assert calls == ["http://model.invalid/v1/models"]  # asked once, then remembered


def test_health_says_so_when_the_model_server_does_not_answer(app, monkeypatch):
    def down(req, timeout):
        raise OSError("refused")

    main._model_seen.clear()
    monkeypatch.setenv("PORTLENS_VLM_URL", "http://model.invalid")
    monkeypatch.setattr(main.urllib.request, "urlopen", down)
    v = TestClient(app).get("/api/health").json()["view"]
    assert v["vlm"] is True and v["model_answers"] is False


def test_too_many_failed_sign_ins_are_refused_for_a_while(app, monkeypatch):
    monkeypatch.setenv("PORTLENS_LOGIN_MAX_FAILS", "2")
    monkeypatch.setenv("PORTLENS_LOGIN_MAX_FAILS_PER_ADDRESS", "3")
    c = TestClient(app)
    for _ in range(2):
        assert c.post("/api/login", json={"username": "tech1", "password": "wrong-pass"}).status_code == 403
    r = c.post("/api/login", json={"username": "tech1", "password": "tech1-password"})  # right, but locked
    assert r.status_code == 429 and r.json()["message"].startswith("Too many sign-in attempts.")
    assert c.post("/api/login", json={"username": "tech2", "password": "wrong-pass"}).status_code == 403
    # the address has now failed 3 times: another name from it is refused too
    assert c.post("/api/login", json={"username": "tech2", "password": "tech2-password"}).status_code == 429
    monkeypatch.setenv("PORTLENS_LOGIN_WINDOW_SECONDS", "0")  # the window has passed
    assert c.post("/api/login", json={"username": "tech1", "password": "tech1-password"}).status_code == 200


def test_session_cookie_is_secure_only_over_https(app, monkeypatch):
    body = {"username": "tech1", "password": "tech1-password"}
    plain = TestClient(app).post("/api/login", json=body).headers["set-cookie"]
    assert "HttpOnly" in plain and "SameSite=strict" in plain and "Secure" not in plain
    https = TestClient(app, base_url="https://testserver").post("/api/login", json=body).headers["set-cookie"]
    assert "Secure" in https and "HttpOnly" in https
    monkeypatch.setenv("PORTLENS_HTTPS", "1")  # behind an https proxy the app itself sees http
    assert "Secure" in TestClient(app).post("/api/login", json=body).headers["set-cookie"]


def test_photo_reading_stops_as_soon_as_it_is_too_big():
    class Upload:
        def __init__(self, size):
            self.f, self.reads = io.BytesIO(b"x" * size), 0

        async def read(self, n=-1):
            self.reads += 1
            return self.f.read(n)

    big = Upload(main.PHOTO_LIMIT * 3)
    with pytest.raises(DomainError) as e:
        asyncio.run(main.read_photo(big))
    assert e.value.message == "Please use a JPEG or PNG photo under 10 MB." and big.reads <= 11
    assert asyncio.run(main.read_photo(Upload(5))) == b"xxxxx"


def test_too_big_photo_is_refused_with_a_plain_sentence(app, monkeypatch):
    monkeypatch.setenv("PORTLENS_VLM_URL", "http://model.invalid")
    c = TestClient(app)
    c.post("/api/login", json={"username": "tech1", "password": "tech1-password"})
    r = c.post("/api/triage/photo?asset_id=anything",
               files={"file": ("p.jpg", b"x" * (main.PHOTO_LIMIT + 1), "image/jpeg")})
    assert r.status_code == 422 and r.json() == {"message": "Please use a JPEG or PNG photo under 10 MB."}
