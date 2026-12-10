"""The held-out check (plan 6.9; analysis lock, section 11).

    uv run python -m frostline.evaluate.heldout dry-run                    # bytes (free)
    uv run python -m frostline.evaluate.heldout pull --approved-bytes N
    uv run python -m frostline.evaluate.heldout check

The days from 1 November 2026 to the day before the lock stayed untouched until the lock. They
are pulled after it and scored once, in the daily rhythm of the Test replay, with the locked
model and line. Every step refuses to run before the lock is recorded.

The pull (plan 2.3) runs the main pull's query (frostline.pull.transfers) over the days from 1
November to the lock day. It reads the seed list fixed on 26 November plus every wallet the
registry holds at the time of the pull. The registry is the census of wallets voted on or frozen
(P1). Wallets that entered it after the seed list was fixed have no history in the main pull,
so for them only the same query also reads the months before 1 November that hold the 180 days
the features read (plan 3.1). For those months the query also returns the hash sample's
transfers, which the main pull already holds; they are dropped on load. For those wallets "real
payments so far" (plan 2.5) counts from the first month read, as for a live list, which reads
180 days of history (plan 6.9). The registry is copied
at the pull (data/interim/heldout), because each daily list refreshes its own, and the evidence
graph is built from the copy.

The census date is the moment that registry was built: the check knows no vote after it, and it
must lie after the held-out days. Population, scores, warnings and judging are those of the Test
replay (frostline.evaluate.replay; lock, section 10):

- every registry wallet that is active and not yet voted on, with weight 1, and the Test part of
  the hash sample outside the registry, each standing for 600 wallets;
- a warning for a score at or above the line, not again within 30 days;
- warnings are judged once their 30 days end inside the held-out days; votes are judged when
  their 30 days before lie inside them.

Warnings still open at the census date are counted apart, as right so far or pending (plan 6.9).
The replay starts on 1 November with no earlier warnings, so its first days may warn wallets that
a running list would have skipped. The report holds counts only, no address (plan 10.1), and the
check refuses to score the held-out days a second time.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time as clock
from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import polars as pl

from frostline import bq, kg
from frostline.clean import transfers as clean
from frostline.config import INTERIM, RAW, ROOT, load_env, settings
from frostline.evaluate import replay
from frostline.features import build
from frostline.jsonl import append_jsonl, read_jsonl
from frostline.pull import transfers as main_pull
from frostline.tron import bigquery_form

RAW_DIR = RAW / "bigquery" / "heldout"
OUT = INTERIM / "heldout"
REPORT = ROOT / "reports" / "p5_heldout.json"
REGISTRY_FILES = ("wallets.parquet", "events.parquet", "proposals.parquet", "summary.json")
HISTORY_DAYS = max(settings()["moments"]["windows_days"])  # no feature reads more (plan 3.1)
SPLIT = "test"  # the part of the hash sample the held-out days score (module notes)
COLUMN = "score"
BEFORE_DAYS = 7  # the moment of the four checks (plan 6.7)
_PART = re.compile(r"^(A|B)-(\d{4})-(\d{2})$")
_AGREED = re.compile(r"^Agreed by: .+ · Date: (\d{1,2} [A-Z][a-z]+ \d{4})\s*$", re.M)


class Refused(RuntimeError):
    """The held-out check stopped before it read or scored anything."""


def check_lock(lock: Path = build.LOCK, progress: Path = build.PROGRESS) -> None:
    if not build.lock_recorded(lock, progress):
        raise Refused(
            "the held-out days stay untouched until the analysis lock is recorded (plan 6.6)"
        )


def lock_day(lock: Path = build.LOCK) -> date:
    """The day the lock was agreed (its last section); the held-out days end the day before."""
    found = _AGREED.search(lock.read_text(encoding="utf-8"))
    if not found:
        raise Refused(f"{lock.name}: no 'Agreed by: ... · Date: ...' line with a date")
    return datetime.strptime(found.group(1), "%d %B %Y").date()


def _midnight(d: date) -> datetime:
    return datetime.combine(d, time(0), UTC)


def held_out_days(day: date) -> list[datetime]:
    """Each held-out day at 00:00 UTC, the data cut-off of a daily run: 1 November to the day
    before the lock."""
    first = _midnight(settings()["splits"]["held_out_from"])
    last = _midnight(day) - replay.DAY
    if last < first:
        raise Refused(f"no held-out days before a lock on {day}")
    return [first + i * replay.DAY for i in range((last - first).days + 1)]


def _months(start: date, end: date) -> list[tuple[date, date]]:
    out = []
    while start < end:
        following = date(start.year + (start.month == 12), start.month % 12 + 1, 1)
        out.append((start, min(following, end)))
        start = following
    return out


def parts(day: date) -> list[tuple[str, date, date]]:
    """(kind, start, end) of each query: "B" for the months before 1 November that hold the 180
    days of history, read for the wallets the main pull lacks; "A" for 1 November to the lock
    day, read for every seed and registry wallet."""
    held = settings()["splits"]["held_out_from"]
    before = held - timedelta(days=HISTORY_DAYS)
    b = [("B", s, e) for s, e in _months(date(before.year, before.month, 1), held)]
    return b + [("A", s, e) for s, e in _months(held, day)]


def part_name(kind: str, start: date) -> str:
    return f"{kind}-{start:%Y-%m}"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# --- the census --------------------------------------------------------------------------------


def snapshot(registry_dir: Path = kg.REGISTRY, out: Path = OUT) -> Path:
    """Copy the registry as it stands and build its evidence graph, once: a pull that resumes,
    and the check, read the copy the pull began with."""
    copy = out / "registry"
    if not (copy / "summary.json").is_file():
        tmp = out / ".registry-tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        for name in REGISTRY_FILES:
            shutil.copy2(registry_dir / name, tmp / name)
        shutil.rmtree(copy, ignore_errors=True)
        os.replace(tmp, copy)
    if not (out / "kg" / "summary.json").is_file():
        kg.build(copy, out / "kg")
    return copy


def census(copy: Path) -> dict[str, Any]:
    summary = json.loads((copy / "summary.json").read_text(encoding="utf-8"))
    return {
        "built_utc": summary["built_utc"],
        "last_event_utc": summary["last_event_utc"],
        "wallets": summary["wallets"],
        "wallets_sha256": _sha256(copy / "wallets.parquet"),
    }


def check_census(info: dict[str, Any], day: date) -> datetime:
    """The census date, once it lies after the held-out days: the votes judged must be known."""
    built = datetime.fromisoformat(info["built_utc"])
    if built < _midnight(day):
        raise Refused(
            f"the registry was built at {built:%Y-%m-%d %H:%M} UTC, before the held-out days end "
            f"({day}); refresh it (P1) before the pull"
        )
    return built


def picked(
    registry: pl.DataFrame,
    seeds_path: Path = main_pull.SEEDS,
    official: str | None = None,
) -> tuple[list[str], list[str], str]:
    """Every wallet the "A" queries read (the fixed seed list and the registry), the wallets the
    "B" queries read (registry wallets outside the fixed list), both in BigQuery's form, and the
    seed list's SHA-256."""
    seeds, sha = main_pull.load_seeds(seeds_path)
    if sha != (official or settings()["pull"]["seed_sha256"]):
        raise Refused(
            "this seed list is not the one fixed before the main pull (plan 2.3): "
            f"its SHA-256 begins {sha[:12]}"
        )
    fixed = set(seeds)
    registry_bq = {bigquery_form(w) for w in registry["wallet"].to_list()}
    return sorted(fixed | registry_bq), sorted(registry_bq - fixed), sha


