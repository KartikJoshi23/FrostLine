"""P6: D2, freeze types and the sanctions confound (plan 5.2; RQ4).

    uv run python -m frostline.evaluate.freeze_types types          # types, composition, range
    uv run python -m frostline.evaluate.freeze_types grid [--test]  # learn on one type, test on all
    uv run python -m frostline.evaluate.freeze_types court [--test] # the court-label test

Every freeze gets one origin and one outcome, kept apart (5.2):

- origin: OFAC (with the gap between its listing date, from the mirror's history, and the freeze),
  another list (UK, EU or NBCTF), or none of the four lists. Undated and 2023 OFAC dates are kept
  apart: the mirror's 2023 dates are unreliable (5.2);
- outcome: released (any RemovedBlackList; the mass release of 14 May 2026 flagged), destroyed
  (any DestroyedBlackFunds), or still frozen.

Then (5.2 steps 1 to 4): the composition by quarter, beside the known regime changes; the share of
freezes matched to dated public lists, as a range (RQ4); a grid that learns on each type and tests
on every other, for origins and for outcomes, with leave-one-out; and the court-label test, which
scores Taiwan court-named wallets against Set B-style wallets on the first day of each month in
which they were active, with no hindsight about their first or last activity.

Models are fitted on Learn with the kept model's settings (reports/p5_tune.json) and tested on Tune
before the analysis lock; Test months only after it (--test). Learn months are never scored by a
model fitted on them. Results are aggregates: no wallet and no wallet's score appears, since the
court-named wallets were almost never frozen (plan 10.1, rule 4).

Choices the plan does not fix (for Kartik; progress.md, session log): the OFAC gap buckets between
those 5.2 names; destroyed before released when a wallet has both; the minimum of 20 later-frozen
wallets to learn on a type; the range's two-day margin; the court test's Tune-only default before
the lock, and its bootstrap over court wallets.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from frostline.clean import transfers as clean
from frostline.config import INTERIM, ROOT, settings
from frostline.controls import sets as controls
from frostline.evaluate import metrics
from frostline.features import build
from frostline.models import data

LISTS = INTERIM / "lists"
TUNE_REPORT = ROOT / "reports" / "p5_tune.json"
REPORT = ROOT / "reports" / "p6_freeze_types.json"
TS = pl.Datetime("us", "UTC")
OTHER_LISTS = ("UK", "EU", "NBCTF")
MIN_TRAIN_WALLETS = 20
MIN_COURT = 150  # plan 5.2: fewer survivors make the court test a description with no claim
MARGIN_DAYS = 2  # "within two days" (5.2)
MASS_RELEASE_DAY = date(2026, 5, 14)  # plan 5.1 and the lock draft: the 14 May 2026 releases
LEARN_START = settings()["splits"]["learn"][0]
MOMENT = "7d"  # every check is made at seven days before the vote (6.7)

# Plan 5.2, step 1: the known regime changes, each with the plan's source.
REGIME_CHANGES = [
    {
        "from": "2023-12-01",
        "what": "OFAC auto-freezing begins",
        "source": "BlockSec, https://blocksec.com/blog/1-26-billion-frozen-usdt-blacklisting-on-ethereum-and-tron-in-2025",
    },
    {"from": "2025-07-12", "what": "the 12 July 2025 batch", "source": "plan 5.2 [chain]"},
    {
        "from": "2026-03-25",
        "to": "2026-04-02",
        "what": "the March–April 2026 wave and its release",
        "source": "plan 5.2 [chain]",
    },
    {
        "from": "2026-08-01",
        "what": "the reported end of T3",
        "source": "Cointelegraph, https://cointelegraph.com/news/tron-tether-chainalysis-cybercrime-task-force-laundering",
    },
]


class StepRefused(RuntimeError):
    """A step that reads Test months before the analysis lock is recorded."""


# --- types --------------------------------------------------------------------------------------


def freeze_types(registry: pl.DataFrame, entries: pl.DataFrame) -> pl.DataFrame:
    """One row per frozen wallet: its origin, the OFAC timing, its outcome and its quarter."""
    for col in ("first_release_at", "first_destroy_at"):
        if col not in registry.columns:  # a registry without them: none released or destroyed
            registry = registry.with_columns(pl.lit(None, dtype=TS).alias(col))
    frozen = registry.filter(pl.col("first_freeze_at").is_not_null()).select(
        "wallet",
        "first_freeze_at",
        "first_release_at",
        "first_destroy_at",
        *[c for c in ("batch_id", "split") if c in registry.columns],
    )
    ofac = (
        entries.filter(pl.col("source") == "OFAC")
        .group_by("wallet")
        .agg(pl.col("listed_on").min().alias("ofac_on"))
    )
    other = (
        entries.filter(pl.col("source").is_in(list(OTHER_LISTS)))
        .sort("listed_on", nulls_last=True)
        .group_by("wallet", maintain_order=True)
        .agg(
            pl.col("source").first().alias("other_list"),
            pl.col("listed_on").first().alias("other_on"),
        )
    )
    day = pl.col("first_freeze_at").dt.date()
    gap = (day - pl.col("ofac_on")).dt.total_days()
    on_ofac = pl.col("wallet").is_in(ofac["wallet"].implode())
    timing = (
        pl.when(~on_ofac)
        .then(pl.lit(None, dtype=pl.String))
        .when(pl.col("ofac_on").is_null())
        .then(pl.lit("no date"))
        .when(pl.col("ofac_on").dt.year() == 2023)
        .then(pl.lit("2023 date, unreliable"))
        .when(gap < -7)
        .then(pl.lit("frozen more than a week before listing"))
        .when(gap < -MARGIN_DAYS)
        .then(pl.lit("frozen 3 to 7 days before listing"))
        .when(gap <= MARGIN_DAYS)
        .then(pl.lit("within two days"))
        .otherwise(pl.lit("frozen after listing"))
    )
    released = pl.col("first_release_at").is_not_null()
    destroyed = pl.col("first_destroy_at").is_not_null()
    return (
        frozen.join(ofac, on="wallet", how="left")
        .join(other, on="wallet", how="left")
        .with_columns(
            pl.when(on_ofac)
            .then(pl.lit("OFAC"))
            .when(pl.col("other_list").is_not_null())
            .then(pl.lit("other list"))
            .otherwise(pl.lit("none of the four lists"))
            .alias("origin"),
            timing.alias("ofac_timing"),
            gap.alias("ofac_gap_days"),
            pl.when(destroyed)
            .then(pl.lit("destroyed"))
            .when(released)
            .then(pl.lit("released"))
            .otherwise(pl.lit("still frozen"))
            .alias("outcome"),
            (released & destroyed).alias("released_and_destroyed"),
            (released & (pl.col("first_release_at").dt.date() == MASS_RELEASE_DAY)).alias(
                "mass_release"
            ),
            pl.format(
                "{}Q{}", pl.col("first_freeze_at").dt.year(), pl.col("first_freeze_at").dt.quarter()
            ).alias("quarter"),
        )
        .sort("first_freeze_at", "wallet")
    )


def _counts(frame: pl.DataFrame, col: str) -> dict[str, int]:
    return {str(k): int(v) for k, v in frame.group_by(col).len().sort(col).iter_rows()}


def composition(types: pl.DataFrame) -> dict[str, Any]:
    """Step 1: origins and outcomes by quarter of the first freeze, beside the regime changes."""
    quarters = {}
    for (q,), part in types.group_by(["quarter"], maintain_order=False):
        quarters[str(q)] = {
            "freezes": part.height,
            "origin": _counts(part, "origin"),
            "outcome": _counts(part, "outcome"),
        }
    return {
        "frozen_wallets": types.height,
        "origin": _counts(types, "origin"),
        "ofac_timing": _counts(types.filter(pl.col("origin") == "OFAC"), "ofac_timing"),
        "outcome": _counts(types, "outcome"),
        "released_and_destroyed": int(types["released_and_destroyed"].sum()),
        "mass_release_of_14_may_2026": int(types["mass_release"].sum()),
        "by_quarter": dict(sorted(quarters.items())),
        "regime_changes": REGIME_CHANGES,
    }


def list_range(types: pl.DataFrame) -> dict[str, Any]:
    """RQ4: the share of freezes matched to dated public lists, as a range. Lower: on a list with a
    usable date no later than two days after the freeze. Upper: on any of the four lists."""
    limit = pl.col("first_freeze_at").dt.date().dt.offset_by(f"{MARGIN_DAYS}d")
    dated_ofac = (pl.col("origin") == "OFAC") & pl.col("ofac_timing").is_in(
        ["within two days", "frozen after listing"]
    )
    dated_other = pl.col("other_on").is_not_null() & (pl.col("other_on") <= limit)
    marked = types.with_columns(
        (dated_ofac | dated_other).fill_null(False).alias("lower"),
        (pl.col("origin") != "none of the four lists").alias("upper"),
    )
    out = {}
    for name, part in (
        ("ever_frozen", marked),
        ("still_frozen", marked.filter(pl.col("outcome") == "still frozen")),
    ):
        n = part.height
        lo, hi = int(part["lower"].sum()), int(part["upper"].sum())
        out[name] = {
            "wallets": n,
            "lower": lo,
            "upper": hi,
            "lower_share": lo / n if n else None,
            "upper_share": hi / n if n else None,
        }
    return out


# --- the type grid and leave-one-out (5.2, steps 2 and 3) ---------------------------------------

Fit = Callable[[pl.DataFrame], Any]


def kept_fit(report: Path = TUNE_REPORT) -> tuple[Fit, str]:
    """A fit with the kept model's name, settings and feature set (reports/p5_tune.json)."""
    from frostline.models import p5

    kept = json.loads(report.read_text(encoding="utf-8"))["kept_model"]

    def fit(table: pl.DataFrame):
        return p5.fit(kept["name"], kept["params"], table, kept["feature_set"])

    return fit, kept["feature_set"]


