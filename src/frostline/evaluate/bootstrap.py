"""Uncertainty by bootstrap over batches (plan 6.4): 1,000 resamples, 95% intervals, and the same
resamples for every model when models are compared (paired).

Wallets frozen in one batch (plan 2.2) are not independent of each other, so they move together:
each batch is one unit, and every other wallet is a unit of its own. A resample draws as many
units as there are, with replacement, and weights each row by how often its unit was drawn.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from frostline.config import settings

SEED = 20261202  # fixed, so that every run gives the same intervals
LEVEL = 0.95
METRICS = {"auroc": roc_auc_score, "auprc": average_precision_score}


def resamples() -> int:
    """The number of resamples, from config (plan 6.4)."""
    return int(settings()["warnings"]["bootstrap_resamples"])


def unit_ids(batches: Sequence[int | None]) -> np.ndarray:
    """A unit number for each row: the rows of one batch share theirs, and a row without a batch
    has its own."""
    ids = np.empty(len(batches), dtype=np.int64)
    seen: dict[int, int] = {}
    nxt = 0
    for i, b in enumerate(batches):
        if b is not None and b in seen:
            ids[i] = seen[b]
            continue
        ids[i] = nxt
        if b is not None:
            seen[b] = nxt
        nxt += 1
    return ids


def _interval(draws: np.ndarray, point: float) -> dict[str, float]:
    tail = 100 * (1 - LEVEL) / 2
    low, high = np.percentile(draws, [tail, 100 - tail])
    return {"value": round(point, 6), "low": round(float(low), 6), "high": round(float(high), 6)}


def paired(
    y: np.ndarray,
    scores: dict[str, np.ndarray],
    units: np.ndarray,
    n: int | None = None,
    seed: int = SEED,
) -> dict:
    """AUROC and AUPRC of each model, with 95% intervals, and the change from the first model to
    each of the others, all computed on the same resamples."""
    y = np.asarray(y)
    if len(np.unique(y)) != 2:
        raise ValueError("both classes are needed for AUROC and AUPRC")
    n = resamples() if n is None else n
    names = list(scores)
    k = int(units.max()) + 1
    rng = np.random.default_rng(seed)
    draws = {(m, s): np.empty(n) for m in METRICS for s in names}
    done = 0
    while done < n:
        w = np.bincount(rng.integers(0, k, k), minlength=k)[units].astype(float)
        if not w[y == 1].any() or not w[y == 0].any():
            continue  # a resample that lost one class has no AUROC; draw again
        for m, fn in METRICS.items():
            for s in names:
                draws[(m, s)][done] = fn(y, scores[s], sample_weight=w)
        done += 1
    point = {(m, s): float(fn(y, scores[s])) for m, fn in METRICS.items() for s in names}
    base = names[0]
    return {
        "resamples": n,
        "seed": seed,
        "level": LEVEL,
        "units": k,
        "rows": len(y),
        "models": {s: {m: _interval(draws[(m, s)], point[(m, s)]) for m in METRICS} for s in names},
        "changes": {
            s: {
                m: _interval(draws[(m, s)] - draws[(m, base)], point[(m, s)] - point[(m, base)])
                for m in METRICS
            }
            for s in names[1:]
        },
    }
