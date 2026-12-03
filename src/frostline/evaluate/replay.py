"""P5: the calendar replay (plan RQ2, 6.7, 6.9). Every day of a split, score every active wallet
without knowing who will be frozen, list a wallet again only after 30 days, and judge each warning
by the votes that followed. The live lists (6.9) run the same way each day.

Population on each day t (00:00 UTC, the data cut-off of a daily run):
- every registry wallet (P1, a census of the wallets voted on or frozen) that is active at t and
  not yet voted on or frozen, with weight 1;
- the split's part of the hash sample outside the registry (2.7, one split per comparison wallet),
  active at t, each standing for 600 wallets (1 in 200, one part in three).
Active means a real transfer in the 30 days before t, as for the pool (2.5). Wallets set aside at
t (not enough history, very busy, output guard) are counted, never scored.

Warnings: each day, a scored wallet at or above the line is warned unless it was warned in the 30
days before (relist_after_days). The line is set on the split's own days so that about 1,000 new
warnings a month come out network-wide (per_month), each warning counted by its weight (6.7).

Judging (RQ2, agreed 25 November 2026): a warning is right if the wallet's first public vote
starts within the 30 days after it, and wrong otherwise. A vote is caught if the wallet was warned
in the 30 days before it, and caught early if at least 7 days before; its lead time runs from the
earliest of those warnings. Only warnings whose 30 days end inside the split are judged, and only
votes whose 30 days before lie inside it, so no vote from a later split is used.

The honest count (scene 5 of the dashboard, plan 7.3.2): per 1,000 judged warnings, by weight,
how many were right, how many early (right, with the vote at least early_days after the warning)
and how many wrong, each with a 95% interval from resampling freeze batches (6.4), as check 3
does: the right warnings of one batch move together, and every other warning is a unit of its
own. It is given at the main line and at the lines for the other workloads of 6.2 and 6.7
(per_month_variants: 100 and 500 warnings a month), each set on the Tune days.

The time machine (scene 4, plan 7.3.2; 10.1, rule 4): already-frozen wallets as they looked on
each of the days before their vote, beside their Set B wallets on the same dates. Each point is a
path of daily scores read from the replay; it carries no wallet and no identifier, the points are
shuffled, and the scores are rounded. A path of daily scores is still one wallet's, so the strip
is kept with the data (data/final), never in the reports that go into git.

Caveat for the team: about 1,000 warnings a month network-wide is about one active wallet in
12,000, so the part of the hash sample yields only a few warned wallets a month, each standing
for 600. Counts of wrong warnings are estimates with wide bands.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import polars as pl

from frostline.clean import transfers as clean
from frostline.config import settings
from frostline.controls import sets as controls
from frostline.evaluate import bootstrap
from frostline.features import build
from frostline.models import data

TS = pl.Datetime("us", "UTC")
DAY = timedelta(days=1)
SCREEN = {
    "transfers_7d": pl.col("n_in_7d") + pl.col("n_out_7d"),
    "usdt_7d": pl.col("in_usdt_7d") + pl.col("out_usdt_7d"),
    "counterparties_7d": pl.col("counterparties_7d"),
    "largest_7d": pl.col("max_usdt_7d"),
}


def rules() -> dict:
    w = settings()["warnings"]
    return {
        "per_month": w["per_month"],
        "per_month_variants": list(w["per_month_variants"]),
        "right_days": w["right_days"],
        "early_days": w["early_days"],
        "relist_after_days": w["relist_after_days"],
        "screen_max_per_day": settings()["trial"]["screen_max_per_day"],
    }


def split_days(split: str) -> list[datetime]:
    """Each day of a split at 00:00 UTC (plan 2.7)."""
    start, end = settings()["splits"][split]
    first = datetime(start.year, start.month, start.day, tzinfo=UTC)
    return [first + i * DAY for i in range((end - start).days + 1)]


def sample_weight() -> int:
    return round(1 / settings()["rules"]["hash_rate"]) * controls.PARTS


def population(transfers: pl.DataFrame, registry: pl.DataFrame, split: str) -> pl.DataFrame:
    """wallet, weight, in_registry: who a replay of one split may score."""
    reg = registry.select("wallet").unique()
    seen = pl.concat([transfers["src"], transfers["dst"]]).unique().to_list()
    hashes = controls.wallet_hashes(seen)
    sample = (
        hashes.filter(pl.col("sampled") & (pl.col("part") == split))
        .select("wallet")
        .join(reg, on="wallet", how="anti")
    )
    return pl.concat(
        [
            reg.with_columns(pl.lit(1.0).alias("weight"), pl.lit(True).alias("in_registry")),
            sample.with_columns(
                pl.lit(float(sample_weight())).alias("weight"), pl.lit(False).alias("in_registry")
            ),
        ]
    )


def grid(days: list[datetime], sd: pl.DataFrame, registry: pl.DataFrame) -> pl.DataFrame:
    """obs_id, wallet, t: each wallet on each day it is active and not yet voted on or frozen.
    sd holds the sides of the population's wallets."""
    spans = controls.pool_spans(sd, controls.stops(registry))
    day_ms = np.array([int(d.timestamp() * 1000) for d in days], dtype=np.int64)
    lo = np.searchsorted(day_ms, spans["start"].to_numpy(), "right")
    hi = np.searchsorted(day_ms, spans["end"].to_numpy(), "right")
    rows = (
        spans.select("wallet")
        .with_columns(pl.Series("lo", lo, dtype=pl.Int64), pl.Series("hi", hi, dtype=pl.Int64))
        .filter(pl.col("hi") > pl.col("lo"))
        .with_columns(pl.int_ranges("lo", "hi").alias("d"))
        .explode("d")
    )
    when = pl.Series("t", [days[int(i)] for i in rows["d"].to_list()], dtype=TS)
    return (
        rows.select("wallet")
        .with_columns(when)
        .sort("t", "wallet")
        .with_row_index("obs_id")
        .with_columns(pl.col("obs_id").cast(pl.Int64))
    )


