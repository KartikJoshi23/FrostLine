"""P3: the quality checks of plan 2.8 on the main pull. No BigQuery query is made.

    uv run python -m frostline.pull.quality

It reads the monthly files that `frostline.pull.transfers run` wrote, with the registry, the seed
list and the Zenodo table, and writes data/interim/bigquery/p3_quality.json. The checks:

- schema: each part of each month file against its Pandera schema;
- months: the 34 months there, each logged once by the run, with the seed list fixed before the
  pull;
- window: every transfer inside its month and none from the held-out period (for the features,
  "no transfer after t" is leakage check L1, in P4);
- row_counts: rows against each month's own totals, the hash sample's size, and September 2025
  against the P0 sizing query;
- duplicates: no transfer twice, and no wallet twice in a month's summaries;
- balances: balances rebuilt from the pull against Tether's destroyed amounts;
- trongrid_spot: 200 transfers compared with TronGrid (200 calls, inside the quota guard of 7.2);
- zenodo_gap: the 1,061 wallets frozen from 2024 to 14 October 2026 that the Zenodo table lacks.

The report and the printout hold counts only, never an address or a transaction, so they show
nothing about a never-frozen wallet. A failed check makes the command exit with 1; in Dagster,
each check blocks the steps after the pull (pipelines/definitions.py).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pandera.polars as pa
import polars as pl
from pandera.errors import SchemaErrors

from frostline.config import INTERIM, RAW, load_env, settings
from frostline.jsonl import read_jsonl
from frostline.pull.transfers import COLUMNS, PULL_DIR, REGISTRY, SEEDS, load_seeds, months
from frostline.tron import bigquery_form

REPORT = INTERIM / "bigquery" / "p3_quality.json"
EVENTS = INTERIM / "registry" / "events.parquet"
ZENODO = RAW / "zenodo_24031003" / "model_data.parquet"

SPOT_ROWS = 200  # plan 2.8
SAMPLE_Z = 5.0  # the hash sample may stray at most 5 standard deviations from 1 in 200
ZENODO_END = datetime(2026, 10, 15, tzinfo=UTC)  # the Zenodo table ends on 14 October 2026
ZENODO_GAP = 1061  # first frozen from 2024 to 14 October 2026, not in the Zenodo table (2.7)

# The P0 sizing query for September 2025, run on 2 December 2026 (progress.md, session log). It
# reads the same events as the pull: USDT Transfer events of the month, both sides as wallets.
SIZING = {
    "2025-09": {
        "transfers": 71_480_053,
        "zero_value": 80_723,
        "unreadable_amount": 0,
        "active_wallets": 11_885_074,
    }
}

ADDRESS = r"^0x[0-9a-f]{40}$"
TX = r"^(0x)?[0-9a-f]{64}$"
NAMES = [name for name, _ in COLUMNS]
DTYPES = {
    "STRING": pl.String,
    "INT64": pl.Int64,
    "TIMESTAMP": pl.Datetime("us", "UTC"),
    "DATE": pl.Date,
}
PART_NAMES = ["transfer", "guard_summary", "recipient_summary", "month_total"]
SUMS = ("n_in", "n_out", "in_micro", "out_micro")
TOTALS = (
    "transfers",
    "zero_value",
    "unreadable_amount",
    "active_wallets",
    "sampled_wallets",
    "seed_wallets",
    "guarded_wallets",
    "kept_transfers",
)
OUTCOMES = (
    "match",
    "below",
    "below_no_rows",
    "above",
    "reset_match",
    "reset_mismatch",
    "guarded",
    "same_second",
    "not_pulled",
)
GAP_KINDS = ("no_transfer", "zero_value_only", "real_transfers", "over_the_guard", "not_pulled")


def _utc(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=UTC)


def month_bounds(month: str) -> tuple[datetime, datetime]:
    """The first instant of a 'YYYY-MM' month and of the next one, in UTC."""
    year, mon = (int(x) for x in month.split("-"))
    return (
        datetime(year, mon, 1, tzinfo=UTC),
        datetime(year + (mon == 12), mon % 12 + 1, 1, tzinfo=UTC),
    )


# --- Pandera schemas, one per part of a month file -------------------------------------------


def _is_null(data: Any) -> pl.LazyFrame:
    return data.lazyframe.select(pl.col(data.key).is_null())


def _rule(name: str, expr: pl.Expr) -> pa.Check:
    """A rule across columns of one row; a null result (a column left empty) passes."""
    return pa.Check(lambda data: data.lazyframe.select(expr.fill_null(True)), name=name)


def _address(nullable: bool = False) -> pa.Column:
    return pa.Column(pl.String, pa.Check.str_matches(ADDRESS), nullable=nullable)


def _count(check: pa.Check | None = None, nullable: bool = False) -> pa.Column:
    return pa.Column(pl.Int64, check or pa.Check.ge(0), nullable=nullable)


def _schema(
    part: str, filled: dict[str, pa.Column], rules: Iterable[pa.Check] = ()
) -> pa.DataFrameSchema:
    """All columns of the pull in order: those of this part filled, every other one empty."""
    columns: dict[str, pa.Column] = {
        "part": pa.Column(pl.String, pa.Check.isin([part])),
        "month": pa.Column(pl.Date),
    }
    for name, kind in COLUMNS[2:]:
        columns[name] = filled.get(name) or pa.Column(
            DTYPES[kind], pa.Check(_is_null, name="empty_in_this_part"), nullable=True
        )
    return pa.DataFrameSchema(columns, checks=list(rules), strict=True, ordered=True, name=part)


def schemas(guard: int) -> dict[str, pa.DataFrameSchema]:
    """The schema of each part (plan 2.3 for the parts, 2.8 for the checks)."""
    sums = {c: _count() for c in SUMS}
    return {
        "transfer": _schema(
            "transfer",
            {
                "ts": pa.Column(pl.Datetime("us", "UTC")),
                "tx": pa.Column(pl.String, pa.Check.str_matches(TX)),
                "log_index": _count(),
                "src": _address(),
                "dst": _address(),
                "amount_micro": _count(),
            },
        ),
        "guard_summary": _schema(
            "guard_summary",
            {"wallet": _address(), **sums},
            [_rule("over_the_guard", pl.col("n_in") + pl.col("n_out") > guard)],
        ),
        "recipient_summary": _schema(
            "recipient_summary",
            {
                "wallet": _address(),
                **sums,
                "from_frozen_micro": _count(pa.Check.gt(0)),
                "top_recipient": _address(nullable=True),
                "top_recipient_micro": _count(nullable=True),
            },
            [
                _rule(
                    "from_frozen_within_inflow", pl.col("from_frozen_micro") <= pl.col("in_micro")
                ),
                _rule(
                    "top_recipient_within_outflow",
                    pl.col("top_recipient_micro") <= pl.col("out_micro"),
                ),
                _rule(
                    "top_recipient_with_its_amount",
                    pl.col("top_recipient").is_null() == pl.col("top_recipient_micro").is_null(),
                ),
            ],
        ),
        "month_total": _schema(
            "month_total",
            {c: _count() for c in TOTALS},
            [
                _rule(
                    "zero_and_unreadable_within_transfers",
                    pl.col("zero_value") + pl.col("unreadable_amount") <= pl.col("transfers"),
                ),
                _rule("kept_within_transfers", pl.col("kept_transfers") <= pl.col("transfers")),
                _rule(
                    "picked_within_active",
                    (pl.col("sampled_wallets") <= pl.col("active_wallets"))
                    & (pl.col("seed_wallets") <= pl.col("active_wallets")),
                ),
                _rule(
                    "guarded_within_picked",
                    pl.col("guarded_wallets") <= pl.col("sampled_wallets") + pl.col("seed_wallets"),
                ),
            ],
        ),
    }


def check_schema(frame: pl.DataFrame, guard: int) -> list[dict]:
    """Failures of one month file against the schemas, as counts: never the failing values."""
    if frame.columns != NAMES:
        return [
            {"part": None, "context": "file", "column": None, "check": "pull_columns", "rows": 1}
        ]
    found = []
    unknown = frame.filter(~pl.col("part").is_in(PART_NAMES).fill_null(False)).height
    if unknown:
        found.append(
            {
                "part": None,
                "context": "file",
                "column": "part",
                "check": "known_part",
                "rows": unknown,
            }
        )
    for part, schema in schemas(guard).items():
        try:
            schema.validate(frame.filter(pl.col("part") == part), lazy=True)
        except SchemaErrors as e:
            cases = (
                e.failure_cases.group_by("schema_context", "column", "check")
                .agg(pl.len().alias("rows"))
                .sort("column", "check", nulls_last=True)
            )
            found += [
                {"part": part, "context": ctx, "column": col, "check": chk, "rows": n}
                for ctx, col, chk, n in cases.iter_rows()
            ]
    return found


# --- Checks on each month file -----------------------------------------------------------------


def part_counts(frame: pl.DataFrame) -> dict[str, int]:
    """Rows per part, as the run logs them in pulls.jsonl."""
    return dict(frame.group_by("part").len().iter_rows())


def window_counts(frame: pl.DataFrame, month: str, held_out_from: datetime) -> dict[str, int]:
    """Transfers outside their month or in the held-out period, and rows labelled another month."""
    start, end = month_bounds(month)
    t = frame.filter(pl.col("part") == "transfer")
    return {
        "outside_the_month": t.filter((pl.col("ts") < start) | (pl.col("ts") >= end)).height,
        "in_the_held_out_period": t.filter(pl.col("ts") >= held_out_from).height,
        "labelled_another_month": frame.filter(pl.col("month") != start.date()).height,
    }


def duplicate_counts(frame: pl.DataFrame) -> dict[str, int]:
    """Rows beyond the first for one transfer, or for one wallet in a month's summary."""

    def extra(part: str, keys: list[str]) -> int:
        rows = frame.filter(pl.col("part") == part).select(keys)
        return rows.height - rows.unique().height

    return {
        "transfer": extra("transfer", ["tx", "log_index"]),
        "guard_summary": extra("guard_summary", ["wallet"]),
        "recipient_summary": extra("recipient_summary", ["wallet"]),
    }


