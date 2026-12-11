"""P10, the live service (plan 7.2), with TronGrid faked: no network. No address here is a real
wallet."""

from __future__ import annotations

import asyncio
import json
import threading
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from frostline.config import settings
from frostline.live import __main__ as cli
from frostline.live import messages as msg
from frostline.live import recorded, service
from frostline.live.hub import Hub
from frostline.live.quota import DailyQuota
from frostline.live.store import Store
from frostline.live.watchers import Watcher
from frostline.tron import base58_to_hex
from frostline.trongrid import TronGrid
from p4world import plain

NOW = 1_796_000_000_000  # milliseconds, a fixed made-up "now"
TARGET, FROZEN, OTHER = plain(3, skip=1300)
CONTRACTS = settings()["contracts"]


def submit_data(target: str) -> str:
    """submitTransaction(destination, value, data) calling addBlackList(target)."""
    inner = "0ecb93c0" + "0" * 24 + base58_to_hex(target)
    inner += "0" * (-len(inner) % 64)
    words = ["0" * 64, "0" * 64, f"{0x60:064x}", f"{36:064x}"]
    return "c6427474" + "".join(words) + inner


def event(name: str, ts: int, tx: str, index: int, block: int, **result) -> dict:
    return {
        "event_name": name,
        "block_timestamp": ts,
        "transaction_id": tx,
        "event_index": index,
        "block_number": block,
        "result": result,
    }