def _auroc(model, rows: pl.DataFrame, feature_set: str) -> float | None:
    if rows["label"].n_unique() < 2:
        return None
    s = model.score(data.matrix(rows, data.columns(feature_set)))
    return metrics.auroc(rows["label"].to_numpy(), s, rows["prevalence_weight"].to_numpy())


def type_grid(
    learn: pl.DataFrame,
    test: pl.DataFrame,
    types: pl.DataFrame,
    column: str,
    fit: Fit,
    feature_set: str,
    moment: str = MOMENT,
) -> dict[str, Any]:
    """AUROC at the moment, learning on the later-frozen wallets of one type (with every
    comparison row) and testing on each type; and leave-one-out against learning on all types."""
    kind = types.select("wallet", pl.col(column).alias("_type"))
    learn = learn.join(kind, on="wallet", how="left")
    test = test.filter(pl.col("moment") == moment).join(kind, on="wallet", how="left")
    values = sorted(v for v in types[column].unique().to_list() if v is not None)

    def rows(frame: pl.DataFrame, keep: pl.Expr) -> pl.DataFrame:
        return frame.filter((pl.col("label") == 0) | keep)

    def learned(keep: pl.Expr) -> tuple[Any, int]:
        part = rows(learn, keep)
        n = part.filter(pl.col("label") == 1)["wallet"].n_unique()
        return (fit(part) if n >= MIN_TRAIN_WALLETS else None), n

    targets = {v: pl.col("_type") == v for v in values} | {"all": pl.col("_type").is_not_null()}
    grid: dict[str, Any] = {}
    every, n_all = learned(pl.col("_type").is_not_null())
    for a, keep in targets.items():
        model, n = (every, n_all) if a == "all" else learned(keep)
        grid[a] = {
            "learn_wallets": n,
            "test": {
                b: (_auroc(model, rows(test, k), feature_set) if model is not None else None)
                for b, k in targets.items()
            },
        }
    loo = {}
    for a in values:
        model, n = learned(pl.col("_type").is_not_null() & (pl.col("_type") != a))
        on_a = rows(test, pl.col("_type") == a)
        on_all = rows(test, pl.col("_type").is_not_null())
        loo[a] = {
            "learn_wallets_without": n,
            "auroc_on_type_without_it": _auroc(model, on_a, feature_set) if model else None,
            "auroc_on_type_with_all": _auroc(every, on_a, feature_set) if every else None,
            "auroc_on_all_without_it": _auroc(model, on_all, feature_set) if model else None,
            "auroc_on_all_with_all": _auroc(every, on_all, feature_set) if every else None,
        }
    return {"column": column, "moment": moment, "grid": grid, "leave_one_out": loo}


