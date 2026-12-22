"""Disk cache for synthesised audio with a size cap."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path


class AudioCache:
    def __init__(self, directory: Path, cap_mb: int) -> None:
        self.directory, self.cap = directory, cap_mb * 1024 * 1024

    def _path(self, *parts: str) -> Path:
        return self.directory / hashlib.sha256("\x1f".join(parts).encode()).hexdigest()

    def get(self, *parts: str) -> bytes | None:
        path = self._path(*parts)
        if not path.exists():
            return None
        os.utime(path)
        return path.read_bytes()

    def put(self, audio: bytes, *parts: str) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        self._path(*parts).write_bytes(audio)
        files = sorted(self.directory.iterdir(), key=lambda p: p.stat().st_mtime)
        total = sum(p.stat().st_size for p in files)
        while total > self.cap and files:
            oldest = files.pop(0)
            total -= oldest.stat().st_size
            oldest.unlink(missing_ok=True)
