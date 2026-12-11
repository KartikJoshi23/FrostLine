"""Recorded mode (plan 7.2): replay a recording at normal or faster speed, so that a demo still
works without a network. Every replayed message carries recorded=True and the time the recording
began, and each replay opens with a health message whose badge reads "Recorded on [date, time]",
so a recording is never shown as live (10.1, rule 15)."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from frostline.live import messages as msg


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def badge(path: Path, messages: list[dict]) -> str:
    first = min((m["at"] for m in messages), default=0)
    when = datetime.fromtimestamp(first / 1000, UTC) if first else None
    if when is None:
        when = datetime.strptime(path.stem, "%Y-%m-%dT%H%M%SZ").replace(tzinfo=UTC)
    # The day without a leading zero, as every other date on the dashboard ("8 December 2026").
    return f"Recorded on {when.day} {when:%B %Y, %H:%M} UTC"


def replay(
    path: Path,
    publish: Callable[[dict], None],
    speed: float = 1.0,
    sleep: Callable[[float], None] = time.sleep,
    loop_forever: bool = False,
) -> int:
    """Publish a recording's messages with their original spacing divided by speed."""
    messages = [m for m in read(path) if m["kind"] != "health"]
    label = badge(path, messages)
    sent = 0
    while True:
        publish(
            msg.make("health", messages[0]["at"] if messages else 0, mode="recorded", badge=label)
        )
        previous = None
        for m in messages:
            if previous is not None and m["at"] > previous:
                sleep((m["at"] - previous) / 1000 / speed)
            previous = m["at"]
            publish({**m, "recorded": True, "badge": label})
            sent += 1
        if not loop_forever:
            return sent