# --- the court-label test (5.2, step 4) ---------------------------------------------------------


def _month_starts(split: str) -> list[datetime]:
    start, end = settings()["splits"][split]
    out, y, m = [], start.year, start.month
    while date(y, m, 1) <= end:
        out.append(datetime(y, m, 1, tzinfo=UTC))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def court_cases(
    court: list[str], sd: pl.DataFrame, registry: pl.DataFrame, splits: tuple[str, ...]
) -> pl.DataFrame:
    """obs_id, wallet, t, split, moment: each court-named wallet on the first day of every month
    of the splits in which it had a real transfer in the 30 days before, and before its own vote
    or freeze, if any. Nothing after t decides whether a month is used."""
    silent = settings()["rules"]["silent_days"] * controls.DAY_MS
    real = (
        sd.filter(pl.col("wallet").is_in(pl.Series(court, dtype=pl.String).implode()))
        .with_columns(controls.real_from().alias("real_ms"))
        .drop_nulls("real_ms")
        .group_by("wallet")
        .agg(pl.col("real_ms").sort())
    )
    stops = dict(controls.stops(registry).iter_rows())
    rows = []
    for wallet, times in real.iter_rows():
        arr = np.asarray(times, dtype=np.int64)
        stop = stops.get(wallet)
        for split in splits:
            for t in _month_starts(split):
                if stop is not None and t >= stop:
                    continue
                t_ms = int(t.timestamp() * 1000)
                i = np.searchsorted(arr, t_ms - silent, "left")
                if i < len(arr) and arr[i] < t_ms:
                    rows.append((wallet, t, split))
    cases = pl.DataFrame(
        rows, schema={"wallet": pl.String, "t": TS, "split": pl.String}, orient="row"
    ).sort("t", "wallet")
    return cases.with_row_index("obs_id").with_columns(
        pl.col("obs_id").cast(pl.Int64), pl.lit("month").alias("moment")
    )