# --- the pull ----------------------------------------------------------------------------------


def _params(kind: str, start: date, end: date, everyone, topup, frozen) -> list:
    if kind == "A":
        return main_pull._params(start, end, everyone, frozen)
    return main_pull._params(start, end, topup, [])


def dry_run(gc: Any, todo, everyone, topup, frozen) -> dict[str, int]:
    """Bytes each query would process. Dry runs read no rows and are not charged."""
    return {
        part_name(k, s): gc.dry_run(
            main_pull.PULL_SQL,
            purpose=f"heldout-dry-{part_name(k, s)}",
            params=_params(k, s, e, everyone, topup, frozen),
        )
        for k, s, e in todo
    }


def _pulled(raw_dir: Path) -> dict[str, dict]:
    return {row["part"]: row for row in read_jsonl(raw_dir / "pulls.jsonl")}


def pull(
    gc: Any,
    approved_bytes: int,
    *,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
    registry_dir: Path = kg.REGISTRY,
    out: Path = OUT,
    raw_dir: Path = RAW_DIR,
    seeds_path: Path = main_pull.SEEDS,
    official: str | None = None,
    query_log: Path = bq.QUERY_LOG,
    now: datetime | None = None,
) -> list[dict]:
    """The held-out pull: one raw Parquet file per query; files already pulled are kept."""
    check_lock(lock, progress)
    day = lock_day(lock)
    copy = snapshot(registry_dir, out)
    info = census(copy)
    check_census(info, day)
    everyone, topup, seed_sha = picked(
        pl.read_parquet(copy / "wallets.parquet"), seeds_path, official
    )
    frozen = main_pull.load_frozen(copy / "wallets.parquet")
    earlier = _pulled(raw_dir)
    other = {
        p for p, row in earlier.items() if row["census_wallets_sha256"] != info["wallets_sha256"]
    }
    if other:
        raise Refused(f"{sorted(other)} were pulled for another registry copy; start again")
    todo = [(k, s, e) for k, s, e in parts(day) if part_name(k, s) not in earlier]
    sizes = dry_run(gc, todo, everyone, topup, frozen)
    total = sum(sizes.values())
    if total > approved_bytes:
        raise Refused(
            f"the dry runs total {total / 1e9:.1f} GB, "
            f"above the approved {approved_bytes / 1e9:.1f} GB"
        )
    month = (now or datetime.now(UTC)).strftime("%Y-%m")
    used = bq.month_billed(month, query_log)
    if used + sum(bq.billing_cap(n) for n in sizes.values()) > bq.FREE_TIER_BYTES:
        raise Refused(
            f"the pull would take {month}'s BigQuery bytes past the free tier "
            f"({(used + total) / 1e9:.1f} GB); spending real money is Kartik's decision"
        )
    raw_dir.mkdir(parents=True, exist_ok=True)
    import pyarrow.parquet as pq

    done = []
    for kind, start, end in todo:
        name = part_name(kind, start)
        began = clock.monotonic()
        job = gc.run(
            main_pull.PULL_SQL,
            purpose=f"heldout-pull-{name}",
            params=_params(kind, start, end, everyone, topup, frozen),
            limit_bytes=sizes[name],
        )
        table, route = main_pull._download(job)
        tmp = raw_dir / f"{name}.parquet.tmp"
        pq.write_table(table, tmp)
        os.replace(tmp, raw_dir / f"{name}.parquet")
        counts: dict[str, int] = {}
        for p in table.column("part").to_pylist():
            counts[p] = counts.get(p, 0) + 1
        row = {
            "part": name,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "finished_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "job_id": job.job_id,
            "bytes_billed": int(job.total_bytes_billed or 0),
            "rows_by_part": counts,
            "route": route,
            "seconds": round(clock.monotonic() - began, 1),
            "seed_sha256": seed_sha,
            "wallets_read": len(everyone) if kind == "A" else len(topup),
            "frozen_wallets": len(frozen) if kind == "A" else 0,
            "census_built_utc": info["built_utc"],
            "census_wallets_sha256": info["wallets_sha256"],
        }
        append_jsonl(raw_dir / "pulls.jsonl", [row])
        done.append(row)
    return done


