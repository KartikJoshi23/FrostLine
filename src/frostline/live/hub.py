"""A broadcast hub: messages from the watcher thread, or from a recording, to every open stream.
The browser only ever reads this stream; it never calls TronGrid and never holds a key (7.2)."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable


class Hub:
    def __init__(self, keep: Callable[[dict], None] | None = None):
        self.keep = keep  # the store: every message sent is also recorded
        self.lock = threading.Lock()
        self.queues: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = set()
        self.last_health: dict | None = None

    def watching(self) -> bool:
        with self.lock:
            return bool(self.queues)

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=10_000)
        with self.lock:
            self.queues.add((asyncio.get_running_loop(), q))
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        with self.lock:
            self.queues = {pair for pair in self.queues if pair[1] is not q}

    def publish(self, message: dict) -> None:
        """Safe to call from any thread."""
        if message["kind"] == "health":
            self.last_health = message
        if self.keep is not None:
            self.keep(message)
        with self.lock:
            targets = list(self.queues)
        for loop, q in targets:
            loop.call_soon_threadsafe(_offer, q, message)


def _offer(q: asyncio.Queue, message: dict) -> None:
    if q.full():  # a slow viewer drops the oldest message, never the stream
        q.get_nowait()
    q.put_nowait(message)