def recount(court: list[str], sd: pl.DataFrame) -> dict[str, int]:
    """5.2 step 4: court wallets active on or after 1 July 2024, and first seen after it."""
    start = datetime.combine(LEARN_START, datetime.min.time(), UTC)
    real = (
        sd.filter(pl.col("wallet").is_in(pl.Series(court, dtype=pl.String).implode()))
        .with_columns(controls.real_from().alias("real_ms"))
        .drop_nulls("real_ms")
        .group_by("wallet")
        .agg(pl.col("real_ms").min().alias("first"), pl.col("real_ms").max().alias("last"))
    )
    cut = int(start.timestamp() * 1000)
    return {
        "court_wallets": len(court),
        "with_real_transfers": real.height,
        "active_on_or_after_1_july_2024": real.filter(pl.col("last") >= cut).height,
        "first_seen_on_or_after_1_july_2024": real.filter(pl.col("first") >= cut).height,
    }


def court_test(
    court: list[str],
    transfers: pl.DataFrame,
    registry: pl.DataFrame,
    facts: pl.DataFrame,
    model: Any,
    feature_set: str,
    splits: tuple[str, ...] = ("tune",),
    seed: int = 42,
) -> dict[str, Any]:
    """AUROC of the model for court-named wallets against Set B-style comparison wallets drawn
    and matched as in P4 (2.5), with a bootstrap over court wallets. Aggregates only."""
    wallets = pl.concat([transfers["src"], transfers["dst"]]).unique().sort()
    hashes = controls.wallet_hashes(wallets.to_list())
    sd_court = clean.sides(transfers, court)
    cases = court_cases(court, sd_court, registry, splits)
    counts = recount(court, sd_court)
    if cases.is_empty():
        return {**counts, "months_scored": 0, "survivors": 0, "claim": False, "auroc": None}
    sample = hashes.filter(pl.col("sampled"))["wallet"]
    stop = controls.stops(registry)
    drawn = controls.set_a(
        cases.select("obs_id", "wallet", "t", "split"), clean.sides(transfers, sample), hashes, stop
    )
    a = (
        drawn.join(
            cases.select(pl.col("obs_id").alias("case_obs_id"), "t", "split", "moment"),
            on="case_obs_id",
        )
        .sort("case_obs_id", "draw")
        .with_row_index("obs_id", offset=cases.height)
        .with_columns(pl.col("obs_id").cast(pl.Int64), pl.lit("set_a").alias("group"))
    )
    # match_set_b treats the rows of group "frozen" as the cases; here they are the court wallets.
    obs = pl.concat(
        [
            cases.with_columns(
                pl.lit("frozen").alias("group"), pl.col("obs_id").alias("case_obs_id")
            ),
            a.select("obs_id", "wallet", "t", "split", "moment", "case_obs_id", "group"),
        ],
        how="diagonal_relaxed",
    ).sort("obs_id")
    sd = clean.sides(transfers, obs["wallet"].unique().to_list())
    features = build.compute(obs.select("obs_id", "wallet", "t"), sd, facts)["features"]
    clean_f = features.filter(pl.col("version") == "clean")
    history = controls.history_at(obs, sd)
    obs = controls.statuses(
        obs.join(history, on="obs_id", how="left"),
        clean_f,
        pl.DataFrame(schema={"wallet": pl.String, "month": pl.Date}),
    ).join(controls.cells(clean_f, history), on="obs_id", how="left")
    pairs = controls.match_set_b(obs)
    full = features.filter(pl.col("version") == "full").drop("version")
    cases_used = obs.filter(pl.col("obs_id").is_in(pairs["case_obs_id"].unique().implode()))
    # Each row's resampling unit is its court wallet: the case's own, or its case's.
    unit = cases_used.select(pl.col("obs_id").alias("case_obs_id"), pl.col("wallet").alias("unit"))
    rows = pl.concat(
        [
            cases_used.select("obs_id", pl.col("wallet").alias("unit"), pl.lit(1).alias("label")),
            pairs.join(unit, on="case_obs_id").select("obs_id", "unit", pl.lit(0).alias("label")),
        ]
    ).join(full, on="obs_id")
    survivors = cases_used["wallet"].n_unique()
    out = {
        **counts,
        "splits": list(splits),
        "months_scored": cases_used.height,
        "comparison_rows": rows.height - cases_used.height,
        "survivors": survivors,
        "claim": survivors >= MIN_COURT,
    }
    return {**out, **court_auroc(rows, model, feature_set, seed)}


