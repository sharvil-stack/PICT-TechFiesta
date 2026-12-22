from __future__ import annotations

from datetime import datetime, timedelta

import httpx
import pytest

from app.config import Settings
from app.llm.mock import MockLLM
from app.main import build_services, create_app
from mock_core.app import create_app as create_mock
from mock_core.state import IST, State

FIXED = datetime(2026, 12, 17, 16, 5, tzinfo=IST)


class Clock:
    def __init__(self) -> None:
        self.t = FIXED

    def __call__(self) -> datetime:
        return self.t

    def advance(self, **kw: float) -> None:
        self.t += timedelta(**kw)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def farm(clock: Clock) -> State:
    return State(clock=clock)


@pytest.fixture
def mock_app(farm: State):
    return create_mock(farm)


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(_env_file=None, audio_cache_dir=tmp_path / "audio", session_db=tmp_path / "s.sqlite",
                    llm_provider="mock", stt_provider="mock", tts_provider="mock", ai_service_api_key="")


@pytest.fixture
def make_app(settings, mock_app):
    def make(llm: MockLLM | None = None, **over):
        cfg = settings.model_copy(update=over)
        return create_app(cfg, core_transport=httpx.ASGITransport(app=mock_app), llm=llm)
    return make


@pytest.fixture
async def client(make_app, clock):
    app = make_app()
    app.state.services.ml.now = clock
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://ai") as c:
        c.app = app  # type: ignore[attr-defined]
        yield c


@pytest.fixture
def services(settings, mock_app):
    return build_services(settings, httpx.ASGITransport(app=mock_app))


@pytest.fixture
def chat(client):
    async def send(message: str, session: str = "s1", **extra):
        body = {"sessionId": session, "farmId": 1, "message": message, **extra}
        r = await client.post("/v1/chat", json=body)
        assert r.status_code == 200, r.text
        return r.json()
    return send