def row_counts(frame: pl.DataFrame, month: str, rate: float) -> dict[str, Any]:
    """Rows against the month's own totals, the hash sample's size and the sizing query."""
    totals = frame.filter(pl.col("part") == "month_total")
    out: dict[str, Any] = {"month_total_rows": totals.height}
    if totals.height != 1:
        return {**out, "passed": False}
    r = totals.select(list(TOTALS)).row(0, named=True)
    if any(v is None for v in r.values()):
        return {
            **out,
            "passed": False,
            "empty_totals": sorted(k for k, v in r.items() if v is None),
        }
    transfer_rows = frame.filter(pl.col("part") == "transfer").height
    guard_rows = frame.filter(pl.col("part") == "guard_summary").height
    expected = r["active_wallets"] * rate
    spread = math.sqrt(expected * (1 - rate))
    if spread:
        z = (r["sampled_wallets"] - expected) / spread
    else:
        z = 0.0 if r["sampled_wallets"] == 0 else math.inf
    differs = sorted(k for k, v in SIZING.get(month, {}).items() if r[k] != v)
    out |= {
        "transfers": r["transfers"],
        "kept_transfers": r["kept_transfers"],
        "transfer_rows": transfer_rows,
        "guarded_wallets": r["guarded_wallets"],
        "guard_rows": guard_rows,
        "active_wallets": r["active_wallets"],
        "sampled_wallets": r["sampled_wallets"],
        "seed_wallets": r["seed_wallets"],
        "sample_z": round(z, 2) if math.isfinite(z) else None,
        "compared_with_sizing": month in SIZING,
        "differs_from_sizing": differs,
    }
    out["passed"] = (
        transfer_rows == r["kept_transfers"]
        and guard_rows == r["guarded_wallets"]
        and math.isfinite(z)
        and abs(z) <= SAMPLE_Z
        and not differs
    )
    return out


