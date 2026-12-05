"""P12: the daily list job, steps 1 to 4 of plan 6.9. One command runs the whole day:

    uv run python -m frostline.trial.daily run [--date YYYY-MM-DD] [--rehearsal] [--no-publish]

It runs each step that has not run yet for that day, so a stopped run is started again with the
same command: the screen (inside BigQuery's free tier), P1's refresh of the registry when it is
older than the data cut-off, the history, the score, the seal, the time stamp, the Bitcoin part
of earlier days' proofs with their seal times, the publishing (a commit of the day's public files
only, then git pull and git push), and the encrypted backup of the store when .env asks for it.
A live list is made on its own date (UTC), the default. Printouts are counts, sizes and roots
only. Dagster runs the same for the live list every day at 00:30 UTC once its schedule is turned
on (pipelines/definitions.py).

The steps one at a time, as the rehearsals ran them:

    uv run python -m frostline.trial.daily screen --date YYYY-MM-DD [--rehearsal] --dry-run
    uv run python -m frostline.trial.daily screen --date YYYY-MM-DD [--rehearsal] --approved-bytes N
    uv run python -m frostline.trial.daily history --date YYYY-MM-DD [--rehearsal]
    uv run python -m frostline.trial.daily score --date YYYY-MM-DD [--rehearsal]

1. Screen (BigQuery). Every wallet with a non-zero USDT transfer in the 7 days before the data
   cut-off gets the four 7-day numbers of the Tune replay (frostline.evaluate.replay.SCREEN), and
   the top wallets by the chosen number are kept, up to the cap. Only their addresses come back.
2. History (TronGrid). Wallets already voted on, and wallets on a list of the 30 days before, are
   skipped first, so no call is spent on them. For each other kept wallet, its USDT transfers in
   the 180 days before the cut-off, inside the daily quota of plan 7.2, which the live service
   shares (data/live/quota.json).
3. Score (laptop). The features of frostline.features.build, computed by the same functions on
   that history; the statuses of frostline.controls.sets (not enough history, very busy); the
   kept model of the Tune report, checked against its SHA-256; its line; the rank bands.

Choices the plan does not fix stay settings (`Choices`), each with its default, as Kartik
settled them on 3 December 2026 (progress.md, sections 2 and 9): the screen number and its cap of
3,000 wallets a day (lock draft, section 6), the call budget of a run and the pages read per wallet
(13,000 calls and 10 pages: the rehearsals of 4 December found about 4.7 calls a wallet, and
TronGrid refused our key after about 15,000 calls in one day), the end of a live list's reading
(23:30 UTC of its date, since a live list is sealed only on its own date), and the rank bands
1-10, 11-25 and 26-plus (lock draft, section 11).

What the job keeps private. Every file it writes names wallets that were not frozen, so it goes to
trial_store/ (never committed; the pre-commit safety hook blocks it). Scores are never written or
printed: only the wallets at or above the line, with their rank band. Printouts are counts only.

When it may run. A cut-off after the held-out start (1 November 2026, 00:00 UTC) is refused until
the analysis lock is recorded (plan 6.6), and a live list needs the lock. Before the lock the job
runs only as a rehearsal, with an older cut-off: two rehearsals, each the whole job for one day
in late December 2025, inside the Tune months (Kartik, 3 December; lock draft, section 11). The
screen step alone dry-runs freely and runs with the bytes typed on the command line; `run` runs it
at its dry-run bytes when this month's billed bytes stay inside the free 1 TiB (CLAUDE.md).

Known differences from the P4 features, for the lock (progress.md, session log):
- "So far" counts (the rule of 3 real payments) see only the 180 days read, not since 2024;
- the planted-transfer rule judges a sender on what the kept wallets' histories show;
- local-network facts come from the registry and evidence graph as last refreshed (P1, P4).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from functools import partial
from pathlib import Path
from typing import Any

import httpx
import joblib
import numpy as np
import polars as pl

from frostline.bq import (
    DATASET,
    FREE_TIER_BYTES,
    QUERY_LOG,
    GuardedClient,
    QueryRefused,
    billing_cap,
    month_billed,
)
from frostline.clean import transfers as clean
from frostline.config import FINAL, INTERIM, ROOT, load_env, settings
from frostline.controls import sets as controls
from frostline.features import build
from frostline.models import data
from frostline.pull.transfers import TRANSFER, UDF_SQL
from frostline.trial import blocks, lists, stamp
from frostline.tron import bigquery_form, is_address

TUNE_REPORT = ROOT / "reports" / "p5_tune.json"
MODELS = FINAL / "models"
REGISTRY = INTERIM / "registry" / "wallets.parquet"
REGISTRY_SUMMARY = INTERIM / "registry" / "summary.json"
QUOTA_FILE = ROOT / "data" / "live" / "quota.json"
HISTORY_DAYS = max(settings()["moments"]["windows_days"])
SCREEN_DAYS = 7
TS = pl.Datetime("us", "UTC")
TRANSFER_SCHEMA = {
    "ts": TS,
    "tx": pl.String,
    "log_index": pl.Int64,
    "src": pl.String,
    "dst": pl.String,
    "amount_micro": pl.Int64,
}
GUARD_SCHEMA = {"wallet": pl.String, "month": pl.Date}
ADDRESS_TEXT = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}")
CHECKPOINT_WALLETS = 100  # the history step saves its progress every 100 wallets it finishes
PARTS = "history_parts"

# The four 7-day numbers of the Tune replay (frostline.evaluate.replay.SCREEN), in SQL over the
# non-zero transfers, as the full version counts them.
SCREEN_SQL = {
    "transfers_7d": "transfers_7d",
    "usdt_7d": "usdt_7d",
    "counterparties_7d": "counterparties_7d",
    "largest_7d": "largest_7d",
}


class JobRefused(RuntimeError):
    """A step did not run: a shut window, a missing approval, or inputs that do not fit."""


@dataclass(frozen=True)
class Choices:
    """Choices the plan does not fix, as Kartik settled them on 3 December 2026."""

    screen_number: str = "usdt_7d"  # lock draft, section 6 (the Tune report's choice)
    screen_cap: int = 3000  # config/settings.toml, [trial] screen_max_per_day
    calls_per_run: int = 13000  # the rehearsals, 4 December: TronGrid's day ends near 15,000
    pages_per_wallet: int = 10  # up to 2,000 transfers; a longer history is set aside, counted
    read_until: time = time(23, 30)  # UTC: a live list is sealed on its own date (5 December)
    rank_band_edges: tuple[int, ...] = (10, 25)  # 1-10, 11-25, 26-plus (lock draft, section 11)


def read_until(list_date: date, choices: Choices, *, rehearsal: bool) -> datetime | None:
    """When a live list's reading ends: `choices.read_until` (23:30 UTC) of its own date, so it
    is scored and sealed that day (frostline.trial.lists.seal). A rehearsal's has no end."""
    return None if rehearsal else datetime.combine(list_date, choices.read_until, UTC)


