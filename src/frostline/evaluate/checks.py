"""P5: the four checks and the verdict of plan 6.7, fixed before testing.

All four are made at seven days before the vote, with early warnings wherever warnings are counted.
Every interval is a 95% bootstrap over freeze batches (6.4, evaluate.bootstrap).

1. Real: against Set B at seven days, the model's AUROC beats the best single number's. It passes
   when the lower bound of the paired difference is above zero and a test that shuffles labels by
   batch gives p below 0.01. The shuffle moves the label within each matched set (a later-frozen
   wallet and its Set B wallets), the same way for every set of one freeze batch.
2. Better: at the same workload (each method's line set to give the model's monthly warnings),
   the model catches more later-frozen wallets early than the checklist and than the best single
   number. It passes when the lower bound of each paired difference in early catches, resampling
   vote batches, is above zero.
3. Useful: positive net benefit at a 4% threshold at the network's real mix (from the replay),
   with the lower bound above zero; also given from 1% to 10%.
4. Strong: checks 1 and 2 also hold without released wallets, without listed wallets, without the
   largest batches (over 25 wallets, the learning cap of 2.7), without balance features, on the
   Clean version, and in at least three of the four Test quarters.

The verdict is the first row of the 6.7 table that fits. A pattern the table does not cover (check
1 failing at seven days but passing only further out) is reported as such, never forced into a row.
"""

from __future__ import annotations

import numpy as np
import polars as pl
from sklearn.metrics import roc_auc_score

from frostline.config import settings
from frostline.evaluate import bootstrap, metrics

SEED = bootstrap.SEED
P_MAX = 0.01
PERMUTATIONS = 1000
THRESHOLDS = tuple(round(0.01 * k, 2) for k in range(1, 11))
LARGEST_BATCH = 25
VERDICTS = (
    "No early warning found.",
    "It only works in the last seven days before the vote.",
    "It is real, but no better than a checklist.",
    "It is real and better, but not useful at this scale.",
    "It is promising, and we name the check that failed.",
    "Useful early warning.",
)


def yield_line() -> float:
    return float(settings()["warnings"]["yield_line"])


def matched_sets(table: pl.DataFrame, set_b: pl.DataFrame, moment: str = "7d") -> pl.DataFrame:
    """obs_id, set_id, position, label, unit: the scored later-frozen rows at a moment (position
    0) and their scored Set B rows (positions 1 and up). table comes from models.data."""
    cases = table.filter((pl.col("label") == 1) & (pl.col("moment") == moment)).select(
        "obs_id", pl.col("obs_id").alias("set_id"), pl.lit(0).alias("position"), "unit"
    )
    members = (
        set_b.join(cases.select(pl.col("set_id").alias("case_obs_id")), on="case_obs_id")
        .join(table.select("obs_id", "unit"), on="obs_id")
        .sort("case_obs_id", "obs_id")
        .select(
            "obs_id",
            pl.col("case_obs_id").alias("set_id"),
            (pl.col("obs_id").rank("ordinal").over("case_obs_id")).cast(pl.Int32).alias("position"),
            "unit",
        )
    )
    keep = members.select(pl.col("set_id").unique())
    return (
        pl.concat([cases.join(keep, on="set_id", how="semi"), members], how="vertical_relaxed")
        .with_columns((pl.col("position") == 0).cast(pl.Int8).alias("label"))
        .sort("set_id", "position")
    )


def shuffle_p(
    sets: pl.DataFrame, s: np.ndarray, permutations: int = PERMUTATIONS, seed=SEED
) -> float:
    """p of the AUROC against Set B with labels moved within matched sets, batch by batch."""
    set_ix = sets["set_id"].rank("dense").cast(pl.Int64).to_numpy() - 1
    size = np.bincount(set_ix)
    first = sets.filter(pl.col("position") == 0).sort("set_id")
    batch_ix = first["unit"].rank("dense").cast(pl.Int64).to_numpy() - 1
    position = sets["position"].to_numpy()
    observed = roc_auc_score(sets["label"].to_numpy(), s)
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(permutations):
        k = np.floor(rng.random(batch_ix.max() + 1)[batch_ix] * size).astype(int)
        labels = (position == k[set_ix]).astype(int)
        hits += roc_auc_score(labels, s) >= observed
    return (1 + hits) / (1 + permutations)


def real(
    sets: pl.DataFrame, model: np.ndarray, single: np.ndarray, n=None, permutations=None
) -> dict:
    """Check 1 on one table of matched sets."""
    y, units = sets["label"].to_numpy(), sets["unit"].to_numpy()
    if len(np.unique(y)) < 2:
        return {"passed": False, "matched_sets": 0}
    boot = bootstrap.paired(y, {"single_number": single, "model": model}, units, n)
    change = boot["changes"]["model"]["auroc"]
    p = shuffle_p(sets, model, PERMUTATIONS if permutations is None else permutations)
    return {
        "passed": change["low"] > 0 and p < P_MAX,
        "matched_sets": int(y.sum()),
        "auroc": boot["models"]["model"]["auroc"],
        "auroc_single_number": boot["models"]["single_number"]["auroc"],
        "difference": change,
        "p_shuffle": p,
    }