def check_months(
    found: Sequence[str], log: Sequence[dict], parts: dict[str, dict], fixed_sha: str
) -> dict[str, Any]:
    """All 34 months there, each logged by the run with the fixed seed list and the same rows."""
    expected = [f"{a:%Y-%m}" for a, _ in months()]
    last = {row.get("month"): row for row in log}
    missing = [m for m in expected if m not in found]
    extra = [m for m in found if m not in expected]
    unlogged = [m for m in found if m not in last]
    other_seed = [m for m in found if m in last and last[m].get("seed_sha256") != fixed_sha]
    changed = [m for m in found if m in last and last[m].get("rows_by_part") != parts.get(m)]
    return {
        "passed": not (missing or extra or unlogged or other_seed or changed),
        "expected": len(expected),
        "found": len(found),
        "missing": missing,
        "extra": extra,
        "not_in_the_run_log": unlogged,
        "other_seed_list": other_seed,
        "rows_differ_from_the_run_log": changed,
    }


# --- Balances against destroyed amounts ------------------------------------------------------


def destroy_events(events_path: Path, start: datetime, end: datetime) -> pl.DataFrame:
    """Tether's destroy events dated inside the pull, with the wallet's previous destroy."""
    ev = (
        pl.read_parquet(events_path, columns=["kind", "wallet", "ts", "amount_micro"])
        .filter(pl.col("kind") == "destroy")
        .sort("wallet", "ts")
        .with_columns(pl.col("ts").shift(1).over("wallet").alias("prev_ts"))
        .filter((pl.col("ts") >= start) & (pl.col("ts") < end))
    )
    return ev.select(
        pl.col("wallet").map_elements(bigquery_form, return_dtype=pl.String),
        "ts",
        "prev_ts",
        "amount_micro",
    )