def default_choices(report: Path = TUNE_REPORT) -> Choices:
    tuned = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {}
    number = (tuned.get("screen") or {}).get("choice", Choices.screen_number)
    return Choices(screen_number=number, screen_cap=int(settings()["trial"]["screen_max_per_day"]))


# --- when the job may run ----------------------------------------------------------------------


def held_out_start() -> datetime:
    return datetime.combine(settings()["splits"]["held_out_from"], time(0), UTC)


def open_window(
    start: datetime, end: datetime, *, lock: Path = build.LOCK, progress: Path = build.PROGRESS
) -> None:
    """Refuse a read of [start, end) that reaches the held-out days before the lock (6.6, 6.9)."""
    if not start < end:
        raise JobRefused(f"empty or reversed window: {start} to {end}")
    if end > held_out_start() and not build.lock_recorded(lock, progress):
        raise JobRefused(
            f"the window to {end:%Y-%m-%d %H:%M} UTC reaches the held-out days (from "
            f"{held_out_start():%Y-%m-%d}): they stay untouched until the analysis lock is recorded"
        )


def check_run(
    list_date: date,
    *,
    rehearsal: bool,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
) -> datetime:
    """The data cut-off of the day's run, once the run may go ahead."""
    if not rehearsal and not build.lock_recorded(lock, progress):
        raise JobRefused("a live list needs the analysis lock recorded first (plan 6.6, 6.9)")
    t = lists.cutoff(list_date)
    open_window(t - timedelta(days=HISTORY_DAYS), t, lock=lock, progress=progress)
    return t


def day_store(list_date: date, *, rehearsal: bool, store: Path = lists.STORE) -> Path:
    return lists.day_dirs(list_date, rehearsal=rehearsal, store=store)[1]


