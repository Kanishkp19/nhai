"""Disk cache keyed by sha256 of the full request."""
from __future__ import annotations

import hashlib
from pathlib import Path


def make_key(task: str, prompt: str, model: str, schema_name: str, prompt_version: str) -> str:
    """Stable cache key."""
    return hashlib.sha256("\x1f".join([task, prompt, model, schema_name, prompt_version]).encode()).hexdigest()


class DiskCache:
    """One file per key: root/ab/abcd....json."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        return self.root / key[:2] / f"{key}.json"

    def get(self, key: str) -> str | None:
        """Cached value or None."""
        p = self._path(key)
        return p.read_text() if p.exists() else None

    def put(self, key: str, value: str) -> None:
        """Store a value."""
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(value)