def judge_destroy(
    wallet: str,
    at: datetime,
    prev: datetime | None,
    amount: int,
    flows: dict[str, list[tuple[datetime, int, date]]],
    summaries: dict[str, dict[date, int]],
    seeds: set[str],
    data_start: datetime,
) -> str:
    """One destroy against the balance rebuilt from the pull.

    The pull starts on 1 January 2024, so a balance held before then is unknown: a rebuilt
    balance below the destroyed amount is consistent with one, a balance above it is not. After
    an earlier destroy inside the pull the balance restarts at zero, so the next destroy must
    match exactly. A month over the output guard counts by its totals when it lies wholly inside
    the span; one that covers only part of it, or a transfer in the same second as a destroy,
    leaves the destroy unjudged.
    """
    if wallet not in seeds:
        return "not_pulled"
    reset = prev is not None and prev >= data_start
    begin = prev if reset else data_start
    net, inside = 0, set()
    for month, delta in summaries.get(wallet, {}).items():
        m_start, m_end = month_bounds(f"{month:%Y-%m}")
        if m_end <= begin or m_start >= at:
            continue
        if m_start < begin or m_end > at:
            return "guarded"
        inside.add(month)
        net += delta
    rows = [(ts, d) for ts, d, month in flows.get(wallet, []) if month not in inside]
    if any(ts == at or (reset and ts == begin) for ts, _ in rows):
        return "same_second"
    span = [d for ts, d in rows if begin <= ts < at]
    net += sum(span)
    if reset:
        return "reset_match" if net == amount else "reset_mismatch"
    if net == amount:
        return "match"
    if net > amount:
        return "above"
    return "below" if span or inside else "below_no_rows"


def _flows(transfers: pl.DataFrame, wallets: set[str]) -> dict[str, list]:
    flows: dict[str, list[tuple[datetime, int, date]]] = {}
    for ts, src, dst, amount, month in transfers.select(
        "ts", "src", "dst", "amount_micro", "month"
    ).iter_rows():
        if dst in wallets:
            flows.setdefault(dst, []).append((ts, amount, month))
        if src in wallets:
            flows.setdefault(src, []).append((ts, -amount, month))
    return flows


