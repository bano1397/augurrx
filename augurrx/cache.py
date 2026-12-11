"""Response cache. Every cached value keeps the time it was fetched, so the UI can
say "served from cache captured at <time>" instead of pretending it is live."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol


class Cache(Protocol):
    def get(self, key: str) -> dict | None: ...
    def set(self, key: str, value: dict) -> None: ...


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class MemoryCache:
    def __init__(self) -> None:
        self._d: dict[str, dict] = {}

    def get(self, key: str) -> dict | None:
        return self._d.get(key)

    def set(self, key: str, value: dict) -> None:
        self._d[key] = {**value, "_fetched_at": value.get("_fetched_at", _now())}


class FileCache:
    """One JSON file per key under a directory (local development and snapshots)."""

    def __init__(self, root: str | os.PathLike) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        return self.root / (hashlib.sha256(key.encode()).hexdigest()[:32] + ".json")

    def get(self, key: str) -> dict | None:
        p = self._path(key)
        if not p.exists():
            return None
        return json.loads(p.read_text())

    def set(self, key: str, value: dict) -> None:
        value = {**value, "_key": key, "_fetched_at": value.get("_fetched_at", _now())}
        self._path(key).write_text(json.dumps(value))