# --- loading -----------------------------------------------------------------------------------


def read_raw(
    raw_dir: Path, day: date, topup: Sequence[str]
) -> tuple[pl.DataFrame, pl.DataFrame, dict[str, str]]:
    """Transfer and guard rows of every query, still in BigQuery's form, with the SHA-256 of each
    file. Rows of a "B" query are kept only where they touch a wallet it was run for."""
    want = [(k, s, e) for k, s, e in parts(day)]
    missing = [
        part_name(k, s)
        for k, s, _ in want
        if not (raw_dir / f"{part_name(k, s)}.parquet").is_file()
    ]
    if missing:
        raise Refused(f"the held-out pull is not complete: {', '.join(missing)} missing")
    keep = pl.Series(list(topup), dtype=pl.String).implode()
    transfers, guards, sha = [], [], {}
    for kind, start, end in want:
        path = raw_dir / f"{part_name(kind, start)}.parquet"
        sha[part_name(kind, start)] = _sha256(path)
        scan = pl.scan_parquet(path)
        t = scan.filter(pl.col("part") == "transfer").select(clean.COLUMNS)
        g = scan.filter(pl.col("part") == "guard_summary").select("wallet", "month")
        if kind == "B":
            t = t.filter(pl.col("src").is_in(keep) | pl.col("dst").is_in(keep))
            g = g.filter(pl.col("wallet").is_in(keep))
        bad = t.filter((pl.col("ts") < _midnight(start)) | (pl.col("ts") >= _midnight(end)))
        if bad.select(pl.len()).collect().item():
            raise Refused(f"{path.name} holds transfers outside {start} to {end}")
        transfers.append(t)
        guards.append(g)
    return pl.concat(transfers).collect(), pl.concat(guards).collect(), sha


