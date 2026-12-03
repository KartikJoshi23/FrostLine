"""P12: judging the live lists (plan 6.9; RQ2 as agreed on 25 November 2026; lock draft, s. 10).

    uv run python -m frostline.trial judge             # prints counts only
    uv run python -m frostline.trial judge --approved  # also writes trial/summary.json

The rules:

- Only live lists are judged, never rehearsals, and a list only once its seal time is known
  (trial/YYYY-MM-DD/seal.json, frostline.trial.blocks).
- A list's window is the 30 days after its seal time. An entry is a hit if its wallet's public
  vote S (the earliest proposal to freeze it, executed or not; P1's registry) falls in the window,
  and an early hit if S comes at least 7 days after the seal time. A vote at or before the seal
  time does not count for that list. An entry is wrong only once its 30 days are over without a
  vote; until then it is pending, and every total is labelled "so far".
- A vote is caught if its wallet was on a list sealed in the 30 days before it, and caught early
  if such a list was sealed at least 7 days before; the lead time runs from the earliest of them.
  Votes whose wallets were on no such list are misses; a missed wallet that the daily job set
  aside on one of those days is counted apart. Votes not followed by a freeze are counted apart.
- The lists count as the live trial only if the verdict is "Useful early warning"; otherwise they
  are a demonstration of the method (plan 6.9). Before the Test, the verdict is pending.

What it shows. Counts for each list and in total. A wallet appears only for a hit whose freeze
has executed (plan 10.1), so that its entry can be revealed with `frostline.trial reveal`. Every
other wallet, on a list or not, is only counted. Votes are known up to the registry's last
refresh (P1), so the judging time is never later than that.
"""

from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import polars as pl

from frostline.config import INTERIM, ROOT, settings
from frostline.trial import lists

REGISTRY = INTERIM / "registry" / "wallets.parquet"
REGISTRY_SUMMARY = INTERIM / "registry" / "summary.json"
TEST_REPORT = ROOT / "reports" / "p5_test.json"
SUMMARY = lists.PUBLIC / "summary.json"
SET_ASIDE = ("not_enough_history", "very_busy", "history_cut", "not_read")
TRIAL_VERDICT = "Useful early warning."


@dataclass
class SealedList:
    list_date: date
    root: str
    size: int
    wallets: list[str]
    height: int | None = None
    seal: datetime | None = None
    statuses: dict[str, str] = field(default_factory=dict)  # the daily job's, by wallet


def _parse(moment: str) -> datetime:
    return datetime.fromisoformat(moment.replace("Z", "+00:00")).astimezone(UTC)


def load_lists(public: Path = lists.PUBLIC, store: Path = lists.STORE) -> list[SealedList]:
    """Every live list with its entries (private, master laptop only) and its seal time."""
    found = []
    for root_file in sorted(public.glob("????-??-??/root.json")):
        record = json.loads(root_file.read_text(encoding="utf-8"))
        if record["kind"] != "live":
            continue
        d = date.fromisoformat(record["list_date"])
        private = lists.load_private(d, store=store)
        sealed = SealedList(
            d, record["root"], record["size"], [e["wallet"] for e in private["entries"]]
        )
        seal_file = root_file.parent / "seal.json"
        if seal_file.is_file():
            seal = json.loads(seal_file.read_text(encoding="utf-8"))
            sealed.height, sealed.seal = seal["bitcoin_height"], _parse(seal["seal_utc"])
        statuses = store / d.isoformat() / "statuses.parquet"
        if statuses.is_file():
            sealed.statuses = dict(pl.read_parquet(statuses).select("wallet", "status").iter_rows())
        found.append(sealed)
    return found


def kind_of_lists(report: Path = TEST_REPORT) -> str:
    if not report.is_file():
        return "verdict pending"
    verdict = (json.loads(report.read_text(encoding="utf-8")).get("verdict") or {}).get("verdict")
    return "trial" if verdict == TRIAL_VERDICT else "demonstration"


def _days(delta: timedelta) -> float:
    return round(delta.total_seconds() / 86_400, 1)


