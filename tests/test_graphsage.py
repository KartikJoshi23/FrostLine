"""P5, level 5 of plan 3.3: GraphSAGE on made-up data. Every graph is cut at its observation's own
time, the network learns from neighbours, and the rule against LightGBM is applied on Tune at seven
days. No address here is a real wallet, and no report may name one."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta

import numpy as np
import polars as pl
import pytest
from sklearn.metrics import roc_auc_score

from frostline.clean import transfers as clean
from frostline.models import graphsage, zoo

ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}|0x[0-9a-fA-F]{40}")
T = datetime(2025, 6, 1, 12, tzinfo=UTC)
DAY = timedelta(days=1)
TS = pl.Datetime("us", "UTC")


def transfers(rows) -> pl.DataFrame:
    """rows: (src, dst, when, usdt, small); nothing is planted only until a later time."""
    return pl.DataFrame(
        [
            (s, d, when, round(usdt * clean.MICRO), small, None, None)
            for s, d, when, usdt, small in rows
        ],
        schema={
            "src": pl.String,
            "dst": pl.String,
            "ts": TS,
            "amount_micro": pl.Int64,
            "small": pl.Boolean,
            "planted_until": TS,
            "lookalike_from": TS,
        },
        orient="row",
    )


def frozen(rows) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "wallet": [w for w, _ in rows],
            "frozen_ms": [int(at.timestamp() * 1000) for _, at in rows],
        },
        schema={"wallet": pl.String, "frozen_ms": pl.Int64},
    )


def one_observation(wallet: str = "w") -> pl.DataFrame:
    return pl.DataFrame(
        {"obs_id": [1], "wallet": [wallet], "t": [T]},
        schema={"obs_id": pl.Int64, "wallet": pl.String, "t": TS},
    )


def test_each_graph_is_cut_at_its_own_time():
    rows = [
        ("a", "w", T - 10 * DAY, 50, False),  # in the 90 days before t
        ("a", "w", T - 2 * DAY, 10, True),  # small, so planted at its own time (2.4)
        ("b", "w", T + timedelta(hours=1), 900, False),  # after t: never seen
        ("c", "w", T - 100 * DAY, 900, False),  # before the window
        ("w", "d", T - DAY, 20, False),  # the centre paid d
    ]
    public = frozen([("a", T - 5 * DAY), ("d", T + DAY)])  # a's freeze public before t; d's after
    nb = graphsage.neighbours(one_observation(), clean.sides(transfers(rows)), public)
    assert nb.columns == ["obs_id", *graphsage.NEIGHBOUR_COLS]  # neighbours are never named
    a, d = sorted(nb.iter_rows(named=True), key=lambda r: -r["usdt_in"])
    assert (a["usdt_in"], a["transfers_in"], a["planted"], a["frozen_by_t"]) == (60, 2, 1, 1)
    assert a["days_since"] == pytest.approx(2)
    assert (d["usdt_out"], d["transfers_out"], d["frozen_by_t"]) == (20, 1, 0)


def test_at_most_25_neighbours_those_that_moved_the_most():
    rows = [(f"s{k:02d}", "w", T - DAY, k + 1, False) for k in range(30)]
    nb = graphsage.neighbours(one_observation(), clean.sides(transfers(rows)), frozen([]))
    assert sorted(nb["usdt_in"]) == [float(k) for k in range(6, 31)]


def test_the_graphs_follow_the_tables_order():
    table = pl.DataFrame({"obs_id": [5, 2, 9]})
    nb = pl.DataFrame(
        {"obs_id": [2, 2, 9], **{c: [1.0, 2.0, 3.0] for c in graphsage.NEIGHBOUR_COLS}}
    )
    g = graphsage.graphs(table, nb)
    assert g.ptr.tolist() == [0, 0, 2, 3] and g.x[:, 0].tolist() == [1.0, 2.0, 3.0]


def test_the_network_reads_its_neighbours(monkeypatch):
    monkeypatch.setattr(zoo, "SEEDS", (0,))
    monkeypatch.setattr(graphsage.GraphSAGE, "MIN_STEPS", 300)
    rng = np.random.default_rng(0)
    n = 400
    y = (np.arange(n) % 2).astype(float)
    X = rng.normal(size=(n, 3))  # the centre's own features say nothing
    counts = rng.integers(1, 4, n)
    x = rng.normal(size=(int(counts.sum()), len(graphsage.NEIGHBOUR_COLS)))
    x[:, graphsage.NEIGHBOUR_COLS.index("frozen_by_t")] = np.repeat(y, counts)
    g = graphsage.Graphs(ptr=np.concatenate([[0], np.cumsum(counts)]), x=x)
    s = graphsage.GraphSAGE(batch=64).fit(X, g, y, np.ones(n)).score(X, g)
    assert roc_auc_score(y, s) > 0.9  # only the neighbours carry the signal
    again = graphsage.GraphSAGE(batch=64).fit(X, g, y, np.ones(n)).score(X, g)
    assert np.allclose(s, again)  # the same seed gives the same scores


def test_the_rule_against_lightgbm_on_tune_at_seven_days(p4, tmp_path, monkeypatch):
    monkeypatch.setattr(zoo, "SEEDS", (0,))
    monkeypatch.setattr(graphsage.GraphSAGE, "MIN_STEPS", 200)
    tuned = tmp_path / "p5_tune.json"
    settings = {"with_balance": {"lightgbm": {"params": {"num_leaves": 15}}}}
    tuned.write_text(json.dumps({"settings": settings}), encoding="utf-8")
    common = {
        "out_dir": p4.out,
        "transfers_dir": p4.transfers_dir,
        "registry_path": p4.registry_path,
        "edges": p4.edges,
        "tune_report": tuned,
        "n": 50,
    }
    r = graphsage.tune(**common, lock=tmp_path / "no-lock.md", progress=p4.progress)
    change = r["tune_7d"]["auprc_change"]
    assert set(change) == {"value", "low", "high"}
    assert r["kept"] is (change["low"] > 0)
    assert r["tune_7d"]["rows"] > r["tune_7d"]["frozen_rows"] > 0
    assert set(r["tune_7d"]["auprc"]) == {"lightgbm", "graphsage"}
    assert r["graph"]["learn"]["mean_neighbours"] > 0
    assert not ADDRESS.search(json.dumps(r, default=str))
    path = tmp_path / "p5_graphsage.json"
    graphsage.write_report(r, path)
    assert b"\r\n" not in path.read_bytes()
    # Once the lock is recorded, it fixes the kept model: GraphSAGE is tried only before it.
    lock = tmp_path / "analysis-lock.md"
    lock.write_text("lock\n", encoding="utf-8")
    progress = tmp_path / "progress.md"
    progress.write_text(hashlib.sha256(lock.read_bytes()).hexdigest(), encoding="utf-8")
    with pytest.raises(PermissionError):
        graphsage.tune(**common, lock=lock, progress=progress)
