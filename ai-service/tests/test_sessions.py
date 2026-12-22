from __future__ import annotations

import time

from app.agent.sessions import MAX_TURNS, MemoryStore, Session, SQLiteStore, session_key


async def test_sessions_are_isolated_by_id_farm_and_identity(chat, client):
    await chat("Start the onion zone for 30 minutes.", session="a")
    r = await chat("yes", session="b", language="en")
    assert r["reply"].startswith("There is nothing")
    agent = client.app.state.services.agent  # type: ignore[attr-defined]
    assert len({session_key("s", 1, "Bearer x"), session_key("s", 2, "Bearer x"), session_key("s", 1, "Bearer y"),
                session_key("s", 1, None)}) == 4
    assert len(agent.store.keys_for("a")) == 1


async def test_pending_action_does_not_cross_identity(client):
    body = {"sessionId": "shared", "farmId": 1, "message": "Start the onion zone for 30 minutes.", "language": "en"}
    await client.post("/v1/chat", json=body, headers={"Authorization": "Bearer alice"})
    r = (await client.post("/v1/chat", json={**body, "message": "yes"}, headers={"Authorization": "Bearer bob"})).json()
    assert r["reply"].startswith("There is nothing")


def test_history_is_trimmed_with_rolling_summary():
    s = Session(key="k", farmId=1)
    for i in range(20):
        s.add(f"question {i}", f"answer {i}")
    assert len(s.turns) == MAX_TURNS and s.turns[-2]["content"] == "question 19"
    assert "question 0" in s.summary and len(s.summary) <= 500


def test_memory_ttl():
    store = MemoryStore(ttl_min=1)
    s = Session(key="k|1|x", farmId=1)
    store.save(s)
    assert store.get("k|1|x") is not None
    s2 = store.get("k|1|x")
    s2.updatedAt = time.time() - 120
    store._data["k|1|x"] = s2.model_dump_json()
    assert store.get("k|1|x") is None


def test_sqlite_store_persists_and_deletes(tmp_path):
    path = tmp_path / "s.sqlite"
    a = SQLiteStore(path, 60)
    s = Session(key="id|1|w", farmId=1, language="mr")
    s.add("hi", "hello")
    a.save(s)
    b = SQLiteStore(path, 60)
    assert b.get("id|1|w").language == "mr" and b.keys_for("id") == ["id|1|w"]
    b.delete("id|1|w")
    assert SQLiteStore(path, 60).get("id|1|w") is None


async def test_dev_session_routes_hide_secrets_and_are_dev_only(client, chat):
    await chat("Start the onion zone for 30 minutes.", session="dbg")
    body = (await client.get("/v1/sessions/dbg")).json()
    assert body["sessions"] and "token" not in str(body)
    assert (await client.delete("/v1/sessions/dbg")).json() == {"deleted": 1}
    client.app.state.services.settings.app_env = "prod"  # type: ignore[attr-defined]
    assert (await client.get("/v1/sessions/dbg")).status_code == 404