def _units(batch: pl.Series) -> np.ndarray:
    return bootstrap.unit_ids([None if b is None else int(b) for b in batch.to_list()])


def _boot_sum(per_unit: np.ndarray, n: int, seed=SEED) -> np.ndarray:
    k = len(per_unit)
    rng = np.random.default_rng(seed)
    return np.array([np.bincount(rng.integers(0, k, k), minlength=k) @ per_unit for _ in range(n)])


def better(
    outcomes: dict[str, pl.DataFrame], against=("checklist", "single_number"), n=None
) -> dict:
    """Check 2: early catches of the model against each baseline, paired on the same votes.
    outcomes maps a method to replay.vote_outcomes; "model" is the kept model."""
    n = bootstrap.resamples() if n is None else n
    model = outcomes["model"].select("wallet", "batch_id", pl.col("early").alias("m"))
    out = {"passed": True}
    for name in against:
        both = model.join(outcomes[name].select("wallet", pl.col("early").alias("b")), on="wallet")
        units = _units(both["batch_id"])
        diff = (both["m"].cast(pl.Int64) - both["b"].cast(pl.Int64)).to_numpy()
        per_unit = np.bincount(units, weights=diff, minlength=units.max() + 1 if len(units) else 0)
        draws = _boot_sum(per_unit, n) if len(per_unit) else np.zeros(1)
        low, high = np.percentile(draws, [2.5, 97.5])
        result = {
            "early_model": int(both["m"].sum()),
            "early_baseline": int(both["b"].sum()),
            "votes": both.height,
            "difference": {"value": int(diff.sum()), "low": float(low), "high": float(high)},
        }
        result["passed"] = bool(low > 0)
        out["passed"] &= result["passed"]
        out[name] = result
    return out


def useful(judged: pl.DataFrame, registry: pl.DataFrame, scored: float, n=None) -> dict:
    """Check 3: net benefit of the model's judged warnings (replay.judged_warnings) at 4%, and from
    1% to 10%, with intervals from resampling freeze batches and comparison wallets."""
    n = bootstrap.resamples() if n is None else n
    rows = judged.join(registry.select("wallet", "batch_id"), on="wallet", how="left")
    batch = rows.select(pl.when(pl.col("right")).then(pl.col("batch_id"))).to_series()
    units = _units(batch)
    k = int(units.max()) + 1 if len(units) else 0
    right = np.bincount(units, weights=(rows["weight"] * rows["right"]).to_numpy(), minlength=k)
    wrong = np.bincount(units, weights=(rows["weight"] * ~rows["right"]).to_numpy(), minlength=k)
    rng = np.random.default_rng(SEED)
    counts = [np.bincount(rng.integers(0, k, k), minlength=k) for _ in range(n)] if k else []
    out = {}
    for t in THRESHOLDS:
        value = metrics.net_benefit(right.sum(), wrong.sum(), scored, t) if k else 0.0
        draws = [metrics.net_benefit(c @ right, c @ wrong, scored, t) for c in counts] or [0.0]
        low, high = np.percentile(draws, [2.5, 97.5])
        out[str(t)] = {"value": float(value), "low": float(low), "high": float(high)}
    main = out[str(yield_line())]
    return {"passed": main["low"] > 0, "at_yield_line": main, "by_threshold": out}


def strong(variants: dict[str, dict], quarters: dict[str, dict]) -> dict:
    """Check 4: checks 1 and 2 under each variant, and in at least three of four Test quarters.
    Each value holds the results of checks 1 and 2 ("real", "better")."""
    held = {
        name: bool(r["real"]["passed"] and r["better"]["passed"]) for name, r in variants.items()
    }
    quarter = {q: bool(r["real"]["passed"] and r["better"]["passed"]) for q, r in quarters.items()}
    failed = [name for name, ok in held.items() if not ok]
    if sum(quarter.values()) < 3:
        failed.append("three of four Test quarters")
    return {"passed": not failed, "variants": held, "quarters": quarter, "failed": failed}


def verdict(real_by_moment: dict[str, bool], better: bool, useful: bool, strong: dict) -> dict:
    """The first row of the 6.7 table that fits."""
    from frostline.controls.sets import moment_hours

    at_seven = real_by_moment.get("7d", False)
    near = [m for m, ok in real_by_moment.items() if ok and moment_hours(m) < 7 * 24]
    if not any(real_by_moment.values()):
        row = 0
    elif not at_seven and near:
        row = 1
    elif not at_seven:
        return {"verdict": None, "note": "check 1 fails at seven days but passes further out"}
    elif not better:
        row = 2
    elif not useful:
        row = 3
    elif not strong["passed"]:
        return {"verdict": VERDICTS[4], "row": 5, "failed": strong["failed"]}
    else:
        row = 5
    return {"verdict": VERDICTS[row], "row": row + 1}
