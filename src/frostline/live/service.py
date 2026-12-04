"""The live service (plan 7.2): a FastAPI app whose /live/stream sends the dashboard every message
as Server-Sent Events (sse-starlette), and /live/health the latest health message. It reads TRON
with the member's own key and never scores a wallet or sends anything on-chain.

    uv run python -m frostline.live serve                    # live, on http://127.0.0.1:8765
    uv run python -m frostline.live serve --minutes 1440     # P10's 24-hour run, then its checks
    uv run python -m frostline.live record --minutes 60      # a recording, no server
    uv run python -m frostline.live replay <file> --speed 4  # recorded mode, with its badge
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, FastAPI
from sse_starlette.sse import EventSourceResponse

from frostline.live.hub import Hub

PORT = 8765


async def events(hub: Hub, limit: int | None = None) -> AsyncIterator[dict]:
    """The stream of one viewer: the latest health message first, then every message."""
    q = hub.subscribe()
    sent = 0
    try:
        if hub.last_health is not None:
            yield {"event": "health", "data": json.dumps(hub.last_health)}
            sent += 1
        while limit is None or sent < limit:
            m = await q.get()
            yield {"event": m["kind"], "data": json.dumps(m)}
            sent += 1
    finally:
        hub.unsubscribe(q)


def live_router(hub: Hub) -> APIRouter:
    """/live/health and /live/stream, for this service's own app or for the read-only API's
    (frostline.serve), which then serves the dashboard and the live feed on one port."""
    router = APIRouter()

    @router.get("/live/health", include_in_schema=False)
    def health() -> dict:
        return hub.last_health or {"kind": "health", "at": 0, "mode": "starting"}

    @router.get("/live/stream", include_in_schema=False)
    async def stream() -> EventSourceResponse:
        return EventSourceResponse(events(hub), ping=15)

    return router


def create_app(hub: Hub) -> FastAPI:
    app = FastAPI(title="FrostLine live service", docs_url=None, redoc_url=None)
    app.include_router(live_router(hub))
    return app


async def drain(hub: Hub, n: int, timeout: float = 5.0) -> list[dict]:
    """The next n messages a viewer would get (for checks and tests)."""
    got = []

    async def take():
        async for e in events(hub, n):
            got.append(json.loads(e["data"]))

    await asyncio.wait_for(take(), timeout)
    return got