def rebuild_balances(
    destroys: pl.DataFrame,
    transfers: pl.DataFrame,
    guarded: pl.DataFrame,
    seeds: set[str],
    data_start: datetime,
) -> dict[str, Any]:
    """Every destroy inside the pull against the rebuilt balance (plan 2.8). It fails on any
    balance above the destroyed amount and on any mismatch after a reset."""
    wallets = set(destroys["wallet"])
    flows = _flows(transfers, wallets)
    summaries: dict[str, dict[date, int]] = {}
    for wallet, month, inflow, outflow in guarded.select(
        "wallet", "month", "in_micro", "out_micro"
    ).iter_rows():
        if wallet in wallets:
            summaries.setdefault(wallet, {})[month] = inflow - outflow
    outcomes = Counter(
        judge_destroy(w, at, prev, amount, flows, summaries, seeds, data_start)
        for w, at, prev, amount in destroys.select(
            "wallet", "ts", "prev_ts", "amount_micro"
        ).iter_rows()
    )
    first = sum(outcomes[k] for k in ("match", "below", "below_no_rows", "above"))
    return {
        "passed": outcomes["above"] == 0 and outcomes["reset_mismatch"] == 0,
        "destroys_in_the_pull": destroys.height,
        **{k: outcomes[k] for k in OUTCOMES},
        "match_share_of_first_destroys": round(outcomes["match"] / first, 4) if first else None,
    }


# --- The Zenodo gap ----------------------------------------------------------------------------


def zenodo_gap(wallets_path: Path, zenodo_path: Path, data_start: datetime) -> pl.DataFrame:
    """Wallets first frozen from data_start to 14 October 2026 that the Zenodo table lacks."""
    zen = pl.read_parquet(zenodo_path, columns=["address", "label"])
    listed = zen.filter(pl.col("label") == 1)["address"].to_list()
    w = pl.read_parquet(wallets_path, columns=["wallet", "first_freeze_at", "batch_size"])
    largest = w["batch_size"].max()  # the 779-wallet batch of July 2025 (plan 2.7)
    in_largest = pl.lit(False) if largest is None else (pl.col("batch_size") == largest)
    gap = w.filter(
        (pl.col("first_freeze_at") >= data_start)
        & (pl.col("first_freeze_at") < ZENODO_END)
        & ~pl.col("wallet").is_in(listed)
    )
    return gap.select(
        pl.col("wallet").map_elements(bigquery_form, return_dtype=pl.String),
        "first_freeze_at",
        in_largest.fill_null(False).alias("largest_batch"),
    )


def classify_gap(
    gap: pl.DataFrame, transfers: pl.DataFrame, guarded: pl.DataFrame, seeds: set[str]
) -> dict[str, Any]:
    """What the pull shows for each gap wallet before its freeze (plan 2.7, 2.8).

    It fails unless the 1,061 wallets are found again and all of them are in the seed list, so
    the pull speaks for each. A wallet counts as explained when the pull has no real (non-zero)
    transfer of it from 1 January 2024 to its freeze; the unexplained ones are counted apart.
    """
    freeze = dict(gap.select("wallet", "first_freeze_at").iter_rows())
    real, zero = Counter(), Counter()
    for ts, src, dst, amount in transfers.select("ts", "src", "dst", "amount_micro").iter_rows():
        for w in {src, dst}:
            if w in freeze and ts < freeze[w]:
                (real if amount else zero)[w] += 1
    busy = {
        w
        for w, month in guarded.select("wallet", "month").iter_rows()
        if w in freeze and _utc(month) < freeze[w]
    }
    kinds: Counter = Counter()
    for w, largest in gap.select("wallet", "largest_batch").iter_rows():
        if w not in seeds:
            kind = "not_pulled"
        elif w in busy:
            kind = "over_the_guard"
        elif real[w]:
            kind = "real_transfers"
        elif zero[w]:
            kind = "zero_value_only"
        else:
            kind = "no_transfer"
        kinds[(kind, largest)] += 1
    both = (True, False)
    not_pulled = sum(kinds[("not_pulled", b)] for b in both)
    unexplained = sum(kinds[(k, b)] for k in ("real_transfers", "over_the_guard") for b in both)
    return {
        "passed": gap.height == ZENODO_GAP and not_pulled == 0,
        "wallets": gap.height,
        "expected": ZENODO_GAP,
        "largest_batch": {k: kinds[(k, True)] for k in GAP_KINDS},
        "others": {k: kinds[(k, False)] for k in GAP_KINDS},
        "unexplained": unexplained,
        "explained_passed": unexplained == 0,
    }


