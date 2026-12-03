"""The watchers of the live service (plan 7.2). Each poll asks TronGrid only for confirmed events
after the last one it has seen, and turns them into messages (live.messages):

- votes: one call for every event of the Tether multisig (Submission, Confirmation, Execution);
  a new proposal costs one more call, to read which wallet it targets (its submitting
  transaction), shown in short form;
- freezes, releases and destructions: one call per event name on the USDT contract;
- USDT transfers, only while someone watches the stream: pages of 200, at most a few a poll,
  turned into counts and amount bands per second, with a block message for each new block.

Votes and freezes are polled every 60 seconds, every 10 seconds while someone watches (7.2). Every
call is counted by the daily quota guard (live.quota); when the day's cap is reached, polling
pauses until the next UTC day. A freeze message says whether the wallet is on a sealed list; until
the live lists start (P12) there are none ("no lists yet").
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict
from collections.abc import Callable

from frostline.config import settings
from frostline.live import messages as msg
from frostline.live.quota import DailyQuota
from frostline.registry.build import decode_submit
from frostline.tron import hex_to_base58
from frostline.trongrid import TronGrid

FREEZE_EVENTS = {
    "AddedBlackList": "freeze",
    "RemovedBlackList": "release",
    "DestroyedBlackFunds": "destroy",
}
QUIET, WATCHED = 60.0, 10.0  # seconds between polls of votes and freezes (7.2)
TRANSFER_EVERY = 6.0  # seconds between transfer polls: about one page of 200 at today's volume
TRANSFER_PAGES = 5  # pages a transfer poll may take when it has fallen behind
KEEP_SEEN_MS = 10_000  # events seen are remembered this long behind the newest one
START_BACK_MS = 120_000  # on start, look back two minutes


def no_lists(wallet: str, vote_ms: int | None = None) -> dict:
    """The trial store's answer before the live lists start (P12)."""
    return {"status": "no lists yet"}


def no_reveals() -> list[dict]:
    return []


