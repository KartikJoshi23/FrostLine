"""P5: RQ1, how different later-frozen wallets are from wallets like them (plan 4, RQ1).

At one moment, for each feature: the standardised difference between later-frozen wallets and
their Set B wallets (difference of means over the pooled standard deviation), with a 95% interval
from the bootstrap over freeze batches (6.4), a p value from the same resamples, and
false-discovery control at 5% across features (Benjamini and Hochberg). Set B was matched on four
bands (2.5), so differences in those variables say little; plan 2.5 reports them against Set A.
"""

from __future__ import annotations

import warnings

import numpy as np
import polars as pl

from frostline.evaluate import bootstrap

FDR = 0.05


def _smd(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Standardised differences of every column of x between y == 1 and y == 0, rows weighted."""
    out = []
    for label in (1, 0):
        rows = y == label
        v, ww = x[rows], w[rows][:, None]
        seen = ~np.isnan(v)
        total = (ww * seen).sum(axis=0)
        with np.errstate(invalid="ignore", divide="ignore"):
            mean = (np.where(seen, v, 0) * ww).sum(axis=0) / total
            var = (np.where(seen, (v - mean) ** 2, 0) * ww).sum(axis=0) / total
        out.append((mean, var))
    (m1, v1), (m0, v0) = out
    with np.errstate(invalid="ignore", divide="ignore"):
        return (m1 - m0) / np.sqrt((v1 + v0) / 2)


def benjamini_hochberg(p: np.ndarray) -> np.ndarray:
    """Adjusted p values (q)."""
    n = len(p)
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(q, 1.0)
    return out


def differences(sets: pl.DataFrame, features: list[str], n=None, seed=bootstrap.SEED) -> list[dict]:
    """One row per feature: value, interval, p, q and whether it passes false-discovery control.
    sets holds the matched rows (label 1 for later-frozen) with a unit and the feature columns."""
    n = bootstrap.resamples() if n is None else n
    x = sets.select(pl.col(features).cast(pl.Float64)).to_numpy()
    y = sets["label"].to_numpy()
    units = sets["unit"].rank("dense").cast(pl.Int64).to_numpy() - 1
    k = int(units.max()) + 1
    point = _smd(x, y, np.ones(len(y)))
    rng = np.random.default_rng(seed)
    draws = np.array(
        [
            _smd(x, y, np.bincount(rng.integers(0, k, k), minlength=k)[units].astype(float))
            for _ in range(n)
        ]
    )
    with np.errstate(invalid="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # a feature missing in every row
        low, high = np.nanpercentile(draws, [2.5, 97.5], axis=0)
        below = np.nanmean(np.where(np.isnan(draws), np.nan, draws <= 0), axis=0)
    p = np.clip(2 * np.minimum(below, 1 - below), 1 / (n + 1), 1.0)
    p = np.where(np.isnan(point), 1.0, p)
    q = benjamini_hochberg(p)
    return [
        {
            "feature": f,
            "value": None if np.isnan(point[i]) else round(float(point[i]), 4),
            "low": None if np.isnan(low[i]) else round(float(low[i]), 4),
            "high": None if np.isnan(high[i]) else round(float(high[i]), 4),
            "p": round(float(p[i]), 6),
            "q": round(float(q[i]), 6),
            "passes_fdr": bool(q[i] <= FDR),
        }
        for i, f in enumerate(features)
    ]