def score(
    days: list[datetime],
    transfers: pl.DataFrame,
    registry: pl.DataFrame,
    guarded: pl.DataFrame,
    facts: pl.DataFrame,
    split: str,
    models: dict,
    version: str = "full",
) -> pl.DataFrame:
    """One row per wallet and day: weight, in_registry, status, the screen numbers and a score
    column per model. models maps a name to (model, feature set). Scores are null where a wallet
    is set aside."""
    pop = population(transfers, registry, split)
    wallets = pop["wallet"].to_list()
    sd = clean.sides(transfers, wallets)
    g = grid(days, sd, registry)
    if g.is_empty():
        return g
    features = build.compute(g, sd, facts)["features"]
    clean_f = features.filter(pl.col("version") == "clean")
    history = controls.history_at(g, sd)
    status = controls.statuses(g.join(history, on="obs_id", how="left"), clean_f, guarded)
    full = features.filter(pl.col("version") == "full").drop("version")
    chosen = features.filter(pl.col("version") == version).drop("version").sort("obs_id")
    rows = (
        g.join(pop, on="wallet", how="left")
        .join(status.select("obs_id", "status"), on="obs_id")
        .join(full.select("obs_id", *[e.alias(k) for k, e in SCREEN.items()]), on="obs_id")
        .sort("obs_id")
    )
    scored = (rows["status"] == "scored").to_numpy()
    table = chosen.filter(pl.Series(scored))
    for name, (model, feature_set) in models.items():
        values = np.full(rows.height, np.nan)
        if scored.any():
            values[scored] = model.score(data.matrix(table, data.columns(feature_set)))
        rows = rows.with_columns(pl.Series(name, values).fill_nan(None))
    return rows


