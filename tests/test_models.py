"""P5: the model tables, the candidates and baselines, and the measures (plan 3.3, 6.2), on
made-up data. No address here is a real wallet."""

from __future__ import annotations

import numpy as np
import polars as pl
import pytest
from sklearn.metrics import roc_auc_score

from frostline.config import settings
from frostline.evaluate import metrics
from frostline.features.columns import FEATURES
from frostline.models import data, zoo

COLS = list(FEATURES)


def made_up(n: int = 600, seed: int = 3) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Rows with every feature column; later-frozen rows send faster and keep less."""
    rng = np.random.default_rng(seed)
    y = (rng.random(n) < 0.25).astype(int)
    X = rng.lognormal(2, 1, (n, len(COLS)))
    X[:, COLS.index("per_day_7d")] *= 1 + 3 * y
    X[:, COLS.index("dwell_median_hours_7d")] /= 1 + 4 * y
    X[:, COLS.index("reciprocity_30d")] = rng.random(n) * 0.3 + 0.5 * y
    X[rng.random(X.shape) < 0.05] = np.nan
    return X, y, np.ones(n)


# --- Candidates and baselines -------------------------------------------------------------------


@pytest.mark.parametrize("name", ["logistic", "lightgbm", "mlp"])
def test_each_candidate_learns_a_clear_signal_and_scores_the_same_twice(name, monkeypatch):
    monkeypatch.setattr(zoo, "SEEDS", (0,))  # one of the five seeds, to keep the test quick
    monkeypatch.setattr(zoo.MLP, "MIN_STEPS", 400)
    X, y, w = made_up()
    params = zoo.GRID[name][0]
    a = zoo.CANDIDATES[name](**params).fit(X[:400], y[:400], w[:400], COLS)
    b = zoo.CANDIDATES[name](**params).fit(X[:400], y[:400], w[:400], COLS)
    s = a.score(X[400:])
    assert roc_auc_score(y[400:], s) > 0.85
    assert np.allclose(s, b.score(X[400:]))


def test_the_best_single_number_is_chosen_on_learn_in_either_direction():
    X, y, w = made_up()
    X[:, COLS.index("max_usdt_7d")] = -10.0 * y + np.random.default_rng(0).random(len(y))
    m = zoo.SingleNumber().fit(X, y, w, COLS)
    assert m.feature == "max_usdt_7d" and m.sign == -1.0
    assert roc_auc_score(y, m.score(X)) > 0.99


def test_the_checklist_counts_the_red_flags_beyond_learn_percentiles():
    X, y, w = made_up()
    m = zoo.Checklist().fit(X, y, w, COLS)
    assert {COLS[j] for j, _, _ in m.rules} == {f for f, _, _ in zoo.CHECKLIST}
    fired = m.fired(X)
    assert fired.min() >= 0 and fired.max() <= len(zoo.CHECKLIST)
    assert fired[y == 1].mean() > fired[y == 0].mean()
    s = m.score(X)
    assert np.array_equal(np.floor(s), fired) and len(np.unique(s)) == len(s)
    # Without a column, its rule is left out, as in the set without balance features.
    short = [c for c in COLS if c != "pass_through_7d"]
    fewer = zoo.Checklist().fit(X[:, [COLS.index(c) for c in short]], y, w, short)
    assert len(fewer.rules) == len(m.rules) - 1


def test_the_floors():
    X, y, w = made_up()
    a = zoo.ActivityOnly().fit(X, y, w, COLS)
    assert np.array_equal(a.score(X), np.where(np.isnan(X[:, a.index]), -np.inf, X[:, a.index]))
    r = zoo.RandomRanking()
    assert np.array_equal(r.score(X), r.score(X)) and abs(roc_auc_score(y, r.score(X)) - 0.5) < 0.1


def test_lightgbm_gives_its_own_feature_contributions():
    X, y, w = made_up()
    m = zoo.LightGBM(num_leaves=15).fit(X, y, w, COLS)
    contrib = m.contributions(X[:5])
    assert contrib.shape == (5, len(COLS) + 1)


# --- Measures ------------------------------------------------------------------------------------


def test_weighted_quantile_and_recall_at_a_false_alarm_rate():
    assert metrics.weighted_quantile(np.array([1.0, 2, 3, 4]), np.array([1.0, 1, 1, 1]), 0.5) == 2
    assert metrics.weighted_quantile(np.array([1.0, 2, 3, 4]), np.array([1.0, 1, 1, 7]), 0.5) == 4
    y = np.array([1, 1, 0, 0, 0, 0])
    s = np.array([0.9, 0.25, 0.8, 0.3, 0.2, 0.1])
    w = np.array([1.0, 1, 10, 10, 10, 70])
    # Flagging 15% of the weighted comparison wallets puts the line at 0.3 (only the one at 0.8,
    # with 10% of the weight, is above it): one of the two later-frozen rows is above the line.
    assert metrics.recall_at_false_alarm(y, s, w, 0.15) == 0.5


def test_net_benefit_is_positive_exactly_when_precision_beats_the_threshold():
    assert metrics.net_benefit(5, 95, 1000, 0.04) > 0  # 5% right
    assert metrics.net_benefit(3, 97, 1000, 0.04) < 0  # 3% right
    assert metrics.net_benefit(4, 96, 1000, 0.04) == pytest.approx(0)


def test_measures_by_moment():
    frame = pl.DataFrame(
        {
            "moment": ["7d"] * 4 + ["1h"] * 4,
            "label": [1, 0, 0, 0, 1, 1, 0, 0],
            "prevalence_weight": [1.0, 10, 10, 10, 1, 1, 5, 5],
        }
    )
    out = metrics.by_moment(frame, np.array([0.9, 0.1, 0.2, 0.3, 0.8, 0.2, 0.5, 0.1]))
    assert out["7d"]["auroc"] == 1.0 and out["7d"]["later_frozen"] == 1
    # 1h: the frozen row at 0.8 beats both comparison rows, the one at 0.2 beats only 0.1.
    assert out["1h"]["auroc"] == pytest.approx(0.75)
    assert set(out["7d"]["recall_at_false_alarm"]) == {"0.0001", "0.001", "0.01"}
    calib = metrics.summary(frame["label"], np.linspace(0, 1, 8), np.ones(8), True)
    assert sum(b["rows"] for b in calib["calibration_sample"]) == 8


# --- The tables from P4's outputs ----------------------------------------------------------------


def test_the_tables_carry_labels_weights_and_bootstrap_units(p4, monkeypatch):
    t = data.table("learn", "full", p4.out, p4.registry_path, p4.lock, p4.progress)
    assert set(t["status"]) == {"scored"} and set(t["split"]) == {"learn"}
    frozen = t.filter(pl.col("label") == 1)
    assert set(frozen["group"]) == {"frozen"} and set(t.filter(pl.col("label") == 0)["group"]) == {
        "set_a"
    }
    assert (frozen["prevalence_weight"] == 1).all()
    assert (
        t.filter(pl.col("label") == 0)["prevalence_weight"].to_list()
        == t.filter(pl.col("label") == 0)["weight"].to_list()
    )
    # The rows of one freeze batch share a bootstrap unit.
    assert frozen.group_by("batch_id").agg(pl.col("unit").n_unique())["unit"].max() == 1
    assert (t["learn_weight"] == 1).all()
    # A batch's learning weight is capped (plan 2.7): with a cap of 1, a batch of two weighs half.
    monkeypatch.setitem(settings()["rules"], "batch_weight_cap", 1)
    capped = data.table("learn", "full", p4.out, p4.registry_path, p4.lock, p4.progress)
    f1 = capped.filter(pl.col("wallet") == p4.a["F1"])
    assert set(f1["learn_weight"]) == {0.5}
    with pytest.raises(PermissionError):
        data.table("test", "full", p4.out, p4.registry_path, p4.lock, p4.progress)


def test_feature_sets_for_each_moment():
    assert data.columns("with_balance") == COLS
    assert data.set_for(False, "3d") == "without_balance_near"
    assert data.set_for(False, "7d") == "without_balance_early"
    assert data.set_for(True, "1h") == "with_balance"
    assert "pass_through_7d" in data.columns("without_balance_early")
    assert "pass_through_7d" not in data.columns("without_balance_near")
    assert "in_usdt_30d" not in data.columns("without_balance_early")
