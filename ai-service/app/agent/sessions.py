"""Conversation sessions (memory or SQLite). Keys include farm and caller identity."""
from __future__ import annotations

import hashlib
import sqlite3
import time
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

MAX_TURNS = 12


class PendingAction(BaseModel):
    actionId: str
    type: str
    args: dict
    summary: str
    token: str
    createdAt: float
    expiresAt: float
    status: str = "pending"
    asked: bool = True  # was the latest assistant message this proposal?


class Session(BaseModel):
    key: str
    farmId: int
    language: str | None = None
    turns: list[dict[str, str]] = []
    summary: str = ""
    pending: PendingAction | None = None
    updatedAt: float = 0.0

    def add(self, user: str, assistant: str) -> None:
        self.turns += [{"role": "user", "content": user}, {"role": "assistant", "content": assistant}]
        overflow = self.turns[:-MAX_TURNS]
        if overflow:
            asked = "; ".join(t["content"][:60] for t in overflow if t["role"] == "user")
            self.summary = f"{self.summary}; {asked}".strip("; ")[-500:]
            self.turns = self.turns[-MAX_TURNS:]


def session_key(session_id: str, farm_id: int, identity: str | None) -> str:
    who = hashlib.sha256((identity or "").encode()).hexdigest()[:12]
    return f"{session_id}|{farm_id}|{who}"


class Store(Protocol):
    def get(self, key: str) -> Session | None: ...
    def save(self, session: Session) -> None: ...
    def delete(self, key: str) -> None: ...
    def keys_for(self, session_id: str) -> list[str]: ...


class MemoryStore:
    def __init__(self, ttl_min: int) -> None:
        self.ttl = ttl_min * 60
        self._data: dict[str, str] = {}

    def get(self, key: str) -> Session | None:
        raw = self._data.get(key)
        session = Session.model_validate_json(raw) if raw else None
        if session and time.time() - session.updatedAt > self.ttl:
            self.delete(key)
            return None
        return session

    def save(self, session: Session) -> None:
        session.updatedAt = time.time()
        self._data[session.key] = session.model_dump_json()
        if len(self._data) > 2000:
            self._data.pop(next(iter(self._data)))

    def delete(self, key: str) -> None:
        self._data.pop(key, None)

    def keys_for(self, session_id: str) -> list[str]:
        return [k for k in self._data if k.split("|")[0] == session_id]


class SQLiteStore(MemoryStore):
    def __init__(self, path: Path, ttl_min: int) -> None:
        super().__init__(ttl_min)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS s(k TEXT PRIMARY KEY, v TEXT)")
        self._data = dict(self.db.execute("SELECT k, v FROM s").fetchall())

    def save(self, session: Session) -> None:
        super().save(session)
        with self.db:
            self.db.execute("REPLACE INTO s VALUES (?, ?)", (session.key, self._data[session.key]))

    def delete(self, key: str) -> None:
        super().delete(key)
        with self.db:
            self.db.execute("DELETE FROM s WHERE k = ?", (key,))