def warn(
    rows: pl.DataFrame, column: str, line: float, relist_days: int | None = None
) -> pl.DataFrame:
    """wallet, t, weight, in_registry of each warning: a scored wallet at or above the line,
    unless it was warned in the relist_days before (6.9)."""
    relist = timedelta(days=rules()["relist_after_days"] if relist_days is None else relist_days)
    above = rows.filter(pl.col(column) >= line).sort("wallet", "t")
    out, last = [], {}
    for wallet, t, weight, reg in above.select("wallet", "t", "weight", "in_registry").iter_rows():
        prev = last.get(wallet)
        if prev is None or t - prev > relist:
            out.append((wallet, t, weight, reg))
            last[wallet] = t
    return pl.DataFrame(
        out,
        schema={"wallet": pl.String, "t": TS, "weight": pl.Float64, "in_registry": pl.Boolean},
        orient="row",
    )


def per_month(warnings: pl.DataFrame, days: list[datetime]) -> float:
    """Mean network-wide warnings a month over the replay's months."""
    months = sorted({d.strftime("%Y-%m") for d in days})
    totals = dict(
        warnings.group_by(pl.col("t").dt.strftime("%Y-%m").alias("m"))
        .agg(pl.col("weight").sum())
        .iter_rows()
    )
    return float(np.mean([totals.get(m, 0.0) for m in months]))


def line_for(rows: pl.DataFrame, column: str, days: list[datetime], budget: float) -> float:
    """The lowest score at which a month brings at most the budget of new warnings."""
    values = np.unique(rows[column].drop_nulls().to_numpy())
    if not len(values):
        return float("inf")
    lo, hi = 0, len(values) - 1
    if per_month(warn(rows, column, values[hi]), days) > budget:
        return float(np.nextafter(values[hi], np.inf))
    while lo < hi:
        mid = (lo + hi) // 2
        if per_month(warn(rows, column, values[mid]), days) <= budget:
            hi = mid
        else:
            lo = mid + 1
    return float(values[lo])


def votes(registry: pl.DataFrame) -> pl.DataFrame:
    return registry.filter(pl.col("first_vote_at").is_not_null()).select(
        "wallet", pl.col("first_vote_at").alias("s_at")
    )


def judge(
    warnings: pl.DataFrame, rows: pl.DataFrame, registry: pl.DataFrame, days: list[datetime]
) -> dict:
    """Right and wrong warnings, and caught, early and missed votes (module notes)."""
    judged = judged_warnings(warnings, registry, days)
    outcomes = vote_outcomes(warnings, rows, registry, days)
    right_w = float(judged.filter(pl.col("right"))["weight"].sum())
    wrong_w = float(judged.filter(~pl.col("right"))["weight"].sum())
    missed = outcomes.filter(~pl.col("caught"))
    lead = outcomes["lead_days"].drop_nulls()
    return {
        "warnings_judged": judged.height,
        "right": right_w,
        "wrong": wrong_w,
        "right_per_1000": 1000 * right_w / (right_w + wrong_w) if right_w + wrong_w else None,
        "votes": outcomes.height,
        "caught": int(outcomes["caught"].sum()),
        "caught_early": int(outcomes["early"].sum()),
        "missed_scored": int((missed["seen"] == "scored").sum()),
        "missed_set_aside": int((missed["seen"] == "set_aside").sum()),
        "missed_not_active": int((missed["seen"] == "not_active").sum()),
        "median_lead_days": float(lead.median()) if len(lead) else None,
        "scored_wallet_days": float(rows.filter(pl.col("status") == "scored")["weight"].sum()),
    }


def judged_warnings(
    warnings: pl.DataFrame, registry: pl.DataFrame, days: list[datetime]
) -> pl.DataFrame:
    """The warnings whose 30 days end inside the replay, each marked right or wrong."""
    gap = timedelta(days=rules()["right_days"])
    until = days[-1] + DAY
    right = (pl.col("s_at") > pl.col("t")) & (pl.col("s_at") <= pl.col("t") + gap)
    return (
        warnings.filter(pl.col("t") + gap <= until)
        .join(votes(registry), on="wallet", how="left")
        .with_columns(right.fill_null(False).alias("right"))
    )


