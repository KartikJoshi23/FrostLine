"""The quota guard of plan 7.2, shared by the live service and the daily list: at most one call a
second on average (the TronGrid client paces every call) and at most 15,000 a day per key.
TronGrid publishes no fixed daily limit; on 4 December 2026 it refused our key after about 15,000
calls in one day ("Exceed the user daily usage"). The day's count is kept per UTC day in a small
file, so a restart keeps it. Past the cap, polling waits for the next UTC day and the health
message says so."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

DAILY_CAP = 15_000


class DailyQuota:
    def __init__(self, path: Path, cap: int = DAILY_CAP, clock: Callable[[], float] = time.time):
        self.path, self.cap, self.clock = path, cap, clock

    def _day(self) -> str:
        return datetime.fromtimestamp(self.clock(), UTC).strftime("%Y-%m-%d")

    def _read(self) -> dict:
        if self.path.is_file():
            return json.loads(self.path.read_text(encoding="utf-8"))
        return {}

    def used(self) -> int:
        return int(self._read().get(self._day(), 0))

    def allows(self, calls: int = 1) -> bool:
        return self.used() + calls <= self.cap

    def spend(self, calls: int) -> None:
        if calls <= 0:
            return
        counts = {k: v for k, v in self._read().items() if k >= self._day()}
        counts[self._day()] = counts.get(self._day(), 0) + calls
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(counts), encoding="utf-8")

    def left(self) -> int:
        return max(self.cap - self.used(), 0)