class Watcher:
    def __init__(
        self,
        client: TronGrid,
        quota: DailyQuota,
        publish: Callable[[dict], None],
        lists: Callable[[str, int | None], dict] = no_lists,
        now_ms: Callable[[], int] | None = None,
        reveals: Callable[[], list[dict]] = no_reveals,
    ):
        contracts = settings()["contracts"]
        self.usdt, self.multisig = contracts["usdt"], contracts["tether_multisig"]
        self.client, self.quota, self.publish, self.lists = client, quota, publish, lists
        self.reveals = reveals
        # A vote's full target and time, kept in memory only and never sent: the freeze check
        # compares the vote time with the seal times of the lists (trial_link).
        self.voted_at: dict[str, int] = {}
        self.now_ms = now_ms or (lambda: int(time.time() * 1000))
        start = self.now_ms() - START_BACK_MS
        self.since = {"votes": start, "freezes": start, "transfers": start}
        self.seen: dict[str, dict[tuple[str, int], int]] = {k: {} for k in self.since}
        self.targets: dict[str, str] = {}  # proposal id -> short form of its target
        self.actions: dict[str, str] = {}  # proposal id -> freeze, release or destroy
        self.last_block = 0
        self.paused_for_quota = False

    # --- calls, counted ---------------------------------------------------------------------

    def _events(self, contract: str, name: str | None, key: str, pages: int | None = None) -> list:
        if not self.quota.allows(pages or 1):
            self.paused_for_quota = True
            return []
        self.paused_for_quota = False
        before = self.client.calls
        try:
            found = list(
                self.client.events(contract, name, min_ts=self.since[key], max_pages=pages or 1)
            )
        finally:
            self.quota.spend(self.client.calls - before)
        new, seen = [], self.seen[key]
        for e in found:
            k = (e["transaction_id"], int(e["event_index"]))
            if k not in seen:
                seen[k] = int(e["block_timestamp"])
                new.append(e)
            self.since[key] = max(self.since[key], int(e["block_timestamp"]))
        floor = self.since[key] - KEEP_SEEN_MS
        self.seen[key] = {k: ts for k, ts in seen.items() if ts >= floor}
        return new

    def _target(self, submit_tx: str) -> tuple[str | None, str | None]:
        if not self.quota.allows():
            return None, None
        before = self.client.calls
        try:
            t = self.client.transaction(submit_tx)
        finally:
            self.quota.spend(self.client.calls - before)
        data = t["raw_data"]["contract"][0]["parameter"]["value"].get("data", "")
        return decode_submit(data)

    # --- polls --------------------------------------------------------------------------------

    def poll_votes(self) -> list[dict]:
        out = []
        for e in sorted(self._events(self.multisig, None, "votes"), key=_order):
            stage = msg.VOTE_STAGES.get(e.get("event_name", ""))
            if stage is None:
                continue
            pid = str((e.get("result") or {}).get("transactionId", ""))
            if stage == "proposed" and pid not in self.targets:
                function, target = self._target(e["transaction_id"])
                self.actions[pid] = msg.ACTIONS.get(function or "", function or "unknown")
                self.targets[pid] = msg.short(target) if target else "unknown"
                if target:
                    self.voted_at.setdefault(target, int(e["block_timestamp"]))
            out.append(
                msg.make(
                    "vote",
                    e["block_timestamp"],
                    stage=stage,
                    proposal=pid,
                    action=self.actions.get(pid, "unknown"),
                    target=self.targets.get(pid, "unknown"),
                    block=e["block_number"],
                )
            )
        return out

    def poll_freezes(self) -> list[dict]:
        out = []
        for name, kind in FREEZE_EVENTS.items():
            for e in sorted(self._events(self.usdt, name, "freezes"), key=_order):
                r = e.get("result") or {}
                wallet = hex_to_base58(r.get("_user") or r["_blackListedUser"])
                fields = {"wallet": wallet, "tx": e["transaction_id"], "block": e["block_number"]}
                if kind == "freeze":
                    fields["lists"] = self.lists(wallet, self.voted_at.get(wallet))
                if kind == "destroy" and "_balance" in r:
                    fields["usdt"] = int(r["_balance"]) / 1e6
                out.append(msg.make(kind, e["block_timestamp"], **fields))
        return sorted(out, key=lambda m: m["at"])

    def poll_transfers(self) -> list[dict]:
        events = self._events(self.usdt, "Transfer", "transfers", TRANSFER_PAGES)
        per_second: dict[int, dict] = defaultdict(lambda: defaultdict(int))
        blocks: dict[int, int] = {}
        for e in events:
            second = int(e["block_timestamp"]) // 1000
            value = int((e.get("result") or {}).get("value", 0)) / 1e6
            per_second[second][msg.band(value)] += 1
            blocks[int(e["block_number"])] = int(e["block_timestamp"])
        out = [
            msg.make("block", at, number=n)
            for n, at in sorted(blocks.items())
            if n > self.last_block
        ]
        if blocks:
            self.last_block = max(self.last_block, max(blocks))
        out += [
            msg.make("transfers", s * 1000, count=sum(b.values()), bands=dict(b))
            for s, b in sorted(per_second.items())
        ]
        return sorted(out, key=lambda m: m["at"])

    def health(self, mode: str = "live") -> dict:
        return msg.make(
            "health",
            self.now_ms(),
            mode=mode,
            calls_today=self.quota.used(),
            calls_left_today=self.quota.left(),
            paused_for_quota=self.paused_for_quota,
            last_block=self.last_block,
        )

    # --- the loop -------------------------------------------------------------------------------

    def run(self, stop: threading.Event, watching: Callable[[], bool], sleep=time.sleep) -> None:
        """Poll until stopped. Errors become health messages; the loop goes on."""
        next_slow = next_transfers = 0.0
        while not stop.is_set():
            now = time.monotonic()
            try:
                if now >= next_slow:
                    for m in self.poll_votes() + self.poll_freezes() + self.reveals():
                        self.publish(m)
                    self.publish(self.health())
                    next_slow = now + (WATCHED if watching() else QUIET)
                if watching() and now >= next_transfers:
                    for m in self.poll_transfers():
                        self.publish(m)
                    next_transfers = now + TRANSFER_EVERY
            except Exception as exc:  # noqa: BLE001 - a failed poll is reported, not fatal
                self.publish(
                    msg.make("health", self.now_ms(), mode="live", error=type(exc).__name__)
                )
            sleep(1.0 if watching() else 5.0)


def _order(e: dict) -> tuple[int, int]:
    return int(e["block_timestamp"]), int(e["event_index"])
