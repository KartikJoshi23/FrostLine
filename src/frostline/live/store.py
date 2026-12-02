"""Where the live service keeps what it sends (plan 7.2): a DuckDB table of messages, and a
recording, one JSON line a message in a file named by the UTC date and time the recording began
(data/live/recordings/, never committed). Recorded mode (live.recorded) replays such a file."""

from __future__ import annotations

import json
import threading
from datetime import UTC, datetime
from pathlib import Path

from frostline.config import DATA

LIVE = DATA / "live"
RECORDINGS = LIVE / "recordings"


class Store:
    def __init__(self, db_path: Path | None = LIVE / "live.duckdb", recordings: Path = RECORDINGS):
        self.lock = threading.Lock()
        recordings.mkdir(parents=True, exist_ok=True)
        started = datetime.now(UTC).strftime("%Y-%m-%dT%H%M%SZ")
        self.recording = recordings / f"{started}.jsonl"
        self.db = None
        if db_path is not None:
            import duckdb

            db_path.parent.mkdir(parents=True, exist_ok=True)
            self.db = duckdb.connect(str(db_path))
            self.db.execute(
                "CREATE TABLE IF NOT EXISTS messages (kind VARCHAR, at_ms BIGINT, body JSON)"
            )

    def add(self, message: dict) -> None:
        line = json.dumps(message, ensure_ascii=False)
        with self.lock:
            with self.recording.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
            if self.db is not None:
                self.db.execute(
                    "INSERT INTO messages VALUES (?, ?, ?)", [message["kind"], message["at"], line]
                )

    def count(self, kind: str | None = None) -> int:
        if self.db is None:
            return 0
        with self.lock:
            if kind is None:
                return self.db.execute("SELECT count(*) FROM messages").fetchone()[0]
            q = "SELECT count(*) FROM messages WHERE kind = ?"
            return self.db.execute(q, [kind]).fetchone()[0]

    def close(self) -> None:
        if self.db is not None:
            self.db.close()
            self.db = None
