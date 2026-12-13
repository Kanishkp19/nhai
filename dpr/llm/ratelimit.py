"""Per-provider rate limiting with a persisted daily counter, and backoff."""
from __future__ import annotations

import json
import random
import time
from datetime import date
from pathlib import Path

from config.settings import BACKOFF_BASE_S, BACKOFF_MAX_S

WINDOW_S = 60.0


def backoff(attempt: int) -> float:
    """Exponential backoff with jitter, capped."""
    return min(BACKOFF_MAX_S, BACKOFF_BASE_S * 2 ** attempt) * (0.5 + random.random() / 2)


class RateLimiter:
    """Blocking RPM/TPM limiter; RPD persisted to a JSON file."""

    def __init__(self, rpm: int, tpm: int, rpd: int, usage_file: Path | None = None, name: str = "p") -> None:
        self.rpm, self.tpm, self.rpd = rpm, tpm, rpd
        self.file, self.name = usage_file, name
        self._events: list[tuple[float, int]] = []

    def _day_count(self) -> int:
        if not self.file or not self.file.exists():
            return 0
        d = json.loads(self.file.read_text())
        return d.get(self.name, {}).get(date.today().isoformat(), 0)

    def _bump_day(self) -> None:
        if not self.file:
            return
        d = json.loads(self.file.read_text()) if self.file.exists() else {}
        d.setdefault(self.name, {})
        d[self.name][date.today().isoformat()] = self._day_count() + 1
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps(d))

    def exhausted(self) -> bool:
        """True when the daily quota is used up."""
        return getattr(self, "quota_hit", False) or self._day_count() >= self.rpd

    def acquire(self, est_tokens: int) -> None:
        """Sleep until a request of ``est_tokens`` fits in the RPM and TPM windows."""
        while True:
            now = time.time()
            self._events = [(t, n) for t, n in self._events if now - t < WINDOW_S]
            if len(self._events) < self.rpm and sum(n for _, n in self._events) + est_tokens <= self.tpm:
                break
            time.sleep(max(0.2, WINDOW_S - (now - self._events[0][0])) if self._events else 0.2)
        self._events.append((time.time(), est_tokens))
        self._bump_day()