def court_auroc(rows: pl.DataFrame, model: Any, feature_set: str, seed: int = 42) -> dict[str, Any]:
    """AUROC of court cases (label 1) against their matched rows (label 0), unweighted as in a
    matched design, with a 95% band from resampling court wallets (column unit)."""
    if rows["label"].n_unique() < 2:
        return {"auroc": None, "auroc_95": None}
    scores = np.asarray(model.score(data.matrix(rows, data.columns(feature_set))), dtype=float)
    y = rows["label"].to_numpy()
    units = rows["unit"].to_numpy()
    names = np.unique(units)
    rng = np.random.default_rng(seed)
    index = {n: np.flatnonzero(units == n) for n in names}
    draws = []
    for _ in range(int(settings()["warnings"]["bootstrap_resamples"])):
        pick = np.concatenate([index[n] for n in rng.choice(names, size=len(names))])
        if len(np.unique(y[pick])) == 2:
            draws.append(metrics.auroc(y[pick], scores[pick]))
    band = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))] if draws else None
    return {"auroc": metrics.auroc(y, scores), "auroc_95": band}


# --- the runs -----------------------------------------------------------------------------------


def _splits(test: bool, lock: Path, progress: Path) -> tuple[str, ...]:
    if test and not build.lock_recorded(lock, progress):
        raise StepRefused(
            "Test months stay shut until the analysis lock is recorded (plan 6.6); "
            "run without --test"
        )
    return ("test",) if test else ("tune",)


def _write(report: dict[str, Any], path: Path = REPORT) -> None:
    old = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({**old, **report}, indent=1) + "\n", encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.evaluate.freeze_types")
    parser.add_argument("step", choices=["types", "grid", "court"])
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    split = None if args.step == "types" else _splits(args.test, build.LOCK, build.PROGRESS)[0]
    from frostline.registry import locked

    # The Test months read the registry and evidence graph as locked (plan 6.6).
    path = locked.ensure() if split == "test" else build.REGISTRY
    registry = pl.read_parquet(path)
    types = freeze_types(registry, pl.read_parquet(LISTS / "list_entries.parquet"))
    if args.step == "types":
        report = {"types": {"composition": composition(types), "list_range": list_range(types)}}
    else:
        fit, feature_set = kept_fit()
        if args.step == "grid":
            learn, test = data.table("learn", registry=path), data.table(split, registry=path)
            report = {
                f"grid_{split}": {
                    col: type_grid(learn, test, types, col, fit, feature_set)
                    for col in ("origin", "outcome")
                }
            }
        else:
            from frostline import kg

            court = pl.read_parquet(LISTS / "court_labels.parquet")["wallet"].to_list()
            transfers = pl.read_parquet(clean.OUT / "transfers.parquet")
            model = fit(data.table("learn", registry=path))
            edges = locked.edges() if split == "test" else kg.load_edges()
            report = {
                f"court_{split}": court_test(
                    court,
                    transfers,
                    registry,
                    build.local_facts(edges),
                    model,
                    feature_set,
                    (split,),
                )
            }
    _write(report)
    print(json.dumps(report, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