class FakeTronGrid:
    """TronGrid's events and transaction calls, answered from lists."""

    def __init__(self):
        self.votes = [
            event("Submission", NOW + 1000, "a" * 64, 0, 100, transactionId="7"),
            event("Confirmation", NOW + 2000, "b" * 64, 0, 101, transactionId="7"),
            event("Execution", NOW + 3000, "c" * 64, 1, 102, transactionId="7"),
        ]
        self.freezes = {
            "AddedBlackList": [
                event(
                    "AddedBlackList",
                    NOW + 3000,
                    "c" * 64,
                    0,
                    102,
                    _user="0x" + base58_to_hex(FROZEN),
                )
            ],
            "RemovedBlackList": [],
            "DestroyedBlackFunds": [
                event(
                    "DestroyedBlackFunds",
                    NOW + 9000,
                    "d" * 64,
                    0,
                    105,
                    _blackListedUser="0x" + base58_to_hex(FROZEN),
                    _balance="2500000000",
                )
            ],
        }
        self.transfers = [
            event("Transfer", NOW + 4000, "e" * 64, i, 103 + i // 2, value=str(v))
            for i, v in enumerate([5_000_000, 50_000_000, 2_000_000_000, 150_000_000_000])
        ]

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/wallet/gettransactionbyid":
            tx = {
                "raw_data": {"contract": [{"parameter": {"value": {"data": submit_data(TARGET)}}}]}
            }
            return httpx.Response(200, json=tx)
        q = parse_qs(urlparse(str(request.url)).query)
        since = int(q.get("min_block_timestamp", ["0"])[0])
        name = q.get("event_name", [None])[0]
        if CONTRACTS["tether_multisig"] in request.url.path:
            rows = self.votes
        elif name == "Transfer":
            rows = self.transfers
        else:
            rows = self.freezes[name]
        return httpx.Response(
            200, json={"data": [r for r in rows if r["block_timestamp"] >= since]}
        )

    def client(self) -> TronGrid:
        c = TronGrid(api_key="", min_interval=0)
        c._http = httpx.Client(
            base_url="https://api.trongrid.io", transport=httpx.MockTransport(self.handler)
        )
        return c


@pytest.fixture
def watcher(tmp_path):
    published: list[dict] = []
    w = Watcher(
        FakeTronGrid().client(),
        DailyQuota(tmp_path / "quota.json"),
        published.append,
        now_ms=lambda: NOW,
    )
    return w, published


# --- Messages and their rules --------------------------------------------------------------------


def test_short_forms_and_amount_bands():
    assert msg.short(TARGET) == f"T…{TARGET[-4:]}" and len(msg.short(TARGET)) == 6
    assert [msg.band(x) for x in (0.5, 10, 999, 1000, 100_000)] == [
        "under 10",
        "10 to 1,000",
        "10 to 1,000",
        "1,000 to 100,000",
        "100,000 and over",
    ]
    with pytest.raises(ValueError):
        msg.make("score", NOW)


def test_the_rules_on_what_a_message_may_show():
    frozen = msg.make("freeze", NOW, wallet=FROZEN)
    assert msg.check([frozen, msg.make("destroy", NOW + 1, wallet=FROZEN, usdt=1.0)]) == []
    assert msg.check([msg.make("vote", NOW, target=TARGET)]) == [
        "vote message shows a full address"
    ]
    assert msg.check([msg.make("freeze", NOW, wallet=FROZEN, score=0.9)]) == [
        "freeze message carries a score"
    ]
    assert msg.check([msg.make("trial_reveal", NOW, wallet=OTHER)]) == [
        "trial_reveal message shows a wallet not frozen"
    ]


# --- The quota guard -----------------------------------------------------------------------------


def test_the_daily_quota_survives_a_restart_and_resets_each_utc_day(tmp_path):
    now = [NOW / 1000]
    q = DailyQuota(tmp_path / "quota.json", cap=10, clock=lambda: now[0])
    q.spend(7)
    again = DailyQuota(tmp_path / "quota.json", cap=10, clock=lambda: now[0])
    assert again.used() == 7 and again.allows(3) and not again.allows(4) and again.left() == 3
    now[0] += 86_400
    assert again.used() == 0 and again.allows(10)


# --- The watchers --------------------------------------------------------------------------------


def test_votes_show_the_target_in_short_form_and_each_event_once(watcher):
    w, _ = watcher
    votes = w.poll_votes()
    assert [v["stage"] for v in votes] == ["proposed", "signed", "executed"]
    assert {v["target"] for v in votes} == {msg.short(TARGET)} and {v["action"] for v in votes} == {
        "freeze"
    }
    assert w.poll_votes() == []  # nothing new
    assert w.client.calls == 3  # two polls and one look at the submitting transaction


def test_freezes_show_the_frozen_wallet_and_say_there_are_no_lists_yet(watcher):
    w, _ = watcher
    out = w.poll_freezes()
    assert [m["kind"] for m in out] == ["freeze", "destroy"]
    assert out[0]["wallet"] == FROZEN and out[0]["lists"] == {"status": "no lists yet"}
    assert out[1]["usdt"] == 2500.0


def test_transfers_become_counts_and_bands_per_second_with_new_blocks(watcher):
    w, _ = watcher
    out = w.poll_transfers()
    assert [m["kind"] for m in out] == ["block", "block", "transfers"]
    batch = out[-1]
    assert batch["count"] == 4
    assert batch["bands"] == {
        "under 10": 1,
        "10 to 1,000": 1,
        "1,000 to 100,000": 1,
        "100,000 and over": 1,
    }
    assert not msg.full_addresses(batch)
    assert w.poll_transfers() == []  # the same blocks are not sent twice


def test_every_call_counts_against_the_daily_cap(tmp_path):
    published: list[dict] = []
    q = DailyQuota(tmp_path / "quota.json", cap=0)
    w = Watcher(FakeTronGrid().client(), q, published.append, now_ms=lambda: NOW)
    assert w.poll_votes() == [] and w.poll_freezes() == [] and w.client.calls == 0
    assert w.paused_for_quota and w.health()["paused_for_quota"]
    full = DailyQuota(tmp_path / "used.json", cap=100)
    w2 = Watcher(FakeTronGrid().client(), full, published.append, now_ms=lambda: NOW)
    w2.poll_votes()
    w2.poll_freezes()
    # One call for the votes, one to read the proposal's target, one per freeze event name.
    assert full.used() == w2.client.calls == 5


def test_the_loop_publishes_everything_and_keeps_the_rules(watcher):
    w, published = watcher
    stop = threading.Event()
    w.run(stop, lambda: True, sleep=lambda s: stop.set())
    kinds = [m["kind"] for m in published]
    assert {"vote", "freeze", "destroy", "transfers", "block", "health"} <= set(kinds)
    assert msg.check(published) == []


def test_a_failed_poll_becomes_a_health_message(tmp_path):
    def broken(request):
        return httpx.Response(400, json={})

    c = TronGrid(api_key="", min_interval=0)
    c._http = httpx.Client(
        base_url="https://api.trongrid.io", transport=httpx.MockTransport(broken)
    )
    published: list[dict] = []
    w = Watcher(c, DailyQuota(tmp_path / "q.json"), published.append, now_ms=lambda: NOW)
    stop = threading.Event()
    w.run(stop, lambda: False, sleep=lambda s: stop.set())
    assert published[-1]["kind"] == "health" and published[-1]["error"] == "HTTPStatusError"


# --- Recording, recorded mode and the stream -----------------------------------------------------


def test_every_message_is_recorded_and_stored(watcher, tmp_path):
    w, _ = watcher
    store = Store(tmp_path / "live.duckdb", tmp_path / "recordings")
    for m in w.poll_votes() + w.poll_freezes():
        store.add(m)
    lines = recorded.read(store.recording)
    assert [m["kind"] for m in lines] == ["vote", "vote", "vote", "freeze", "destroy"]
    assert store.count() == 5 and store.count("vote") == 3
    store.close()


def test_recorded_mode_is_always_labelled_and_keeps_the_spacing(tmp_path):
    path = tmp_path / "2026-12-02T120000Z.jsonl"
    path.write_text(
        "\n".join(json.dumps(msg.make("block", NOW + k * 3000, number=k)) for k in range(3)) + "\n",
        encoding="utf-8",
    )
    out, waits = [], []
    sent = recorded.replay(path, out.append, speed=3.0, sleep=waits.append)
    assert sent == 3 and waits == [1.0, 1.0]
    assert out[0]["kind"] == "health" and out[0]["mode"] == "recorded"
    assert out[0]["badge"].startswith("Recorded on ") and out[0]["badge"].endswith("UTC")
    assert all(m["recorded"] and m["badge"] == out[0]["badge"] for m in out[1:])


def test_the_badge_writes_the_date_as_the_dashboard_does(tmp_path):
    path = tmp_path / "2026-12-08T171359Z.jsonl"
    assert recorded.badge(path, []) == "Recorded on 8 December 2026, 17:13 UTC"
    first = msg.make("block", 1796749920000, number=1)  # 8 Dec 2026, 17:12 UTC
    assert recorded.badge(path, [first]) == "Recorded on 8 December 2026, 17:12 UTC"


def test_the_stream_sends_the_last_health_then_every_message():
    hub = Hub()
    hub.publish(msg.make("health", NOW, mode="live"))

    async def run():
        got = asyncio.create_task(service.drain(hub, 3))
        await asyncio.sleep(0.05)
        threading.Thread(
            target=lambda: [hub.publish(msg.make("block", NOW + k, number=k)) for k in range(2)]
        ).start()
        return await got

    out = asyncio.run(run())
    assert [m["kind"] for m in out] == ["health", "block", "block"]
    assert not hub.watching()  # the viewer left


def test_health_endpoint():
    hub = Hub()
    client = TestClient(service.create_app(hub))
    assert client.get("/live/health").json()["mode"] == "starting"
    hub.publish(
        msg.make("health", NOW, mode="recorded", badge="Recorded on 2 December 2026, 12:00 UTC")
    )
    assert client.get("/live/health").json()["badge"].startswith("Recorded on")


# --- P10's run: the service stops by itself and checks what it sent -----------------------------


def test_a_run_passes_only_without_failed_polls_or_quota_pauses():
    calm = [
        msg.make("health", NOW, mode="live", calls_today=4, paused_for_quota=False),
        msg.make("block", NOW + 1000, number=1),
    ]
    assert cli.problems(calm) == []
    failed = msg.make("health", NOW + 2000, mode="live", error="ConnectError")
    assert cli.problems([*calm, failed, failed]) == ["failed polls: 2 (ConnectError)"]
    paused = msg.make("health", NOW + 3000, mode="live", calls_today=20_000, paused_for_quota=True)
    assert cli.problems([*calm, paused]) == ["paused for the daily quota: 1 of 2 health messages"]
    day = cli.calls_by_day([*calm, paused])
    assert list(day.values()) == [20_000]


def test_serve_with_minutes_stops_by_itself_and_checks_its_run(tmp_path, monkeypatch):
    def watcher(hub):
        quota = DailyQuota(tmp_path / "quota.json")
        return Watcher(FakeTronGrid().client(), quota, hub.publish, now_ms=lambda: NOW)

    monkeypatch.setattr(cli, "_watcher", watcher)
    monkeypatch.setattr(cli, "Store", lambda: Store(None, tmp_path / "recordings"))
    assert cli.serve("127.0.0.1", 0, minutes=0.02) == []  # about a second, then it stops
    (recording,) = (tmp_path / "recordings").glob("*.jsonl")
    kinds = {m["kind"] for m in recorded.read(recording)}
    assert {"vote", "freeze", "health"} <= kinds and "transfers" not in kinds  # nobody watched