def honest_count(judged: pl.DataFrame, registry: pl.DataFrame, n: int | None = None) -> dict:
    """Right, early and wrong per 1,000 judged warnings (judged_warnings), by weight, each with a
    95% interval from resampling freeze batches (module notes)."""
    n = bootstrap.resamples() if n is None else n
    if judged.is_empty():
        return {"warnings_judged": 0, "right": None, "early": None, "wrong": None}
    gap = timedelta(days=rules()["early_days"])
    rows = judged.join(registry.select("wallet", "batch_id"), on="wallet", how="left").with_columns(
        (pl.col("right") & (pl.col("s_at") - pl.col("t") >= gap)).fill_null(False).alias("early")
    )
    batch = rows.select(pl.when(pl.col("right")).then(pl.col("batch_id"))).to_series().to_list()
    units = bootstrap.unit_ids([None if b is None else int(b) for b in batch])
    k = int(units.max()) + 1
    weight = rows["weight"].to_numpy()
    per_unit = {
        name: np.bincount(units, weights=weight * flags, minlength=k)
        for name, flags in (
            ("right", rows["right"].to_numpy()),
            ("early", rows["early"].to_numpy()),
            ("wrong", (~rows["right"]).to_numpy()),
        )
    }
    total = per_unit["right"] + per_unit["wrong"]
    rng = np.random.default_rng(bootstrap.SEED)  # the resamples of check 3
    draws = {name: np.empty(n) for name in per_unit}
    for i in range(n):
        drawn = np.bincount(rng.integers(0, k, k), minlength=k)
        warned = drawn @ total
        for name, values in per_unit.items():
            draws[name][i] = 1000 * (drawn @ values) / warned
    out: dict = {"warnings_judged": rows.height, "resamples": n, "units": k}
    for name, values in per_unit.items():
        low, high = np.percentile(draws[name], [2.5, 97.5])
        out[name] = {
            "value": round(float(1000 * values.sum() / total.sum()), 6),
            "low": round(float(low), 6),
            "high": round(float(high), 6),
        }
    return out


TIME_MACHINE_DAYS = 90  # days before the vote that the strip shows
TIME_MACHINE_CASES = 60  # frozen wallets shown, drawn with a fixed seed; a choice for the team
TIME_MACHINE_DIGITS = 4  # scores are rounded


def time_machine(
    rows: pl.DataFrame,
    column: str,
    shown: pl.DataFrame,
    line: float,
    back: int = TIME_MACHINE_DAYS,
    seed: int = bootstrap.SEED,
) -> dict:
    """The strip (module notes). shown: wallet, s_at, later of each wallet to show (later is True
    for a frozen wallet and False for a comparison wallet, s_at the vote its dates follow).
    path[d] is the wallet's score at 00:00 UTC on the d-th day before the vote's day, d = 0 to
    back; None where it was not active or set aside."""
    points = shown.with_row_index("point").with_columns(
        pl.col("s_at").dt.truncate("1d").alias("day")
    )
    asked = points.select("point", "wallet", "day", pl.int_ranges(0, back + 1).alias("d")).explode(
        "d"
    )
    asked = asked.with_columns((pl.col("day") - pl.duration(days=pl.col("d"))).cast(TS).alias("t"))
    scores = rows.select("wallet", pl.col("t").cast(TS), pl.col(column).alias("score"))
    got = asked.join(scores, on=["wallet", "t"], how="left").sort("point", "d")
    paths: dict[int, list] = {}
    for point, value in got.select("point", "score").iter_rows():
        paths.setdefault(point, []).append(
            None if value is None else round(float(value), TIME_MACHINE_DIGITS)
        )
    rng = np.random.default_rng(seed)
    order = rng.permutation(points.height)
    later = points["later"].to_list()
    out = [
        {
            "id": f"p{i}",
            "later": bool(later[k]),
            "x": round(float(rng.random()), 4),
            "path": paths[k],
        }
        for i, k in enumerate(order.tolist())
    ]
    return {
        "line": line,
        "days": back,
        "frozen_wallets": int(sum(later)),
        "comparison_wallets": int(len(later) - sum(later)),
        "points": out,
    }