def load(
    day: date,
    topup: Sequence[str],
    raw_dir: Path = RAW_DIR,
    transfers_dir: Path = clean.OUT,
) -> dict:
    """The cleaned main pull with the held-out rows added once, in one address format, marked
    again with the planted-transfer rule over all of it (plan 2.4: its moments may move once
    later transfers are known; they are only ever compared with t)."""
    raw, guard_raw, sha = read_raw(raw_dir, day, topup)
    empty = raw.filter(pl.any_horizontal(pl.col(c).is_null() for c in clean.COLUMNS[:-1])).height
    if empty:
        raise Refused(f"{empty} held-out transfer rows have an empty time, hash, index or address")
    twice = raw.height - raw.select("tx", "log_index").n_unique()
    if twice:
        raise Refused(f"{twice} held-out transfers appear twice")
    amount = pl.col("amount_micro")
    if raw.filter(amount.is_null() | (amount < 0)).height:
        raise Refused("held-out transfers with an unreadable amount")
    amap = clean.address_map(
        pl.concat([raw["src"], raw["dst"], guard_raw["wallet"].drop_nulls()]).unique().to_list()
    )
    new = clean._convert(raw.filter(amount > 0), ("src", "dst"), amap).select(clean.COLUMNS)
    main = pl.read_parquet(transfers_dir / "transfers.parquet", columns=list(clean.COLUMNS))
    already = new.join(main.select("tx", "log_index"), on=["tx", "log_index"], how="semi").height
    new = new.join(main.select("tx", "log_index"), on=["tx", "log_index"], how="anti")
    transfers = pl.concat([main, new]).sort("ts", "tx", "log_index")
    guarded = (
        pl.concat(
            [
                pl.read_parquet(transfers_dir / "guarded.parquet").select("wallet", "month"),
                clean._convert(guard_raw, ("wallet",), amap).select("wallet", "month"),
            ]
        )
        .unique()
        .sort("month")
    )
    main_sha = json.loads((transfers_dir / "summary.json").read_text(encoding="utf-8"))
    return {
        "transfers": clean.classify(transfers),
        "guarded": guarded,
        "file_sha256": {**main_sha["file_sha256"], **sha},
        "counts": {
            "held_out_rows": raw.height,
            "zero_value": raw.filter(amount == 0).height,
            "already_in_the_main_pull": already,
            "added": new.height,
            "transfers": transfers.height,
            "guarded_wallet_months": guarded.height,
        },
    }