def _write_json(path: Path, record: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")


def _merge_funnel(folder: Path, counts: Mapping[str, Any]) -> dict[str, Any]:
    """The day's funnel, counts only (plan 7.3.2, scene 8)."""
    path = folder / "funnel.json"
    funnel = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    funnel.update(counts)
    _write_json(path, funnel)
    return funnel


# --- step 1: the screen --------------------------------------------------------------------------


def screen_sql(number: str) -> str:
    if number not in SCREEN_SQL:
        raise JobRefused(f"unknown screen number {number!r}; one of {sorted(SCREEN_SQL)}")
    return (
        UDF_SQL
        + f"""
WITH t AS (
  SELECT JSON_VALUE(args, '$[0]') AS src,
         JSON_VALUE(args, '$[1]') AS dst,
         SAFE_CAST(JSON_VALUE(args, '$[2]') AS INT64) AS amount_micro
  FROM `{DATASET}.decoded_events`
  WHERE address = @usdt AND event_signature = @transfer
    AND block_timestamp >= @start AND block_timestamp < @end
),
sides AS (
  SELECT src AS wallet, dst AS other, amount_micro FROM t
  WHERE amount_micro > 0 AND src IS NOT NULL
  UNION ALL
  SELECT dst AS wallet, src AS other, amount_micro FROM t
  WHERE amount_micro > 0 AND dst IS NOT NULL
),
per AS (
  SELECT wallet,
         COUNT(*) AS transfers_7d,
         SUM(amount_micro) / 1e6 AS usdt_7d,
         COUNT(DISTINCT other) AS counterparties_7d,
         MAX(amount_micro) / 1e6 AS largest_7d
  FROM sides
  GROUP BY wallet
),
top AS (
  SELECT wallet, {SCREEN_SQL[number]} AS value
  FROM per
  ORDER BY value DESC, wallet
  LIMIT @cap
)
SELECT tron_t(wallet) AS wallet, value, (SELECT COUNT(*) FROM per) AS active
FROM top
ORDER BY value DESC, wallet
"""
    )


def screen_params(t: datetime, cap: int) -> list[Any]:
    from google.cloud import bigquery

    s = settings()
    return [
        bigquery.ScalarQueryParameter("usdt", "STRING", bigquery_form(s["contracts"]["usdt"])),
        bigquery.ScalarQueryParameter("transfer", "STRING", TRANSFER),
        bigquery.ScalarQueryParameter("start", "TIMESTAMP", t - timedelta(days=SCREEN_DAYS)),
        bigquery.ScalarQueryParameter("end", "TIMESTAMP", t),
        bigquery.ScalarQueryParameter("cap", "INT64", cap),
    ]


def screen(
    list_date: date,
    client: GuardedClient,
    choices: Choices,
    *,
    rehearsal: bool,
    approved_bytes: int | None,
    store: Path = lists.STORE,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
) -> dict[str, Any]:
    """Dry-run the screen (approved_bytes None), or run it within the approved bytes and keep the
    wallets it returns. Returns counts only."""
    t = check_run(list_date, rehearsal=rehearsal, lock=lock, progress=progress)
    sql, params = screen_sql(choices.screen_number), screen_params(t, choices.screen_cap)
    purpose = f"p12-screen-{'rehearsal' if rehearsal else 'live'}"
    if approved_bytes is None:
        n = client.dry_run(sql, purpose=purpose, params=params)
        return {"step": "screen", "dry_run_bytes": n, "dry_run_gb": round(n / 1e9, 2)}
    job = client.run(sql, purpose=purpose, params=params, limit_bytes=approved_bytes)
    rows = [(r.wallet, float(r.value), int(r.active)) for r in job.result()]
    bad = sum(not is_address(w) for w, _, _ in rows)
    if bad:
        raise JobRefused(f"{bad} screened wallets are not valid TRON addresses")
    kept = pl.DataFrame(
        [(w, v) for w, v, _ in rows],
        schema={"wallet": pl.String, "value": pl.Float64},
        orient="row",
    )
    folder = day_store(list_date, rehearsal=rehearsal, store=store)
    folder.mkdir(parents=True, exist_ok=True)
    kept.write_parquet(folder / "screen.parquet")
    counts = {
        "cutoff_utc": t.isoformat().replace("+00:00", "Z"),
        "screen_number": choices.screen_number,
        "screen_cap": choices.screen_cap,
        "active_7d": rows[0][2] if rows else 0,
        "screened": kept.height,
        "screen_bytes_billed": int(getattr(job, "total_bytes_billed", 0) or 0),
    }
    _merge_funnel(folder, counts)
    return {"step": "screen", **counts}


# --- step 2: the history -------------------------------------------------------------------------


def voted_before(registry: pl.DataFrame, t: datetime) -> set[str]:
    """Wallets whose first public vote or freeze came before t (controls.stops)."""
    return set(controls.stops(registry).filter(pl.col("stop") < t)["wallet"].to_list())


def listed_before(
    list_date: date, *, rehearsal: bool, store: Path = lists.STORE, days: int | None = None
) -> set[str]:
    """Wallets on a list of the same kind in the relist days before (6.9; replay.warn's rule:
    a wallet is listed again only when more than 30 days have passed)."""
    days = int(settings()["warnings"]["relist_after_days"]) if days is None else days
    found: set[str] = set()
    for k in range(1, days):
        d = list_date - timedelta(days=k)
        path = day_store(d, rehearsal=rehearsal, store=store) / "list.json"
        if path.is_file():
            found.update(e["wallet"] for e in json.loads(path.read_text("utf-8"))["entries"])
    return found


def check_registry(t: datetime, summary: Path = REGISTRY_SUMMARY) -> None:
    """Votes up to the cut-off must be in the registry before wallets are skipped (P1 refresh)."""
    if not summary.is_file():
        raise JobRefused("no registry summary: build or refresh the registry (P1) first")
    built = datetime.fromisoformat(json.loads(summary.read_text("utf-8"))["built_utc"])
    if built < t:
        raise JobRefused(
            f"the registry was built at {built:%Y-%m-%d %H:%M} UTC, before the cut-off; refresh it "
            "(P1) so that every vote up to the cut-off is known"
        )


def _log_index(src: str, dst: str, amount: int, k: int) -> int:
    """TronGrid's account records carry no log index. A transfer seen from both its sides must
    get the same key, so the index is a hash of what the transfer is, not of where it appears."""
    digest = hashlib.sha256(f"{src}|{dst}|{amount}|{k}".encode()).digest()
    return int.from_bytes(digest[:7], "big")


def to_transfers(
    records: Iterable[Mapping[str, Any]], contract: str, start_ms: int, end_ms: int
) -> tuple[pl.DataFrame, int]:
    """One wallet's TronGrid account records as the pull's columns (ts, tx, log_index, src, dst,
    amount_micro): Transfer records of the contract in [start_ms, end_ms) only. Zero-value records
    are left out (plan 2.4) and counted. Identical transfers within one transaction are told apart
    by their order within this one view, so both of a transfer's sides give it the same key."""
    seen: dict[tuple[str, str, str, int], int] = {}
    rows, zero = [], 0
    for r in records:
        if r.get("type") != "Transfer" or (r.get("token_info") or {}).get("address") != contract:
            continue
        if not r.get("from") or not r.get("to"):
            continue
        ms = int(r["block_timestamp"])
        if not start_ms <= ms < end_ms:
            continue
        amount = int(r["value"])
        if amount == 0:
            zero += 1
            continue
        key = (r["transaction_id"], r["from"], r["to"], amount)
        k = seen.get(key, 0)
        seen[key] = k + 1
        rows.append((ms, r["transaction_id"], _log_index(r["from"], r["to"], amount, k), *key[1:]))
    frame = pl.DataFrame(
        rows,
        schema={
            "ms": pl.Int64,
            "tx": pl.String,
            "log_index": pl.Int64,
            "src": pl.String,
            "dst": pl.String,
            "amount_micro": pl.Int64,
        },
        orient="row",
    ).with_columns(
        pl.from_epoch("ms", time_unit="ms").dt.replace_time_zone("UTC").cast(TS).alias("ts")
    )
    return frame.select(list(TRANSFER_SCHEMA)), zero


def refusal(exc: httpx.HTTPError) -> str:
    """What TronGrid said to a call that failed after the client's retries, with any address
    and the key left out, since the text is printed and kept in the day's counts."""
    if isinstance(exc, httpx.HTTPStatusError):
        said = " ".join(exc.response.text.split())
        key = exc.request.headers.get("TRON-PRO-API-KEY")
        if key:
            said = said.replace(key, "(the key)")
        text = f"TronGrid answered {exc.response.status_code}: {said[:160]}"
    else:
        text = f"TronGrid could not be reached ({type(exc).__name__})"
    return ADDRESS_TEXT.sub("(an address)", text)


def _transfers_of(
    views: list[list[dict]], contract: str, start_ms: int, end_ms: int
) -> tuple[pl.DataFrame, int]:
    """The transfers of the wallets read (a transfer seen from both sides appears twice; the
    caller keeps each once) and the number of zero-value records left out."""
    done = [to_transfers(view, contract, start_ms, end_ms) for view in views]
    empty = to_transfers([], contract, start_ms, end_ms)[0]
    return pl.concat([empty, *(frame for frame, _ in done)]), sum(n for _, n in done)


def _saved(parts: Path) -> tuple[list[pl.DataFrame], dict[str, str], int, int]:
    """What earlier runs of the same day saved: transfers, the wallets finished, calls and
    zero-value records. A part counts only once its .json is written, after its .parquet."""
    frames: list[pl.DataFrame] = []
    finished: dict[str, str] = {}
    calls = zero = 0
    for meta_file in sorted(parts.glob("part-*.json")):
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        frames.append(pl.read_parquet(meta_file.with_suffix(".parquet")))
        finished.update(meta["status"])
        calls += int(meta["calls"])
        zero += int(meta["zero_value_records"])
    return frames, finished, calls, zero


def _save(
    parts: Path, frame: pl.DataFrame, finished: dict[str, str], calls: int, zero: int
) -> None:
    parts.mkdir(parents=True, exist_ok=True)
    base = parts / f"part-{len(list(parts.glob('part-*.json'))) + 1:04d}"
    frame.write_parquet(base.with_suffix(".parquet"))
    meta = {"status": finished, "calls": calls, "zero_value_records": zero}
    tmp = base.with_suffix(".tmp")
    tmp.write_text(json.dumps(meta), encoding="utf-8")
    tmp.replace(base.with_suffix(".json"))


def read_history(
    wallets: list[str],
    tron: Any,
    quota: Any,
    t: datetime,
    choices: Choices,
    *,
    parts: Path | None = None,
    every: int | None = None,
    until: datetime | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> tuple[pl.DataFrame, pl.DataFrame, dict[str, Any]]:
    """Each wallet's USDT transfers in the 180 days before t, one page at a time, within the
    run's call budget and the daily quota. Returns the transfers (each once), the status of each
    wallet (read, history_cut, not_read) and counts.

    With a parts folder, the progress is saved there every CHECKPOINT_WALLETS wallets finished,
    and a run stopped by anything (a laptop asleep, a restart) picks up where it stopped, with the
    calls already spent counted against the same budget.

    TronGrid publishes no fixed daily limit and refuses a key once its day is used up (4 December
    2026: after about 15,000 calls). A call that still fails after the client's retries ends the
    reading: what was read is kept, the wallet in progress and the rest are not_read, and the
    counts say why ("stopped"). If nothing at all was read that day, nothing is kept and the step
    is refused, so the same command can run it later the same day.

    With `until` (a live list: 23:30 UTC of its date), no wallet is started after that time, so
    the list is scored and sealed on its own date: the rest are not_read, and the counts say why.
    If nothing was read by then, the step is refused: a missed day stays without a list."""
    contract = settings()["contracts"]["usdt"]
    end_ms = int(t.timestamp() * 1000)
    start_ms = end_ms - HISTORY_DAYS * controls.DAY_MS
    every = every or CHECKPOINT_WALLETS
    frames, earlier, calls, zero = _saved(parts) if parts is not None else ([], {}, 0, 0)
    status: dict[str, str] = dict(earlier)
    stopped = ""
    views: list[list[dict]] = []  # wallets read since the last save
    finished: dict[str, str] = {}  # and their statuses
    calls_since = 0
    for wallet in wallets:
        if wallet in earlier:
            continue
        if not stopped and until is not None and clock() >= until:
            if calls == 0:
                raise JobRefused(
                    f"a live list is read until {until:%H:%M} UTC of its date, to be sealed that "
                    "day; nothing was read, and a missed day stays without a list"
                )
            stopped = f"its reading time ended at {until:%H:%M} UTC, to seal it on its own date"
        if stopped or calls >= choices.calls_per_run or not quota.allows(1):
            status[wallet] = "not_read"
            continue
        pages = tron.account_trc20_pages(wallet, contract, start_ms, end_ms - 1)
        got: list[dict] = []
        complete, n = False, 0
        while n < choices.pages_per_wallet:
            if calls >= choices.calls_per_run or not quota.allows(1):
                break
            try:
                page, more = next(pages)
            except httpx.HTTPError as exc:
                if calls == 0:
                    raise JobRefused(
                        f"{refusal(exc)}; nothing was read, so run the same command later today"
                    ) from exc
                stopped = refusal(exc)
                break
            calls += 1
            calls_since += 1
            n += 1
            quota.spend(1)
            got.extend(page)
            if not more:
                complete = True
                break
        if complete:
            views.append(got)
            status[wallet] = "read"
        else:
            status[wallet] = "history_cut" if n == choices.pages_per_wallet else "not_read"
        if status[wallet] != "not_read":
            finished[wallet] = status[wallet]
        if parts is not None and len(finished) >= every:
            frame, n_zero = _transfers_of(views, contract, start_ms, end_ms)
            _save(parts, frame, finished, calls_since, n_zero)
            frames.append(frame)
            zero += n_zero
            views, finished, calls_since = [], {}, 0
    frame, n_zero = _transfers_of(views, contract, start_ms, end_ms)
    transfers = pl.concat([*frames, frame]).unique(
        subset=["tx", "log_index"], keep="first", maintain_order=True
    )
    zero += n_zero
    statuses = pl.DataFrame(
        [(w, status[w]) for w in wallets],
        schema={"wallet": pl.String, "read": pl.String},
        orient="row",
    )
    counts: dict[str, Any] = {
        "calls": calls,
        "zero_value_records": zero,
        "transfers": transfers.height,
    }
    for name in ("read", "history_cut", "not_read"):
        counts[f"history_{name}"] = statuses.filter(pl.col("read") == name).height
    if earlier:
        counts["resumed_wallets"] = sum(w in earlier for w in wallets)
    if stopped:
        counts["stopped"] = stopped
    return transfers, statuses, counts


def history(
    list_date: date,
    tron: Any,
    quota: Any,
    choices: Choices,
    *,
    rehearsal: bool,
    registry: Path = REGISTRY,
    registry_summary: Path = REGISTRY_SUMMARY,
    store: Path = lists.STORE,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> dict[str, Any]:
    t = check_run(list_date, rehearsal=rehearsal, lock=lock, progress=progress)
    check_registry(t, registry_summary)
    folder = day_store(list_date, rehearsal=rehearsal, store=store)
    screened = pl.read_parquet(folder / "screen.parquet")["wallet"].to_list()
    voted = voted_before(pl.read_parquet(registry), t)
    listed = listed_before(list_date, rehearsal=rehearsal, store=store)
    todo = [w for w in screened if w not in voted and w not in listed]
    parts = folder / PARTS
    until = read_until(list_date, choices, rehearsal=rehearsal)
    transfers, statuses, counts = read_history(
        todo, tron, quota, t, choices, parts=parts, until=until, clock=clock
    )
    skipped = pl.DataFrame(
        [
            (w, "skipped_voted" if w in voted else "skipped_listed")
            for w in screened
            if w not in todo
        ],
        schema={"wallet": pl.String, "read": pl.String},
        orient="row",
    )
    transfers.write_parquet(folder / "history.parquet")
    pl.concat([statuses, skipped]).write_parquet(folder / "history_status.parquet")
    shutil.rmtree(parts, ignore_errors=True)  # its content is in the two files now
    counts = {
        "skipped_voted": sum(w in voted for w in screened),
        "skipped_listed": sum(w in listed and w not in voted for w in screened),
        **counts,
    }
    _merge_funnel(folder, counts)
    return {"step": "history", **counts}


# --- step 3: the score ---------------------------------------------------------------------------


def features_at(
    wallets: list[str], transfers: pl.DataFrame, facts: pl.DataFrame, t: datetime
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The observations of the wallets at t, with their statuses, and their features in both
    versions, computed by frostline.features.build and frostline.controls.sets."""
    obs = pl.DataFrame(
        {"obs_id": list(range(len(wallets))), "wallet": wallets},
        schema={"obs_id": pl.Int64, "wallet": pl.String},
    ).with_columns(pl.lit(t).cast(TS).alias("t"))
    sd = clean.sides(clean.classify(transfers), wallets)
    features = build.compute(obs, sd, facts)["features"]
    clean_f = features.filter(pl.col("version") == "clean")
    obs = controls.statuses(
        obs.join(controls.history_at(obs, sd), on="obs_id", how="left"),
        clean_f,
        pl.DataFrame(schema=GUARD_SCHEMA),
    )
    return obs, features


def rank_band(rank: int, edges: tuple[int, ...]) -> str:
    """The rank band of the rank-th wallet above the line (1 is the highest). The lock's bands
    are 1-10, 11-25 and 26-plus (section 11); with no edges every entry gets "all"."""
    if not edges:
        return "all"
    low = 1
    for edge in edges:
        if rank <= edge:
            return f"{low}-{edge}"
        low = edge + 1
    return f"{low}-plus"


def load_kept(report: Path = TUNE_REPORT, models: Path = MODELS) -> tuple[Any, str, float]:
    """The kept model, its feature set and its line, after checking the file's SHA-256 against
    the Tune report (and so against the lock, section 2)."""
    kept = json.loads(report.read_text(encoding="utf-8"))["kept_model"]
    path = models / f"{kept['name']}-{kept['feature_set']}.joblib"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != kept["file_sha256"]:
        raise JobRefused(f"{path.name}: its SHA-256 is not the one in the Tune report; not scored")
    return joblib.load(path), kept["feature_set"], float(kept["line"])


def above_line(
    obs: pl.DataFrame,
    features: pl.DataFrame,
    model: Any,
    feature_set: str,
    line: float,
    choices: Choices,
    version: str = "full",
) -> tuple[list[tuple[str, str]], dict[str, int]]:
    """The wallets at or above the line, highest first, with their rank bands. The scores stay
    in memory: they are never written or printed."""
    scored = obs.filter(pl.col("status") == "scored").join(
        features.filter(pl.col("version") == version).drop("version"), on="obs_id"
    )
    counts = {f"status_{k}": v for k, v in obs.group_by("status").len().iter_rows()}
    if scored.is_empty():
        return [], {**counts, "above_line": 0}
    values = np.asarray(model.score(data.matrix(scored, data.columns(feature_set))), dtype=float)
    order = np.argsort(-values, kind="stable")
    wallets = scored["wallet"].to_list()
    keep = [wallets[i] for i in order if values[i] >= line]
    entries = [(w, rank_band(r, choices.rank_band_edges)) for r, w in enumerate(keep, start=1)]
    return entries, {**counts, "above_line": len(entries)}


def write_statuses(
    folder: Path, obs: pl.DataFrame, history: pl.DataFrame, listed: set[str]
) -> Path:
    """Each screened wallet's status on the day, never its score: listed, below_line, a set-aside
    status (not_enough_history, very_busy, history_cut, not_read) or skipped. The judging counts
    set-aside wallets apart from misses (plan 6.9). Private, like every file of the job."""
    on_list = pl.Series(sorted(listed), dtype=pl.String).implode()
    read = obs.select(
        "wallet",
        pl.when(pl.col("status") != "scored")
        .then(pl.col("status"))
        .when(pl.col("wallet").is_in(on_list))
        .then(pl.lit("listed"))
        .otherwise(pl.lit("below_line"))
        .alias("status"),
    )
    others = history.filter(pl.col("read") != "read").select(
        "wallet", pl.col("read").alias("status")
    )
    path = folder / "statuses.parquet"
    pl.concat([read, others]).sort("wallet").write_parquet(path)
    return path


def write_list(folder: Path, entries: list[tuple[str, str]]) -> Path:
    path = folder / "list.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["wallet", "rank_band"])
        writer.writerows(entries)
    return path


def score(
    list_date: date,
    choices: Choices,
    *,
    rehearsal: bool,
    facts: pl.DataFrame | None = None,
    kept: tuple[Any, str, float] | None = None,
    store: Path = lists.STORE,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
) -> dict[str, Any]:
    t = check_run(list_date, rehearsal=rehearsal, lock=lock, progress=progress)
    folder = day_store(list_date, rehearsal=rehearsal, store=store)
    statuses = pl.read_parquet(folder / "history_status.parquet")
    wallets = statuses.filter(pl.col("read") == "read")["wallet"].to_list()
    transfers = pl.read_parquet(folder / "history.parquet")
    if facts is None:
        from frostline import kg

        facts = build.local_facts(kg.load_edges())
    model, feature_set, line = kept or load_kept()
    obs, features = features_at(wallets, transfers, facts, t)
    entries, counts = above_line(obs, features, model, feature_set, line, choices)
    write_list(folder, entries)
    write_statuses(folder, obs, statuses, {w for w, _ in entries})
    counts = {"rank_band_edges": list(choices.rank_band_edges), **counts}
    _merge_funnel(folder, counts)
    return {"step": "score", **counts}


# --- the whole day, one command (plan 6.9, steps 1 to 4) ------------------------------------------


@dataclass
class Outside:
    """What a run reaches beyond the laptop. The BigQuery and TronGrid clients are made only when
    a step needs them, so a resumed run needs nothing for the steps already done. Tests pass
    stand-ins for all of it."""

    bigquery: Callable[[], Any]
    tron: Callable[[], Any]
    quota: Any
    refresh: Callable[[Any, Any], dict[str, Any]]
    stamp_file: Callable[[Path], Path]
    upgrade_file: Callable[[Path], bool]
    write_seal: Callable[..., dict[str, Any]]
    git: Callable[[list[str]], tuple[int, str]] | None
    backup: Callable[[], dict[str, Any]] | None = None


def run_git(args: list[str], repo: Path = ROOT) -> tuple[int, str]:
    done = subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return done.returncode, (done.stdout + done.stderr).strip()


def real_outside(*, publish: bool = True) -> Outside:
    """The real services. The encrypted backup of the store is made after each list when .env
    sets FROSTLINE_BACKUP_DIR and FROSTLINE_BACKUP_PASSWORD (frostline.trial.backup)."""
    from frostline.live.quota import DailyQuota
    from frostline.trial import backup
    from frostline.trongrid import TronGrid

    folder = os.environ.get("FROSTLINE_BACKUP_DIR", "").strip()
    password = os.environ.get("FROSTLINE_BACKUP_PASSWORD", "")
    return Outside(
        bigquery=GuardedClient,
        tron=TronGrid,
        quota=DailyQuota(QUOTA_FILE),
        refresh=refresh_registry,
        stamp_file=stamp.stamp_file,
        upgrade_file=stamp.upgrade_file,
        write_seal=blocks.write_seal,
        git=run_git if publish else None,
        backup=partial(backup.make, Path(folder), password.encode())
        if folder and password
        else None,
    )


def check_free_tier(
    n: int, now: datetime, *, free_tier: int = FREE_TIER_BYTES, query_log: Path = QUERY_LOG
) -> int:
    """Refuse a query that would take this month's billed bytes past BigQuery's free tier:
    spending real money is Kartik's decision (CLAUDE.md). Returns the bytes billed so far."""
    used = month_billed(now.strftime("%Y-%m"), query_log)
    if used + billing_cap(n) > free_tier:
        raise JobRefused(
            f"the screen would take this month's BigQuery bytes to "
            f"{(used + billing_cap(n)) / 1e9:.1f} GB, past the free {free_tier / 1e9:.1f} GB; "
            "spending real money is Kartik's decision"
        )
    return used


def refresh_registry(tron: Any, quota: Any) -> dict[str, Any]:
    """P1's refresh before the history step skips voted wallets: new freeze and vote events from
    TronGrid (append-only), the registry with its audit check, and the evidence graph. Its calls
    come out of the day's quota."""
    from frostline import kg
    from frostline.registry import build as registry_build
    from frostline.registry import pull as registry_pull

    if not quota.allows(1):
        raise JobRefused("today's TronGrid quota is used up (plan 7.2)")
    added = registry_pull.pull_all(tron)
    quota.spend(added["calls"])
    summary = registry_build.build()
    if summary["audit_differences"]:
        raise JobRefused(
            "the refreshed registry no longer reproduces the audited numbers: "
            + ", ".join(summary["audit_differences"])
        )
    kg.build()
    return {
        "registry_calls": added["calls"],
        "events_added": sum(v for k, v in added.items() if k != "calls"),
    }


def upgrade_earlier(
    list_date: date, outside: Outside, *, rehearsal: bool, public: Path = lists.PUBLIC
) -> tuple[dict[str, str], list[Path]]:
    """Ask the calendars for the Bitcoin part of earlier days' proofs, and write each day's seal
    time once its proof is confirmed. Waiting is normal for some hours, so nothing here stops the
    run. Returns each day's state and the public files that changed."""
    base = public / "rehearsals" if rehearsal else public
    state: dict[str, str] = {}
    files: list[Path] = []
    for proof in sorted(base.glob("????-??-??/root.json.ots")):
        day = date.fromisoformat(proof.parent.name)
        if day >= list_date or (proof.parent / "seal.json").is_file():
            continue
        try:
            if outside.upgrade_file(proof):
                files.append(proof)
            if not stamp.proof_summary(proof)["bitcoin_heights"]:
                state[day.isoformat()] = "waiting for Bitcoin"
                continue
            outside.write_seal(day, rehearsal=rehearsal, public=public)
            files += [proof, proof.parent / "seal.json"]
            state[day.isoformat()] = "seal time written"
        except Exception as exc:  # noqa: BLE001 - a calendar or explorer is down: the next run tries
            state[day.isoformat()] = f"not yet ({type(exc).__name__})"
    return state, list(dict.fromkeys(files))


def _last(out: str) -> str:
    """git's first error line, else its last line."""
    lines = [line for line in out.strip().splitlines() if line.strip()]
    errors = [line for line in lines if line.startswith(("error:", "fatal:"))]
    return errors[0] if errors else (lines[-1] if lines else "no message")


def publish(
    files: list[Path],
    message: str,
    git: Callable[[list[str]], tuple[int, str]],
    repo: Path = ROOT,
) -> str:
    """Commit these public files and nothing else, then pull and push (plan 6.9: a root is pushed
    within an hour of sealing). A commit left unpushed by an earlier run is pushed now. A failed
    pull is undone, so the laptop is never left in the middle of a merge."""
    rel = [f.relative_to(repo).as_posix() for f in dict.fromkeys(files) if f.is_file()]
    if not rel:
        return "nothing to publish"
    code, changed = git(["status", "--porcelain", "--", *rel])
    if code:
        return f"not published: git status failed: {_last(changed)}"
    if changed:
        for args in (["add", "--", *rel], ["commit", "-m", message, "--", *rel]):
            code, out = git(args)
            if code:
                return f"not published: git {args[0]} failed: {_last(out)}"
    code, ahead = git(["log", "--oneline", "@{u}..HEAD", "--", *rel])
    if code == 0 and not ahead:
        return "published before"
    code, out = git(["pull", "--no-rebase", "--no-edit"])
    if code:
        git(["merge", "--abort"])
        return f"committed, not pushed: git pull failed: {_last(out)}; push by hand"
    code, out = git(["push"])
    if code:
        return f"committed, not pushed: git push failed: {_last(out)}; push by hand"
    return "published"


def run_day(
    list_date: date,
    outside: Outside,
    *,
    rehearsal: bool,
    choices: Choices | None = None,
    kept: tuple[Any, str, float] | None = None,
    facts: pl.DataFrame | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    say: Callable[[str], None] = lambda _: None,
    free_tier: int = FREE_TIER_BYTES,
    query_log: Path = QUERY_LOG,
    registry: Path = REGISTRY,
    registry_summary: Path = REGISTRY_SUMMARY,
    store: Path = lists.STORE,
    public: Path = lists.PUBLIC,
    repo: Path = ROOT,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
) -> dict[str, Any]:
    """The day's whole run: every step not yet done, in order, then the earlier days' proofs and
    the publishing. A refusal (the lock, the date, the free tier, a failed check) stops it; a
    calendar or git failure is reported in "problems" and the same command later finishes it.
    Returns counts, the root and what each step did, never a wallet."""
    gates = {"lock": lock, "progress": progress}
    t = check_run(list_date, rehearsal=rehearsal, **gates)
    if not rehearsal and list_date != clock().date():
        raise JobRefused(
            f"a live list is made on its own date (UTC): {list_date} is not today "
            f"({clock().date()}); a missed day stays without a list"
        )
    choices = choices or default_choices()
    folder = day_store(list_date, rehearsal=rehearsal, store=store)
    pub_dir, _ = lists.day_dirs(list_date, rehearsal=rehearsal, public=public, store=store)
    root_file = pub_dir / "root.json"

    def has(*names: str) -> bool:
        return all((folder / name).is_file() for name in names)

    sealed = root_file.is_file()
    scored = sealed or has("list.csv", "statuses.parquet")
    read = scored or has("history.parquet", "history_status.parquet")
    screened = read or has("screen.parquet")
    done: dict[str, Any] = {
        "list_date": list_date.isoformat(),
        "kind": "rehearsal" if rehearsal else "live",
    }
    problems: list[str] = []
    if not scored:
        kept = kept or load_kept()  # its fingerprint is checked before a byte or call is spent

    if screened:
        done["screen"] = "done before"
    else:
        client = outside.bigquery()
        dry = screen(
            list_date,
            client,
            choices,
            rehearsal=rehearsal,
            approved_bytes=None,
            store=store,
            **gates,
        )
        n = dry["dry_run_bytes"]
        used = check_free_tier(n, clock(), free_tier=free_tier, query_log=query_log)
        done["screen"] = screen(
            list_date, client, choices, rehearsal=rehearsal, approved_bytes=n, store=store, **gates
        )
        done["screen"]["month_billed_before_gb"] = round(used / 1e9, 2)
    say(f"screen: {json.dumps(done['screen'])}")

    if read:
        done["history"] = "done before"
    else:
        tron = outside.tron()
        try:
            check_registry(t, registry_summary)
        except JobRefused:
            done["registry"] = outside.refresh(tron, outside.quota)
            say(f"registry: {json.dumps(done['registry'])}")
        done["history"] = history(
            list_date,
            tron,
            outside.quota,
            choices,
            rehearsal=rehearsal,
            registry=registry,
            registry_summary=registry_summary,
            store=store,
            clock=clock,
            **gates,
        )
        if done["history"].get("stopped"):
            problems.append(
                f"history: stopped early, {done['history']['stopped']}; "
                f"{done['history']['history_not_read']} wallets not read, counted as set aside"
            )
    say(f"history: {json.dumps(done['history'])}")

    if scored:
        done["score"] = "done before"
    else:
        done["score"] = score(
            list_date, choices, rehearsal=rehearsal, facts=facts, kept=kept, store=store, **gates
        )
    say(f"score: {json.dumps(done['score'])}")

    if sealed:
        done["seal"] = "done before"
        record = lists.load_public(list_date, rehearsal=rehearsal, public=public)
    else:
        entries = lists.read_list_csv(folder / "list.csv")
        record = lists.seal(
            entries, list_date, rehearsal=rehearsal, now=clock(), public=public, store=store
        )
        done["seal"] = "sealed"
    done.update({k: record[k] for k in ("size", "root", "sealed_utc")})
    say(f"seal: size {record['size']}, root {record['root']}")

    proof = stamp.ots_path(root_file)
    if proof.is_file():
        done["stamp"] = "done before"
    else:
        try:
            outside.stamp_file(root_file)
            done["stamp"] = "sent to the calendars"
        except Exception as exc:  # noqa: BLE001 - the root is still published; the next run stamps
            done["stamp"] = "failed"
            problems.append(f"stamp: {exc}")
    say(f"stamp: {done['stamp']}")

    done["earlier_proofs"], changed = upgrade_earlier(
        list_date, outside, rehearsal=rehearsal, public=public
    )
    if outside.git is None:
        done["publish"] = "not asked"
    else:
        kind = "Rehearsal list" if rehearsal else "List"
        message = f"{kind} of {list_date}: size {record['size']}, root {record['root'][:16]}"
        if changed:
            days = sorted({f.parent.name for f in changed})
            message += f"; the Bitcoin proofs of {', '.join(days)}"
        done["publish"] = publish([root_file, proof, *changed], message, outside.git, repo)
        if not done["publish"].startswith("published"):
            problems.append(f"publish: {done['publish']}")
    say(f"publish: {done['publish']}")

    if outside.backup is not None:
        try:
            done["backup"] = outside.backup()
        except Exception as exc:  # noqa: BLE001 - the list is sealed and out; back up by hand
            done["backup"] = "failed"
            problems.append(f"backup: {exc}")
        say(f"backup: {json.dumps(done['backup'])}")
    done["problems"] = problems
    return done


# --- the command line ----------------------------------------------------------------------------


def _edges(text: str) -> tuple[int, ...]:
    edges = tuple(int(x) for x in text.split(",") if x.strip())
    if list(edges) != sorted(set(edges)) or any(e <= 0 for e in edges):
        raise argparse.ArgumentTypeError("rank band edges must rise, for example 10,25")
    return edges


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.trial.daily")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("screen", "history", "score"):
        p = sub.add_parser(name)
        p.add_argument("--date", type=date.fromisoformat, required=True)
        p.add_argument("--rehearsal", action="store_true")
    s = sub.choices["screen"]
    how = s.add_mutually_exclusive_group(required=True)
    how.add_argument("--dry-run", action="store_true")
    how.add_argument("--approved-bytes", type=int)
    s.add_argument("--number", choices=sorted(SCREEN_SQL))
    s.add_argument("--cap", type=int)
    r = sub.add_parser("run")
    r.add_argument("--date", type=date.fromisoformat, help="the list date; today (UTC) if left out")
    r.add_argument("--rehearsal", action="store_true")
    r.add_argument("--no-publish", action="store_true", help="commit and push nothing")
    for name in ("history", "run"):
        sub.choices[name].add_argument("--calls", type=int)
        sub.choices[name].add_argument("--pages", type=int)
    sub.choices["score"].add_argument("--bands", type=_edges)
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.cmd == "run" and args.rehearsal and args.date is None:
        parser.error("a rehearsal needs --date")

    load_env()
    choices = default_choices()
    if args.cmd == "run":
        choices = replace(
            choices,
            calls_per_run=args.calls or choices.calls_per_run,
            pages_per_wallet=args.pages or choices.pages_per_wallet,
        )
        try:
            result = run_day(
                args.date or datetime.now(UTC).date(),
                real_outside(publish=not args.no_publish),
                rehearsal=args.rehearsal,
                choices=choices,
                say=lambda line: print(line, flush=True),
            )
        except (JobRefused, QueryRefused, lists.SealRefused) as exc:
            raise SystemExit(f"refused: {exc}") from exc
        print(json.dumps(result))
        return 1 if result["problems"] else 0
    try:
        result = _one_step(args, choices)
    except (JobRefused, QueryRefused) as exc:
        raise SystemExit(f"refused: {exc}") from exc
    print(json.dumps(result))
    return 1 if result.get("stopped") else 0


def _one_step(args: argparse.Namespace, choices: Choices) -> dict[str, Any]:
    if args.cmd == "screen":
        choices = replace(
            choices,
            screen_number=args.number or choices.screen_number,
            screen_cap=args.cap or choices.screen_cap,
        )
        return screen(
            args.date,
            GuardedClient(),
            choices,
            rehearsal=args.rehearsal,
            approved_bytes=None if args.dry_run else args.approved_bytes,
        )
    if args.cmd == "history":
        from frostline.live.quota import DailyQuota
        from frostline.trongrid import TronGrid

        choices = replace(
            choices,
            calls_per_run=args.calls or choices.calls_per_run,
            pages_per_wallet=args.pages or choices.pages_per_wallet,
        )
        return history(
            args.date, TronGrid(), DailyQuota(QUOTA_FILE), choices, rehearsal=args.rehearsal
        )
    choices = replace(choices, rank_band_edges=args.bands or choices.rank_band_edges)
    return score(args.date, choices, rehearsal=args.rehearsal)


if __name__ == "__main__":
    raise SystemExit(main())