# --- The TronGrid spot check -------------------------------------------------------------------


def spot_allocation(n_months: int, total: int = SPOT_ROWS) -> list[int]:
    """How many of the spot-checked transfers each month gives, as evenly as possible."""
    if not n_months:
        return []
    base, extra = divmod(total, n_months)
    return [base + (i < extra) for i in range(n_months)]


def spot_sample(frame: pl.DataFrame, k: int) -> pl.DataFrame:
    """The k transfers of a month with the smallest transaction hashes. Hashes are uniform, so
    this is an even sample that is fixed in advance and needs no random seed."""
    return (
        frame.filter(pl.col("part") == "transfer")
        .select(
            "tx",
            "log_index",
            "src",
            "dst",
            "amount_micro",
            pl.col("ts").dt.timestamp("ms").alias("ts_ms"),
        )
        .sort("tx", "log_index")
        .head(k)
    )


def match_event(row: dict, events: Sequence[dict], usdt: str) -> tuple[bool, bool]:
    """Whether TronGrid has this USDT transfer, and whether its event index is the log index."""
    for e in events:
        if e.get("contract_address") != usdt or e.get("event_name") != "Transfer":
            continue
        r = e.get("result") or {}
        try:
            same = (
                str(r.get("0", "")).lower() == row["src"]
                and str(r.get("1", "")).lower() == row["dst"]
                and int(r.get("2")) == row["amount_micro"]
                and e.get("block_timestamp") == row["ts_ms"]
            )
        except (TypeError, ValueError):
            same = False
        if same:
            return True, e.get("event_index") == row["log_index"]
    return False, False


def spot_check(rows: pl.DataFrame, tron: Any, usdt: str, wanted: int = SPOT_ROWS) -> dict:
    """Each sampled transfer looked up on TronGrid: from, to, value and time must all agree."""
    matched = same_index = errors = 0
    for row in rows.iter_rows(named=True):
        try:
            events = tron.transaction_events(row["tx"].removeprefix("0x"))
        except Exception:  # noqa: BLE001 - a transfer TronGrid could not show fails the check
            errors += 1
            continue
        found, index = match_event(row, events, usdt)
        matched += found
        same_index += index
    return {
        "passed": rows.height == wanted and matched == wanted,
        "wanted": wanted,
        "checked": rows.height,
        "matched": matched,
        "trongrid_errors": errors,
        "same_log_index": same_index,
    }


# --- All checks --------------------------------------------------------------------------------


def _summed(entries: dict[str, dict], key: str) -> dict[str, Any]:
    totals: Counter = Counter()
    for entry in entries.values():
        totals.update(entry[key])
    return {
        "passed": bool(entries) and not any(totals.values()),
        **{k: totals[k] for k in sorted(totals)},
        "months_with_any": sorted(m for m, e in entries.items() if any(e[key].values())),
    }


def _empty(columns: dict[str, Any]) -> pl.DataFrame:
    return pl.DataFrame(schema=columns)