def facts(transfers: pl.DataFrame, registry: pl.DataFrame, kg_dir: Path, sha: dict) -> pl.DataFrame:
    """The dated facts the local-network features read: the copy's base facts and the transfer
    facts of every transfer touching a registry wallet (plan 3.7)."""
    months = {k: v for k, v in sha.items() if not _PART.match(k)}  # the source of each fact,
    months |= {k[2:]: v for k, v in sha.items() if k.startswith("A-")}  # descriptive only
    run = datetime.now(UTC).isoformat(timespec="seconds")
    edges = pl.concat(
        [
            pl.read_parquet(kg_dir / "edges.parquet"),
            kg.transfer_edges(transfers, registry["wallet"].to_list(), months, run),
        ],
        how="diagonal_relaxed",
    )
    return build.local_facts(edges)


# --- judging -----------------------------------------------------------------------------------


def still_open(
    warnings: pl.DataFrame, registry: pl.DataFrame, days: list[datetime], census_at: datetime
) -> dict[str, Any]:
    """Warnings whose 30 days end after the held-out days: right so far (a vote came by the
    census date) or pending. None of them is wrong yet (plan 6.9)."""
    gap = timedelta(days=replay.rules()["right_days"])
    until = days[-1] + replay.DAY
    s, t = pl.col("s_at"), pl.col("t")
    rows = (
        warnings.filter(t + gap > until)
        .join(replay.votes(registry), on="wallet", how="left")
        .with_columns(
            ((s > t) & (s <= t + gap) & (s <= census_at)).fill_null(False).alias("so_far")
        )
    )
    return {
        "warnings": rows.height,
        "weight": float(rows["weight"].sum()),
        "right_so_far": float(rows.filter(pl.col("so_far"))["weight"].sum()),
        "right_so_far_warnings": int(rows["so_far"].sum()),
        "pending": float(rows.filter(~pl.col("so_far"))["weight"].sum()),
    }


def before_vote(
    rows: pl.DataFrame,
    registry: pl.DataFrame,
    days: list[datetime],
    column: str,
    line: float,
    before_days: int = BEFORE_DAYS,
) -> dict[str, int]:
    """Wallets voted on whose daily run at least seven days before the vote fell on a held-out
    day: how that run saw them, and how many scored at or above the line."""
    first, until = days[0], days[-1] + replay.DAY
    t = (pl.col("s_at") - timedelta(days=before_days)).dt.truncate("1d").cast(replay.TS)
    target = replay.votes(registry).with_columns(t.alias("t"))
    target = target.filter((pl.col("t") >= first) & (pl.col("t") < until))
    seen = target.join(rows.select("wallet", "t", "status", column), on=["wallet", "t"], how="left")
    scored = seen.filter(pl.col("status") == "scored")
    return {
        "votes": target.height,
        "scored": scored.height,
        "at_or_above_line": int((scored[column] >= line).sum()),
        "set_aside": seen.filter(
            pl.col("status").is_not_null() & (pl.col("status") != "scored")
        ).height,
        "not_active": seen.filter(pl.col("status").is_null()).height,
    }


def statuses(rows: pl.DataFrame) -> dict[str, dict[str, float]]:
    """Wallet-days by status: rows, and network-wide by weight."""
    out = rows.group_by("status").agg(pl.len().alias("rows"), pl.col("weight").sum().alias("w"))
    return {
        st: {"rows": int(n), "network_wallet_days": float(w)}
        for st, n, w in out.sort("status").iter_rows()
    }


STATEMENT = (
    "The held-out check scores the days from 1 November 2026 to the day before the analysis lock "
    "once, after the lock, with the locked model and line, in the daily rhythm of the Test replay. "
    "A freeze is the issuer's decision, not a finding of crime. The counts are small and their "
    "intervals wide; warnings whose 30 days had not ended by the census date are shown as right so "
    "far or pending, never as wrong."
)


