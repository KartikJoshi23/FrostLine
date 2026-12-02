"""P5: the measures of plan 6.2 on scored rows.

Rows carry a label (1 for a later-frozen wallet), a score and a prevalence weight (how many real
wallets the row stands for; models.data).

- AUROC is weighted by prevalence weights. AUPRC is on the sample as drawn (each later-frozen
  wallet against about 20 comparison wallets at each moment), because a table of moments has no
  single real prevalence; precision at the network's real mix comes from the calendar replay
  (evaluate.replay).
- Recall at false-alarm rates of 0.01%, 0.1% and 1%: the share of later-frozen rows above the
  score that flags that share of comparison wallets, counted with their weights.
- Calibration on the sample: Brier score and ten equal-count bins.
- Net benefit at a threshold probability p (6.7, check 3): (right - wrong * p / (1 - p)) / n.
"""

from __future__ import annotations

import numpy as np
import polars as pl
from sklearn.metrics import average_precision_score, roc_auc_score

FALSE_ALARM_RATES = (0.0001, 0.001, 0.01)


def weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    order = np.argsort(values, kind="stable")
    v, w = values[order], weights[order]
    cum = np.cumsum(w) / w.sum()
    return float(v[min(int(np.searchsorted(cum, q, side="left")), len(v) - 1)])


def auroc(y, s, w=None) -> float:
    return float(roc_auc_score(y, s, sample_weight=w))


def auprc(y, s, w=None) -> float:
    return float(average_precision_score(y, s, sample_weight=w))


def recall_at_false_alarm(y, s, w, rate: float) -> float:
    y, s, w = np.asarray(y), np.asarray(s), np.asarray(w, dtype=float)
    negative = y == 0
    cut = weighted_quantile(s[negative], w[negative], 1 - rate)
    return float((s[~negative] > cut).mean())


def brier(y, p) -> float:
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def calibration(y, p, bins: int = 10) -> list[dict]:
    """Ten bins of equal size by score: mean score against the share of label 1."""
    y, p = np.asarray(y), np.asarray(p)
    order = np.argsort(p, kind="stable")
    return [
        {
            "mean_score": float(p[part].mean()),
            "share_frozen": float(y[part].mean()),
            "rows": len(part),
        }
        for part in np.array_split(order, bins)
        if len(part)
    ]


def net_benefit(right: float, wrong: float, n: float, threshold: float) -> float:
    return (right - wrong * threshold / (1 - threshold)) / n


def summary(y, s, w, probabilities: bool = False) -> dict:
    y, s, w = np.asarray(y), np.asarray(s), np.asarray(w, dtype=float)
    out = {
        "rows": len(y),
        "later_frozen": int(y.sum()),
        "auroc": auroc(y, s, w),
        "auprc_sample": auprc(y, s),
        "recall_at_false_alarm": {
            str(rate): recall_at_false_alarm(y, s, w, rate) for rate in FALSE_ALARM_RATES
        },
    }
    if probabilities:
        out["brier_sample"] = brier(y, s)
        out["calibration_sample"] = calibration(y, s)
    return out


def by_moment(frame: pl.DataFrame, scores: np.ndarray, probabilities: bool = False) -> dict:
    """summary() for each moment of a table from models.data, with its scores."""
    f = frame.select("moment", "label", "prevalence_weight").with_columns(
        pl.Series("score", scores)
    )
    out = {}
    for (moment,), part in f.group_by(["moment"], maintain_order=True):
        if part["label"].n_unique() == 2:
            out[moment] = summary(
                part["label"].to_numpy(),
                part["score"].to_numpy(),
                part["prevalence_weight"].to_numpy(),
                probabilities,
            )
    return out
