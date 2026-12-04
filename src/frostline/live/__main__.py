"""The live service's command line (plan 7.2); see frostline.live.service.

P10 is done after 24 hours without errors or quota warnings. `serve --minutes 1440` runs the
service as it is meant to run (votes and freezes every minute, transfers only while a dashboard
watches) and then stops; `record` polls as if a dashboard watched all the time, which plan 7.2's
quota allows for about four hours a day. Both end by checking their recording.
"""

from __future__ import annotations

import argparse
import threading
import time
from collections import Counter
from datetime import UTC, datetime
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


def problems(messages: list[dict]) -> list[str]:
    """What keeps a run from passing: a message against the rules (messages.check), a poll that
    failed, or polling paused for the daily quota (plan 7.2)."""
    found = sorted(set(msg.check(messages)))
    health = [m for m in messages if m["kind"] == "health"]
    failed = Counter(m["error"] for m in health if m.get("error"))
    found += [f"failed polls: {n} ({name})" for name, n in sorted(failed.items())]
    paused = sum(1 for m in health if m.get("paused_for_quota"))
    if paused:
        found.append(f"paused for the daily quota: {paused} of {len(health)} health messages")
    return found


def calls_by_day(messages: list[dict]) -> dict[str, int]:
    """TronGrid calls per UTC day, the highest count the day's health messages report."""
    days: dict[str, int] = {}
    for m in messages:
        if m["kind"] == "health" and "calls_today" in m:
            day = datetime.fromtimestamp(m["at"] / 1000, UTC).strftime("%Y-%m-%d")
            days[day] = max(days.get(day, 0), m["calls_today"])
    return days


def report(recording: Path) -> list[str]:
    messages = recorded.read(recording)
    found = problems(messages)
    at = [m["at"] for m in messages]
    hours = (max(at) - min(at)) / 3_600_000 if at else 0.0
    days = ", ".join(f"{d}: {n}" for d, n in calls_by_day(messages).items())
    print(f"recording: {recording.name}, {len(messages)} messages over {hours:.2f} hours")
    print(f"TronGrid calls by UTC day: {days or 'none'}")
    print("checks: " + ("no problems" if not found else "; ".join(found)))
    return found


def serve(host: str, port: int, minutes: float | None = None) -> list[str]:
    """The live service; with minutes, it stops by itself and checks its run."""
    import uvicorn

    store = Store()
    hub = Hub(store.add)
    stop = threading.Event()
    watcher = _watcher(hub)
    thread = threading.Thread(
        target=watcher.run, args=(stop, hub.watching), kwargs={"sleep": stop.wait}, daemon=True
    )
    thread.start()
    config = uvicorn.Config(
        create_app(hub), host=host, port=port, log_level="warning", timeout_graceful_shutdown=5
    )
    server = uvicorn.Server(config)
    if minutes is not None:
        timer = threading.Timer(minutes * 60, lambda: setattr(server, "should_exit", True))
        timer.daemon = True
        timer.start()
    try:
        server.run()
    finally:
        stop.set()
        thread.join(timeout=120)
        store.close()
    return report(store.recording) if minutes is not None else []


def record(minutes: float) -> list[str]:
    """Record as if someone were watching (transfers included), with no server."""
    store = Store()
    hub = Hub(store.add)
    stop = threading.Event()
    watcher = _watcher(hub)
    thread = threading.Thread(
        target=watcher.run, args=(stop, lambda: True), kwargs={"sleep": stop.wait}, daemon=True
    )
    thread.start()
    time.sleep(minutes * 60)
    stop.set()
    thread.join(timeout=120)
    store.close()
    return report(store.recording)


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
    s.add_argument("--minutes", type=float, default=None, help="stop after this long")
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
        return 1 if serve(args.host, args.port, args.minutes) else 0
    if args.command == "record":
        return 1 if record(args.minutes) else 0
    replay(args.file, args.speed, args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
