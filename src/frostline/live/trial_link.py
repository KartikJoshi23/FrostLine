"""The live service's link to the trial store (plan 7.2, "Freeze check"; 6.9).

- When a freeze executes, the watcher asks whether the wallet was on a live list sealed before its
  public vote. The answer travels in the freeze message, which may name the wallet because its
  freeze has executed (10.1, rule 12): "no lists yet", "not on our lists", or "on our list" with
  the date of the earliest such list and the days from that list's seal time to the vote. Lists
  sealed after the vote do not count for it (6.9), so they are not reported.
- Revealed entries (trial/YYYY-MM-DD/reveals/WALLET.json, written by `frostline.trial reveal`,
  which reveals only wallets Tether has frozen) are sent once each as trial_reveal messages.

The private lists are read on the master laptop only (trial_store/); nothing from them leaves the
laptop except the answer for a wallet whose freeze has just executed.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path

from frostline.live import messages as msg
from frostline.trial import lists

DAY_MS = 86_400_000


def _ms(moment: str) -> int:
    return int(datetime.fromisoformat(moment.replace("Z", "+00:00")).timestamp() * 1000)


def sealed_at(root_file: Path) -> int:
    """A list's seal time: its Bitcoin block's time once known (seal.json), else its data
    cut-off, which comes before any seal."""
    seal = root_file.parent / "seal.json"
    if seal.is_file():
        return _ms(json.loads(seal.read_text(encoding="utf-8"))["seal_utc"])
    record = json.loads(root_file.read_text(encoding="utf-8"))
    return _ms(record["data_cutoff_utc"])


def lists_lookup(
    public: Path = lists.PUBLIC, store: Path = lists.STORE
) -> Callable[[str, int | None], dict]:
    """The watcher's answer for a frozen wallet: on our list or not, and since when."""

    def lookup(wallet: str, vote_ms: int | None = None) -> dict:
        live = []
        for root_file in sorted(public.glob("????-??-??/root.json")):
            record = json.loads(root_file.read_text(encoding="utf-8"))
            if record["kind"] == "live":
                live.append((date.fromisoformat(record["list_date"]), root_file))
        if not live:
            return {"status": "no lists yet"}
        for list_date, root_file in live:
            seal_ms = sealed_at(root_file)
            if vote_ms is not None and seal_ms >= vote_ms:
                continue  # sealed after the vote: it does not count for this wallet
            private = lists.load_private(list_date, store=store)
            if any(e["wallet"] == wallet for e in private["entries"]):
                days = None if vote_ms is None else round((vote_ms - seal_ms) / DAY_MS, 1)
                return {
                    "status": "on our list",
                    "since": list_date.isoformat(),
                    "daysBeforeVote": days,
                }
        return {"status": "not on our lists"}

    return lookup


class RevealFeed:
    """New reveal files, each sent once as a trial_reveal message."""

    def __init__(self, public: Path = lists.PUBLIC):
        self.public = public
        self.sent: set[Path] = set()

    def __call__(self) -> list[dict]:
        out = []
        for path in sorted(self.public.glob("????-??-??/reveals/*.json")):
            if path in self.sent:
                continue
            r = json.loads(path.read_text(encoding="utf-8"))
            self.sent.add(path)
            out.append(
                msg.make(
                    "trial_reveal",
                    _ms(r["revealed_utc"]),
                    wallet=r["wallet"],
                    listDate=r["list_date"],
                    root=r["root"],
                    frozenUtc=r["frozen_utc"],
                )
            )
        return out


def now_ms() -> int:
    return int(datetime.now(UTC).timestamp() * 1000)
