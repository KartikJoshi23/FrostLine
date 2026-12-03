"""P7, D3 (plan 3.1, 5.3) on made-up data: the three versions, their lines at equal workload, the
planted records, and the cost-to-frame test. Every wallet is made up (tests/p4world.py); the test
is simulated on a copy of the data, and no output may name a wallet."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta

import numpy as np
import polars as pl
import pytest

from frostline.evaluate import framing, metrics
from frostline.features import build
from frostline.features.columns import FEATURES
from frostline.models import data, zoo

ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}")


def logistic(table: pl.DataFrame, cols: list[str]):
    model = zoo.CANDIDATES["logistic"](C=1.0)
    return model.fit(
        data.matrix(table, cols), table["label"].to_numpy(), table["learn_weight"].to_numpy(), cols
    )


def tables(p4, split: str) -> dict[str, pl.DataFrame]:
    kw = {"out_dir": p4.out, "registry": p4.registry_path, "lock": p4.lock, "progress": p4.progress}
    return {v: data.table(split, v, **kw) for v in ("full", "clean")}


def test_owner_only_keeps_what_the_wallet_writes_itself():
    cols = framing.owner_columns("with_balance")
    assert cols and all(FEATURES[c].writer == "owner" for c in cols)
    assert "in_usdt_7d" not in cols and "out_usdt_7d" in cols
    specs = framing.version_specs("with_balance")
    assert [specs[v][0] for v in ("Full", "Clean", "Owner-only")] == ["full", "clean", "full"]


def test_planted_records_have_the_families_sizes_and_marks():
    t = datetime(2025, 12, 1, tzinfo=UTC)
    small = framing.plant("w", t, "small", 100)
    assert small.height == 10 and set(small["amount_micro"]) == {10_000_000}
    assert small["small"].all() and small["planted_until"].is_null().all()
    large = framing.plant("w", t, "large", 1_000)
    assert large.height == 5 and set(large["amount_micro"]) == {200_000_000}
    assert not large["small"].any()
    assert framing.plant("w", t, "large", 10).is_empty()
    assert framing.plant("w", t, "zero_value", 10_000).is_empty()
    assert framing.plant("w", t, "small", 0).is_empty()
    assert ((small["ts"] < t) & (small["ts"] >= t - timedelta(days=7))).all()
    assert small["src"].n_unique() == 10 and (small["dst"] == "w").all()
    # Scene 7's meter plants payments of 10 USDT, marked as the small family's are.
    meter = framing.plant("w", t, framing.METER, 30)
    assert meter.height == 3 and set(meter["amount_micro"]) == {10_000_000}
    assert meter["small"].all() and meter["planted_until"].is_null().all()


@pytest.fixture(scope="module")
def scenarios(p4):
    tune = tables(p4, "tune")
    targets = framing.draw_targets(tune["full"], 3)
    feats = framing.scenario_features(targets, p4.transfers(), build.local_facts(p4.edges))
    return targets, feats


def test_without_planting_the_features_are_p4s_own(p4, scenarios):
    targets, feats = scenarios
    stored = p4.features()
    cols = data.columns("with_balance")
    for target in targets["obs_id"].to_list():
        for version in ("full", "clean"):
            mine = feats.filter(
                (pl.col("target") == target)
                & (pl.col("family") == "none")
                & (pl.col("version") == version)
            ).select(cols)
            theirs = stored.filter(
                (pl.col("obs_id") == target) & (pl.col("version") == version)
            ).select(cols)
            assert mine.equals(theirs), (target, version)


def test_planting_moves_full_but_never_clean_or_owner_features(scenarios):
    targets, feats = scenarios
    owner = framing.owner_columns("with_balance")
    target = targets["obs_id"][0]

    def at(family, budget, version):
        return feats.filter(
            (pl.col("target") == target)
            & (pl.col("family") == family)
            & (pl.col("budget") == budget)
            & (pl.col("version") == version)
        ).row(0, named=True)

    base_full, base_clean = at("none", 0, "full"), at("none", 0, "clean")
    small_full, small_clean = at("small", 100, "full"), at("small", 100, "clean")
    assert small_full["in_usdt_7d"] == pytest.approx(base_full["in_usdt_7d"] + 100)
    assert small_full["senders_7d"] == base_full["senders_7d"] + 10
    assert all(small_clean[c] == base_clean[c] for c in data.columns("with_balance"))
    large_full = at("large", 1_000, "full")
    assert large_full["in_usdt_7d"] == pytest.approx(base_full["in_usdt_7d"] + 1_000)
    assert all(large_full[c] == base_full[c] for c in owner)
    assert all(at("zero_value", 10_000, "full")[c] == base_full[c] for c in owner)


@pytest.fixture(scope="module")
def ran(p4):
    learn, tune = tables(p4, "learn"), tables(p4, "tune")
    specs = framing.version_specs("with_balance")
    models = framing.fit_versions(learn, specs, logistic)
    rows = tune["full"].filter((pl.col("moment") == "7d") & (pl.col("label") == 0))
    scores = models["Full"].score(data.matrix(rows, specs["Full"][1]))
    line = metrics.weighted_quantile(
        np.asarray(scores, dtype=float), rows["prevalence_weight"].to_numpy(), 0.8
    )
    report = framing.run(
        learn, tune, p4.transfers(), build.local_facts(p4.edges), logistic, line, n_targets=40
    )
    return report, models, specs, tune


def test_every_version_warns_at_the_same_workload(ran):
    report, models, specs, tune = ran
    shares = []
    for name, (version, cols) in specs.items():
        rows = tune[version].filter((pl.col("moment") == "7d") & (pl.col("label") == 0))
        s = np.asarray(models[name].score(data.matrix(rows, cols)), dtype=float)
        w = rows["prevalence_weight"].to_numpy()
        shares.append(w[s >= report["versions"][name]["line"]].sum() / w.sum())
    assert max(shares) - min(shares) < 0.15  # the same share, up to ties in a small sample


def test_the_cost_to_frame_report(ran):
    report, *_ = ran
    framed = report["framed_share"]
    assert set(framed) == {"Full", "Clean", "Owner-only"}
    for version in framed.values():
        assert set(version) == {"zero_value", "small", "large", "any family"}
        for family in version.values():
            assert list(family) == ["fees only", "10 USDT", "100 USDT", "1,000 USDT", "10,000 USDT"]
            assert all(v is None or 0 <= v <= 1 for v in family.values())
            shares = [v for v in family.values() if v is not None]
            assert shares == sorted(shares)  # more money never frames fewer wallets
    # What a stranger writes cannot move what only the wallet writes, and Clean drops small junk.
    assert set(framed["Owner-only"]["any family"].values()) <= {0.0, None}
    assert set(framed["Clean"]["small"].values()) <= {0.0, None}
    assert all(set(framed[v]["zero_value"].values()) <= {0.0, None} for v in framed)
    assert set(report["success_test"]) == {"Clean", "Owner-only"}
    assert report["rules"].startswith("Simulated offline")
    assert not ADDRESS.search(json.dumps(report))


def test_scene_7s_meter_is_a_median_per_version_that_moves_only_full(ran):
    report, *_ = ran
    assert report["meter"]["payment_usdt"] == framing.SMALL_USDT
    medians = report["meter"]["median_score"]
    assert set(medians) == {"Full", "Clean", "Owner-only"}
    for trace in medians.values():
        assert len(trace) == framing.METER_PAYMENTS + 1 and all(0 <= s <= 1 for s in trace)
    # Clean drops the planted payments and Owner-only never reads them, so neither moves.
    assert len(set(medians["Clean"])) == 1 and len(set(medians["Owner-only"])) == 1
    assert len(set(medians["Full"])) > 1
    # The meter's scenario never enters the cost-to-frame shares or costs.
    assert set(report["framed_share"]["Full"]) == {"zero_value", "small", "large", "any family"}


def test_test_months_wait_for_the_lock(tmp_path):
    lock, progress = tmp_path / "lock.md", tmp_path / "progress.md"
    lock.write_text("rules\n", encoding="utf-8")
    progress.write_text("no lock yet\n", encoding="utf-8")
    assert framing._split(False, lock, progress) == "tune"
    with pytest.raises(framing.StepRefused, match="analysis lock"):
        framing._split(True, lock, progress)
    progress.write_text(hashlib.sha256(lock.read_bytes()).hexdigest(), encoding="utf-8")
    assert framing._split(True, lock, progress) == "test"