def judge(sealed: list[SealedList], registry: pl.DataFrame, now: datetime) -> dict[str, Any]:
    """The counts of plan 6.9 at time now, and the hits whose freeze has executed."""
    w = settings()["warnings"]
    window, early = timedelta(days=w["right_days"]), timedelta(days=w["early_days"])
    votes = {
        wallet: (s, f)
        for wallet, s, f in registry.select("wallet", "first_vote_at", "first_freeze_at")
        .filter(pl.col("first_vote_at").is_not_null())
        .iter_rows()
    }
    judged = [x for x in sealed if x.seal is not None and x.seal <= now]
    per_list = []
    for x in sorted(judged, key=lambda y: y.list_date):
        closed = now >= x.seal + window
        hits = early_hits = before_seal = 0
        for wallet in x.wallets:
            s = votes.get(wallet, (None, None))[0]
            if s is None or s > now:
                continue
            if s <= x.seal:
                before_seal += 1
            elif s <= x.seal + window:
                hits += 1
                early_hits += s - x.seal >= early
        decided = hits + before_seal
        per_list.append(
            {
                "list_date": x.list_date.isoformat(),
                "root": x.root,
                "size": x.size,
                "bitcoin_height": x.height,
                "seal_utc": x.seal.isoformat().replace("+00:00", "Z"),
                "days_elapsed": min(_days(now - x.seal), float(window.days)),
                "window": "closed" if closed else "open",
                "hits_so_far": hits,
                "early_hits_so_far": early_hits,
                "wrong": x.size - decided if closed else None,
                "pending": 0 if closed else x.size - decided,
                "voted_before_seal": before_seal,
            }
        )

    start = min((x.seal for x in judged), default=None)
    caught = caught_early = missed = set_aside = without_freeze = 0
    leads: list[float] = []
    frozen_hits = []
    for wallet, (s, f) in sorted(votes.items()):
        if start is None or not start < s <= now:
            continue
        if f is None or f > now:
            without_freeze += 1
        on = [x for x in judged if wallet in x.wallets and x.seal < s <= x.seal + window]
        if not on:
            recent = [x for x in judged if x.seal < s <= x.seal + window]
            if any(x.statuses.get(wallet) in SET_ASIDE for x in recent):
                set_aside += 1
            else:
                missed += 1
            continue
        first = min(on, key=lambda x: x.seal)
        lead = s - first.seal
        caught += 1
        caught_early += lead >= early
        leads.append(_days(lead))
        if f is not None and f <= now:
            frozen_hits.append(
                {
                    "wallet": wallet,
                    "list_date": first.list_date.isoformat(),
                    "vote_utc": s.isoformat().replace("+00:00", "Z"),
                    "freeze_utc": f.isoformat().replace("+00:00", "Z"),
                    "lead_days": _days(lead),
                    "early": lead >= early,
                }
            )
    waiting = [x.list_date.isoformat() for x in sealed if x.seal is None or x.seal > now]
    every_closed = bool(per_list) and not waiting and all(x["window"] == "closed" for x in per_list)
    return {
        "judged_utc": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "label": "final" if every_closed else "so far",
        "lists": per_list,
        "lists_waiting_for_seal_time": waiting,
        "votes": {
            "after_first_seal": caught + missed + set_aside,
            "caught": caught,
            "caught_early": caught_early,
            "missed": missed,
            "set_aside": set_aside,
            "not_followed_by_a_freeze_so_far": without_freeze,
            "median_lead_days": statistics.median(leads) if leads else None,
        },
        "frozen_hits": frozen_hits,
    }


def counts_only(summary: dict[str, Any]) -> dict[str, Any]:
    """The summary without any wallet, for printing."""
    return {**summary, "frozen_hits": len(summary["frozen_hits"])}


def run(
    *,
    write: bool,
    now: datetime | None = None,
    public: Path = lists.PUBLIC,
    store: Path = lists.STORE,
    registry: Path = REGISTRY,
    registry_summary: Path = REGISTRY_SUMMARY,
    report: Path = TEST_REPORT,
) -> dict[str, Any]:
    built = _parse(json.loads(registry_summary.read_text(encoding="utf-8"))["built_utc"])
    at = min(now or datetime.now(UTC), built)
    summary = {
        "kind": kind_of_lists(report),
        "votes_known_until_utc": built.isoformat().replace("+00:00", "Z"),
        **judge(load_lists(public, store), pl.read_parquet(registry), at),
    }
    if write:
        out = public / "summary.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8", newline="\n")
    return summary
