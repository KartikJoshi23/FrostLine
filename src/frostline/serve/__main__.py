"""P9: run the read-only API, with the dashboard and the live feed on one port (plan 7.3.4).

    uv run python -m frostline.serve                         # API, and dashboard/dist if built
    uv run python -m frostline.serve --live                  # with the live feed (plan 7.2)
    uv run python -m frostline.serve --replay FILE --speed 4 # with a recording, badge and all
    uv run python -m frostline.serve openapi                 # rewrite the frozen OpenAPI file

The OpenAPI file is rewritten only when the interface changes on purpose; a test fails while the
app and the file differ, and the dashboard's types are made from the file
(cd dashboard; pnpm api-types).
"""

from __future__ import annotations

import argparse
import sys
import threading
from pathlib import Path

PORT = 8000


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.serve")
    parser.add_argument("command", nargs="?", choices=["openapi"])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=PORT)
    feed = parser.add_mutually_exclusive_group()
    feed.add_argument("--live", action="store_true")
    feed.add_argument("--replay", type=Path)
    parser.add_argument("--speed", type=float, default=1.0)
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    from frostline.serve.api import OPENAPI_FILE, create_api, openapi_text

    if args.command == "openapi":
        OPENAPI_FILE.write_text(openapi_text(), encoding="utf-8", newline="\n")
        print(f"wrote {OPENAPI_FILE}")
        return 0

    import uvicorn

    from frostline.live.hub import Hub
    from frostline.live.service import live_router

    router, stop, store = None, threading.Event(), None
    if args.live:
        from frostline.live.__main__ import _watcher
        from frostline.live.store import Store

        store = Store()
        hub = Hub(store.add)
        watcher = _watcher(hub)
        threading.Thread(target=watcher.run, args=(stop, hub.watching), daemon=True).start()
        router = live_router(hub)
    elif args.replay:
        from frostline.live import recorded

        hub = Hub()
        threading.Thread(
            target=recorded.replay,
            args=(args.replay, hub.publish, args.speed),
            kwargs={"loop_forever": True},
            daemon=True,
        ).start()
        router = live_router(hub)
    try:
        uvicorn.run(
            create_api(live_router=router), host=args.host, port=args.port, log_level="warning"
        )
    finally:
        stop.set()
        if store is not None:
            store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