def check(
    *,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
    out: Path = OUT,
    raw_dir: Path = RAW_DIR,
    transfers_dir: Path = clean.OUT,
    seeds_path: Path = main_pull.SEEDS,
    official: str | None = None,
    report: Path = REPORT,
    kept: tuple[Any, str, float] | None = None,
    n: int | None = None,
) -> dict:
    """Score the held-out days once and judge them (module notes)."""
    check_lock(lock, progress)
    if report.is_file():
        raise Refused(f"{report.name} exists: the held-out days are scored once (lock, section 11)")
    day = lock_day(lock)
    copy = out / "registry"
    if not (copy / "summary.json").is_file():
        raise Refused("no registry copy: run the held-out pull first")
    info = census(copy)
    census_at = check_census(info, day)
    registry = pl.read_parquet(copy / "wallets.parquet")
    _, topup, _ = picked(registry, seeds_path, official)
    name = None
    if kept is None:
        from frostline.models import p5
        from frostline.trial import daily

        name = json.loads(daily.TUNE_REPORT.read_text(encoding="utf-8"))["kept_model"]["name"]
        kept = daily.load_kept()
        p5.check_model_files(daily.MODELS, [f"{name}-{kept[1]}.joblib"], lock)
    model, feature_set, line = kept
    loaded = load(day, topup, raw_dir, transfers_dir)
    transfers = loaded["transfers"]
    days = held_out_days(day)
    rows = replay.score(
        days,
        transfers,
        registry,
        loaded["guarded"],
        facts(transfers, registry, out / "kg", loaded["file_sha256"]),
        SPLIT,
        {COLUMN: (model, feature_set)},
    )
    warnings = replay.warn(rows, COLUMN, line)
    judged = replay.judged_warnings(warnings, registry, days)
    pulled = _pulled(raw_dir)
    result = {
        "days": {
            "first": days[0].date().isoformat(),
            "last": days[-1].date().isoformat(),
            "count": len(days),
        },
        "lock_day": day.isoformat(),
        "census": {**info, "wallets_outside_the_fixed_seed_list": len(topup)},
        "pull": {
            p: {k: row[k] for k in ("start", "end", "bytes_billed", "rows_by_part")}
            for p, row in sorted(pulled.items())
        },
        "load": loaded["counts"],
        "kept_model": {"name": name, "feature_set": feature_set, "line": line},
        "statuses": statuses(rows),
        "replay": {
            "per_30_days": float(warnings["weight"].sum()) * 30 / len(days),
            **replay.judge(warnings, rows, registry, days),
        },
        "honest_count": replay.honest_count(judged, registry, n),
        "open_warnings": still_open(warnings, registry, days, census_at),
        "at_or_above_line_7d_before_vote": before_vote(rows, registry, days, COLUMN, line),
        "screen": replay.screen(rows, warnings, registry),
        "statement": STATEMENT,
        "scored_utc": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.evaluate.heldout")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dry-run")
    p = sub.add_parser("pull")
    p.add_argument("--approved-bytes", type=int, required=True)
    sub.add_parser("check")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if args.cmd == "check":
            result = check()
            print(
                json.dumps(
                    {k: result[k] for k in ("days", "census", "replay", "open_warnings")}, indent=1
                )
            )
            return 0
        check_lock()
        load_env()
        day = lock_day()
        if args.cmd == "dry-run":
            copy = (
                OUT / "registry" if (OUT / "registry" / "summary.json").is_file() else kg.REGISTRY
            )
            everyone, topup, _ = picked(pl.read_parquet(copy / "wallets.parquet"))
            frozen = main_pull.load_frozen(copy / "wallets.parquet")
            done = _pulled(RAW_DIR)
            todo = [(k, s, e) for k, s, e in parts(day) if part_name(k, s) not in done]
            sizes = dry_run(bq.GuardedClient(), todo, everyone, topup, frozen)
            for name, b in sizes.items():
                print(f"{name}: {b / 1e9:7.2f} GB")
            print(
                f"total: {sum(sizes.values()) / 1e9:.1f} GB ({sum(sizes.values())} bytes); "
                f"{len(topup)} registry wallets outside the fixed seed list"
            )
            return 0
        gc = bq.GuardedClient(max_bytes=args.approved_bytes)
        for row in pull(gc, args.approved_bytes):
            print(json.dumps({k: v for k, v in row.items() if k != "census_wallets_sha256"}))
        return 0
    except Refused as e:
        print(f"refused: {e}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
