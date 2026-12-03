"""The live service's command line (plan 7.2); see frostline.live.service."""

from __future__ import annotations

import argparse
import threading
import time
from pathlib import Path

from frostline.config import load_env
from frostline.live import messages as msg
from frostline.live import recorded, trial_link
from frostline.live.hub import Hub
from frostline.live.quota import DailyQuota
from frostline.live.service import PORT, create_app
from frostline.live.store import LIVE, Store
from frostline.live.watchers import Watcher
from frostline.trongrid import TronGrid


def _watcher(hub: Hub) -> Watcher:
    load_env()
    return Watcher(
        TronGrid(),
        DailyQuota(LIVE / "quota.json"),
        hub.publish,
        lists=trial_link.lists_lookup(),
        reveals=trial_link.RevealFeed(),
    )


def serve(host: str, port: int) -> None:
    import uvicorn

    store = Store()
    hub = Hub(store.add)
    stop = threading.Event()
    watcher = _watcher(hub)
    thread = threading.Thread(target=watcher.run, args=(stop, hub.watching), daemon=True)
    thread.start()
    try:
        uvicorn.run(create_app(hub), host=host, port=port, log_level="warning")
    finally:
        stop.set()
        store.close()


def record(minutes: float) -> Path:
    """Record as if someone were watching (transfers included), with no server."""
    store = Store()
    hub = Hub(store.add)
    stop = threading.Event()
    watcher = _watcher(hub)
    thread = threading.Thread(target=watcher.run, args=(stop, lambda: True), daemon=True)
    thread.start()
    time.sleep(minutes * 60)
    stop.set()
    thread.join(timeout=120)
    problems = msg.check(recorded.read(store.recording))
    store.close()
    print(f"recording: {store.recording.name}, calls today: {watcher.quota.used()}")
    print("checks: " + ("no problems" if not problems else "; ".join(sorted(set(problems)))))
    return store.recording


def replay(path: Path, speed: float, host: str, port: int) -> None:
    import uvicorn

    hub = Hub()
    thread = threading.Thread(
        target=recorded.replay,
        args=(path, hub.publish, speed),
        kwargs={"loop_forever": True},
        daemon=True,
    )
    thread.start()
    uvicorn.run(create_app(hub), host=host, port=port, log_level="warning")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.live")
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("serve")
    r = sub.add_parser("record")
    r.add_argument("--minutes", type=float, default=60)
    p = sub.add_parser("replay")
    p.add_argument("file", type=Path)
    p.add_argument("--speed", type=float, default=1.0)
    for x in (s, p):
        x.add_argument("--host", default="127.0.0.1")
        x.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args(argv)
    if args.command == "serve":
        serve(args.host, args.port)
    elif args.command == "record":
        record(args.minutes)
    else:
        replay(args.file, args.speed, args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