def run_checks(
    *,
    tron: Any,
    pull_dir: Path = PULL_DIR,
    seeds_path: Path = SEEDS,
    events_path: Path = EVENTS,
    wallets_path: Path = REGISTRY,
    zenodo_path: Path = ZENODO,
    official_sha: str | None = None,
    spot_rows: int = SPOT_ROWS,
) -> dict[str, Any]:
    """Every plan 2.8 check on the pulled months; the report holds counts only."""
    s = settings()
    guard = s["pull"]["output_guard_per_wallet_month"]
    rate = s["rules"]["hash_rate"]
    data_start = _utc(s["splits"]["data_start"])
    held_out = _utc(s["splits"]["held_out_from"])
    official = official_sha or s["pull"]["seed_sha256"]
    seeds, seed_sha = load_seeds(seeds_path)
    seed_set = set(seeds)
    destroys = destroy_events(events_path, data_start, held_out)
    gap = zenodo_gap(wallets_path, zenodo_path, data_start)
    watch = sorted(set(destroys["wallet"]) | set(gap["wallet"]))

    files = sorted(pull_dir.glob("*.parquet"))
    by_month: dict[str, dict] = {}
    parts: dict[str, dict] = {}
    flows = [
        _empty(
            {
                "ts": DTYPES["TIMESTAMP"],
                "src": pl.String,
                "dst": pl.String,
                "amount_micro": pl.Int64,
                "month": pl.Date,
            }
        )
    ]
    summaries = [
        _empty({"wallet": pl.String, "month": pl.Date, "in_micro": pl.Int64, "out_micro": pl.Int64})
    ]
    spots = [
        _empty(
            {
                "tx": pl.String,
                "log_index": pl.Int64,
                "src": pl.String,
                "dst": pl.String,
                "amount_micro": pl.Int64,
                "ts_ms": pl.Int64,
            }
        )
    ]
    for path, share in zip(files, spot_allocation(len(files), spot_rows), strict=True):
        month = path.stem
        frame = pl.read_parquet(path)
        entry: dict[str, Any] = {"schema": check_schema(frame, guard)}
        if frame.columns == NAMES:
            parts[month] = part_counts(frame)
            entry |= {
                "window": window_counts(frame, month, held_out),
                "duplicates": duplicate_counts(frame),
                "rows": row_counts(frame, month, rate),
            }
            moved = pl.col("src").is_in(watch) | pl.col("dst").is_in(watch)
            flows.append(
                frame.filter((pl.col("part") == "transfer") & moved).select(
                    "ts", "src", "dst", "amount_micro", "month"
                )
            )
            summaries.append(
                frame.filter(
                    (pl.col("part") == "guard_summary") & pl.col("wallet").is_in(watch)
                ).select("wallet", "month", "in_micro", "out_micro")
            )
            spots.append(spot_sample(frame, share))
        by_month[month] = entry
    transfers, guarded = pl.concat(flows), pl.concat(summaries)

    readable = {m: e for m, e in by_month.items() if "rows" in e}
    checks = {
        "schema": {
            "passed": bool(by_month) and not any(e["schema"] for e in by_month.values()),
            "months_checked": len(by_month),
            "failures": {m: e["schema"] for m, e in by_month.items() if e["schema"]},
        },
        "months": {
            **check_months(list(by_month), read_jsonl(pull_dir / "pulls.jsonl"), parts, official),
            "seed_file_is_the_fixed_one": seed_sha == official,
        },
        "window": _summed(readable, "window"),
        "row_counts": {
            "passed": bool(readable)
            and len(readable) == len(by_month)
            and all(e["rows"]["passed"] for e in readable.values()),
            "by_month": {m: e["rows"] for m, e in readable.items()},
        },
        "duplicates": _summed(readable, "duplicates"),
        "balances": rebuild_balances(destroys, transfers, guarded, seed_set, data_start),
        "trongrid_spot": spot_check(pl.concat(spots), tron, s["contracts"]["usdt"], spot_rows),
        "zenodo_gap": classify_gap(gap, transfers, guarded, seed_set),
    }
    checks["months"]["passed"] = checks["months"]["passed"] and seed_sha == official
    return {
        "checked_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "checks": checks,
        "failed": [name for name, c in checks.items() if not c["passed"]],
        "passed": all(c["passed"] for c in checks.values()),
    }


def write_report(report: dict, path: Path | None = None) -> Path:
    path = path or REPORT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    return path


def read_report(path: Path | None = None) -> dict:
    return json.loads((path or REPORT).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(
        prog="python -m frostline.pull.quality", description="The plan 2.8 checks on the pull."
    ).parse_args(sys.argv[1:] if argv is None else argv)
    load_env()
    from frostline.trongrid import TronGrid

    tron = TronGrid()
    report = run_checks(tron=tron)
    report["trongrid_calls"] = tron.calls
    out = write_report(report)
    for name, check in report["checks"].items():
        print(f"{'pass' if check['passed'] else 'FAIL'}  {name}")
    verdict = "all checks pass" if report["passed"] else "failed: " + ", ".join(report["failed"])
    print(f"{verdict}; report: {out}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