def vote_outcomes(
    warnings: pl.DataFrame, rows: pl.DataFrame, registry: pl.DataFrame, days: list[datetime]
) -> pl.DataFrame:
    """wallet, s_at, batch_id, caught, early, lead_days, seen: each vote whose 30 days before lie
    inside the replay. seen tells a missed vote's wallet apart: scored on some day of those 30,
    only set aside, or not active."""
    r = rules()
    gap = timedelta(days=r["right_days"])
    first, until = days[0], days[-1] + DAY
    window = (
        votes(registry)
        .filter((pl.col("s_at") >= first + gap) & (pl.col("s_at") < until))
        .join(registry.select("wallet", "batch_id"), on="wallet", how="left")
    )
    inside = (pl.col("t") >= pl.col("s_at") - gap) & (pl.col("t") < pl.col("s_at"))
    lead = (
        window.join(warnings.select("wallet", "t"), on="wallet")
        .filter(inside)
        .group_by("wallet")
        .agg(
            ((pl.col("s_at") - pl.col("t")).max().dt.total_milliseconds() / 86_400_000).alias(
                "lead_days"
            )
        )
    )
    seen = (
        window.join(rows.select("wallet", "t", "status"), on="wallet")
        .filter(inside)
        .group_by("wallet")
        .agg((pl.col("status") == "scored").any().alias("_scored"))
    )
    return (
        window.join(lead, on="wallet", how="left")
        .join(seen, on="wallet", how="left")
        .with_columns(
            pl.col("lead_days").is_not_null().alias("caught"),
            (pl.col("lead_days") >= r["early_days"]).fill_null(False).alias("early"),
            pl.when(pl.col("_scored"))
            .then(pl.lit("scored"))
            .when(pl.col("_scored").is_not_null())
            .then(pl.lit("set_aside"))
            .otherwise(pl.lit("not_active"))
            .alias("seen"),
        )
        .drop("_scored")
        .sort("s_at", "wallet")
    )


def run(rows: pl.DataFrame, column: str, registry: pl.DataFrame, days: list[datetime], budget=None):
    """The line for the budget, the warnings it gives and how they are judged."""
    budget = rules()["per_month"] if budget is None else budget
    line = line_for(rows, column, days, budget)
    warnings = warn(rows, column, line)
    return (
        line,
        warnings,
        {"line": line, "per_month": per_month(warnings, days)}
        | judge(warnings, rows, registry, days),
    )


def screen(rows: pl.DataFrame, warnings: pl.DataFrame, registry: pl.DataFrame, cap=None) -> dict:
    """For each screen number (6.9), keep each day's highest wallets up to the cap, network-wide,
    and count the warnings that survive. Set-aside wallets take places too, as they would in the
    live run."""
    cap = rules()["screen_max_per_day"] if cap is None else cap
    v = votes(registry)
    gap = timedelta(days=rules()["right_days"])
    marked = (
        warnings.select("wallet", "t")
        .join(v, on="wallet", how="left")
        .with_columns(
            ((pl.col("s_at") > pl.col("t")) & (pl.col("s_at") <= pl.col("t") + gap))
            .fill_null(False)
            .alias("right")
        )
    )
    out = {}
    for name in SCREEN:
        kept = (
            rows.select("wallet", "t", "weight", pl.col(name).fill_null(0).alias("v"))
            .sort(["t", "v"], descending=[False, True])
            .with_columns(pl.col("weight").cum_sum().over("t").alias("used"))
            .filter(pl.col("used") <= cap)
            .select("wallet", "t")
        )
        survive = marked.join(kept, on=["wallet", "t"], how="semi")
        out[name] = {
            "warnings_kept": survive.height,
            "right_kept": int(survive["right"].sum()),
            "warnings": marked.height,
            "right": int(marked["right"].sum()),
        }
    return out


def best_screen(result: dict) -> str:
    return max(result, key=lambda k: (result[k]["right_kept"], result[k]["warnings_kept"]))
