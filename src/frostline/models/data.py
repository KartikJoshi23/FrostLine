"""P5: the tables the models learn from and are judged on (plan 3.3, 6.2, 6.4).

Rows are the P4 observations with status "scored" (2.5): later-frozen wallets at their eight
moments (label 1) and Set A (label 0). Features come only through build.read_features, which
keeps Test shut until the analysis lock (6.6, L14). Each row also carries:

- learn_weight: its weight in training. A freeze batch's learning weight is capped at that of 25
  wallets (2.7), so a frozen row weighs min(1, 25 / batch size); a comparison row weighs 1.
- prevalence_weight: how many real wallets it stands for (2.5): 1 for a later-frozen wallet, as
  the registry is a census, and its Set A weight for a comparison row.
- unit: its bootstrap unit (6.4): one per freeze batch for frozen rows, one per wallet otherwise.

Feature sets (3.2, L13): with balance, every feature; without, the second set, whose windowed
pass-through is kept only at seven days or more before S, so it has a near form (moments under
seven days) and an early form. Addresses stay inside this layer as keys and never reach a report.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl

from frostline.config import settings
from frostline.controls import sets as controls
from frostline.features import build
from frostline.features.columns import feature_columns

REGISTRY = build.REGISTRY
SETS = {
    "with_balance": (True, None),
    "without_balance_near": (False, "1h"),
    "without_balance_early": (False, "7d"),
}


def columns(feature_set: str) -> list[str]:
    balance, moment = SETS[feature_set]
    return feature_columns(balance, moment)


def near(moment: str) -> bool:
    """A moment under seven days before S, where windowed pass-through is left out (3.2)."""
    return controls.moment_hours(moment) < 7 * 24


def set_for(balance: bool, moment: str) -> str:
    """The feature set a moment is judged with."""
    if balance:
        return "with_balance"
    return "without_balance_near" if near(moment) else "without_balance_early"


def table(
    split: str,
    version: str = "full",
    out_dir: Path = build.OUT,
    registry: Path = REGISTRY,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
) -> pl.DataFrame:
    """The scored observations of one split with their features in one version (plan 2.4: full
    or clean), label, weights and bootstrap unit. Test is refused before the lock."""
    features = build.read_features(split, version, out_dir, lock, progress)
    obs = pl.read_parquet(out_dir / "observations.parquet").filter(
        (pl.col("split") == split) & (pl.col("status") == "scored")
    )
    sizes = (
        pl.read_parquet(registry, columns=["batch_id"])
        .filter(pl.col("batch_id").is_not_null())
        .group_by("batch_id")
        .len("batch_size")
    )
    cap = float(settings()["rules"]["batch_weight_cap"])
    frozen = pl.col("group") == "frozen"
    unit = (
        pl.when(frozen & pl.col("batch_id").is_not_null())
        .then(pl.format("batch {}", pl.col("batch_id")))
        .otherwise(pl.format("wallet {}", pl.col("wallet")))
    )
    return (
        obs.join(features.drop("version"), on="obs_id", how="inner")
        .join(sizes, on="batch_id", how="left")
        .with_columns(
            frozen.cast(pl.Int8).alias("label"),
            pl.when(frozen)
            .then(pl.min_horizontal(pl.lit(1.0), cap / pl.col("batch_size").fill_null(1)))
            .otherwise(pl.lit(1.0))
            .alias("learn_weight"),
            pl.when(frozen)
            .then(pl.lit(1.0))
            .otherwise(pl.col("weight"))
            .alias("prevalence_weight"),
            unit.rank("dense").cast(pl.Int64).sub(1).alias("unit"),
        )
        .sort("obs_id")
    )


def matrix(frame: pl.DataFrame, cols: list[str]) -> np.ndarray:
    """Features as float64, with missing values as NaN."""
    return frame.select(pl.col(cols).cast(pl.Float64)).to_numpy()
