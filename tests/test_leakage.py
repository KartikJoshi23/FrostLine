"""The leakage checks L1 to L14 (plan 2.6) on made-up data.

Every check passes on the made-up world, and each one fails when the data are changed in the
way its rule guards against.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import timedelta

import polars as pl
import pytest

from frostline import kg
from frostline.clean import transfers as clean
from frostline.features import build, leakage
from frostline.features.columns import FEATURES
from p4world import utc

ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}|0x[0-9a-fA-F]{40}")
ALL = 100_000  # more than the world's observations, so every one is checked


@pytest.fixture(scope="module")
def w(p4) -> dict:
    """The world's outputs, read once for the tests that change them."""
    features = p4.features()
    return {
        "obs": p4.obs(),
        "features": features,
        "full": features.filter(pl.col("version") == "full"),
        "clean": features.filter(pl.col("version") == "clean"),
        "transfers": p4.transfers(),
        "registry": p4.registry(),
        "set_b": p4.set_b(),
        "edges": p4.edges,
    }


def set_where(frame: pl.DataFrame, col: str, cond: pl.Expr, value) -> pl.DataFrame:
    """frame with col replaced by value (an expression or a literal) where cond holds."""
    v = value if isinstance(value, pl.Expr) else pl.lit(value)
    return frame.with_columns(pl.when(cond).then(v).otherwise(pl.col(col)).alias(col))


def obs_id(value: int) -> pl.Expr:
    return pl.col("obs_id") == value


def full_with(w: dict, obs: pl.DataFrame, facts: pl.DataFrame) -> pl.DataFrame:
    """The full-version features of the given observations, computed with the given facts."""
    ids = obs.select("obs_id", "wallet", "t")
    sd = clean.sides(w["transfers"], ids["wallet"].unique().to_list())
    features = build.compute(ids, sd, facts)["features"]
    return features.filter(pl.col("version") == "full")


def observations_of(w: dict, p4, *names: str) -> pl.DataFrame:
    return w["obs"].filter(pl.col("wallet").is_in([p4.a[n] for n in names]))


def test_every_check_passes_on_the_made_up_world(p4):
    r = p4.report
    assert r["failed"] == [] and list(r["checks"]) == [f"L{i}" for i in range(1, 15)]
    c = r["checks"]
    assert c["L1"]["recounted"] == c["L5"]["recomputed"] == c["L8"]["recomputed"] == 200
    assert c["L3"]["replayed"] == 5 and c["L9"]["computed_again_one_at_a_time"] == 20
    assert c["L4"]["comparison_rows_of_wallets_voted_on_later"] > 0
    assert c["L12"]["voted_only_comparison_rows"] > 0
    assert c["L7"]["undated_facts"] == 2 and c["L14"]["test_features_shut_before_the_lock"]
    assert not ADDRESS.search(json.dumps(r))


def test_the_report_is_written_and_read_back(p4, tmp_path):
    path = tmp_path / "p4_leakage.json"
    leakage.write_report(p4.report, path)
    assert leakage.read_report(path) == json.loads(json.dumps(p4.report, default=str))


def test_a_failed_check_is_named_in_the_report(p4, tmp_path):
    out = tmp_path / "features"
    shutil.copytree(p4.out, out)
    obs = pl.read_parquet(out / "observations.parquet")
    set_where(obs, "t", obs_id(0), pl.col("f_at")).write_parquet(out / "observations.parquet")
    r = leakage.run_checks(
        out_dir=out,
        transfers_dir=p4.transfers_dir,
        registry_path=p4.registry_path,
        edges=p4.edges,
        sample=20,
        replays=1,
        lock=p4.lock,
        progress=p4.progress,
    )
    assert {"L1", "L2"} <= set(r["failed"])


def test_l1_activity_after_s_minus_one_hour(w):
    obs, full, tr = w["obs"], w["full"], w["transfers"]
    assert leakage.l1(obs, full, tr, ALL)["passed"]
    late = leakage.l1(set_where(obs, "t", obs_id(0), pl.col("s_at")), full, tr, ALL)
    assert not late["passed"] and late["frozen_moments_after_s_minus_1h"] == 1
    used = leakage.l1(set_where(obs, "last_ts_used", obs_id(3), pl.col("t")), full, tr, ALL)
    assert not used["passed"] and used["observations_using_transfers_at_or_after_t"] == 1
    recount = leakage.l1(obs, full.with_columns(pl.col("n_in_180d") + 1), tr, ALL)
    assert not recount["passed"] and recount["recount_differences"] == obs.height


def test_l2_deposits_after_a_freeze(w):
    obs = w["obs"]
    later = pl.col("f_at") + timedelta(hours=1)
    r = leakage.l2(set_where(obs, "last_ts_used", obs_id(0), later))
    assert not r["passed"] and r["transfers_used_at_or_after_the_freeze"] == 1
    r = leakage.l2(set_where(obs, "t", obs_id(0), pl.col("f_at")))
    assert not r["passed"] and r["moments_at_or_after_the_freeze"] == 1


def test_l3_comparison_wallets_from_outside_the_hash_sample_and_risk_set(w, p4):
    obs, cl, tr, reg = w["obs"], w["clean"], w["transfers"], w["registry"]
    a = obs.filter((pl.col("group") == "set_a") & (pl.col("split") == "learn")).row(0, named=True)
    here = obs_id(a["obs_id"])
    case_wallet = obs.filter(obs_id(a["case_obs_id"]))["wallet"][0]

    def check(o=obs, c=cl, replays=0):
        return leakage.l3(o, c, tr, reg, replays)

    assert check()["passed"]
    assert check(set_where(obs, "wallet", here, p4.a["H0"]))["not_in_the_hash_sample"] == 1
    assert check(set_where(obs, "wallet", here, p4.a["T0"]))["in_another_split_part"] == 1
    assert check(set_where(obs, "wallet", here, case_wallet))["drawn_for_itself"] == 1
    assert check(set_where(obs, "weight", here, None))["without_a_weight"] == 1
    silent = set_where(set_where(cl, "n_in_30d", here, 0), "n_out_30d", here, 0)
    assert check(c=silent)["no_real_transfer_in_the_30_days_before_t"] == 1


def test_l3_a_draw_that_differs_from_one_on_data_cut_at_t(w, p4):
    obs = w["obs"]
    # Put V1, voted on before F7's moment, into F7's Set A: only a replay can tell.
    case = p4.row("F7", "90d")["obs_id"]
    first = obs.filter((pl.col("group") == "set_a") & (pl.col("case_obs_id") == case))
    swapped = set_where(obs, "wallet", obs_id(first.sort("draw")["obs_id"][0]), p4.a["V1"])
    r = leakage.l3(swapped, w["clean"], w["transfers"], w["registry"], ALL)
    assert not r["passed"] and r["replay_differences"] == 1
    assert r["not_in_the_hash_sample"] == r["in_another_split_part"] == 0


def test_l4_never_frozen_judged_today(w, p4):
    # As if F3's vote had come in January 2025, before its Learn rows in March.
    voted = pl.col("wallet") == p4.a["F3"]
    reg = set_where(w["registry"], "first_vote_at", voted, utc(2025, 1, 15))
    r = leakage.l4(w["obs"], reg)
    assert not r["passed"] and r["comparison_rows_at_or_after_a_vote_or_freeze"] > 0


def test_l5_neighbour_labels_from_later_freezes(w, p4):
    # F1 paid F3 months before F3's freeze; A1 paid F5 weeks before F5's.
    some = observations_of(w, p4, "F1", "A1")
    known = build.local_facts(w["edges"])
    assert leakage.l5(some, full_with(w, some, known), w["transfers"], w["edges"], ALL)["passed"]
    always = set_where(known, "frozen_ms", pl.col("frozen_ms").is_not_null(), 0)
    r = leakage.l5(some, full_with(w, some, always), w["transfers"], w["edges"], ALL)
    assert not r["passed"] and r["differences"] > 0


def test_l6_release_or_destruction_flags():
    cols = ["obs_id", "version", *FEATURES]
    assert leakage.l6(cols)["passed"]
    r = leakage.l6([*cols, "release_count_180d"])
    assert not r["passed"] and r["release_or_destruction_columns"] == ["release_count_180d"]
    assert not leakage.l6([c for c in cols if c != "in_usdt_7d"])["passed"]


def test_l7_tags_reaching_the_features(w, monkeypatch):
    original = build.local_facts

    def with_tags(edges: pl.DataFrame) -> pl.DataFrame:
        tagged = (
            edges.filter(pl.col("relation").is_in(list(leakage.TAG_RELATIONS)))
            .select(pl.col("src").str.strip_prefix("wallet:").alias("wallet"))
            .unique()
            .with_columns(
                pl.lit(0, dtype=pl.Int64).alias("frozen_ms"),
                pl.lit(None, dtype=pl.Int64).alias("funded_ms"),
            )
        )
        return pl.concat([original(edges), tagged]).unique("wallet", keep="first")

    monkeypatch.setattr(build, "local_facts", with_tags)
    r = leakage.l7(w["edges"])
    assert not r["passed"] and r["feature_inputs_change_without_undated_list_or_label_facts"]


def test_l7_undated_facts_through_the_as_of_filter(w, monkeypatch):
    monkeypatch.setattr(
        kg, "known_at", lambda known_from, t: known_from.is_null() | (known_from <= t)
    )
    r = leakage.l7(w["edges"])
    assert not r["passed"] and r["undated_facts_through_the_as_of_filter"] == 2


def test_l8_future_graph_edges(w, p4):
    # G paid A3 and F1; it became a shared funder only once F5's freeze was public.
    some = observations_of(w, p4, "F1", "A3")
    known = build.local_facts(w["edges"])
    assert leakage.l8(some, full_with(w, some, known), w["transfers"], w["edges"], ALL)["passed"]
    always = set_where(known, "funded_ms", pl.col("funded_ms").is_not_null(), 0)
    r = leakage.l8(some, full_with(w, some, always), w["transfers"], w["edges"], ALL)
    assert not r["passed"] and r["differences"] > 0


def test_l9_features_scaled_across_observations_or_test_moments_in_learn(w):
    obs, features, tr, edges = w["obs"], w["features"], w["transfers"], w["edges"]
    centred = features.with_columns(pl.col("n_in_180d") - pl.col("n_in_180d").mean())
    r = leakage.l9(obs, centred, tr, edges)
    assert not r["passed"] and r["differences"] > 0
    early = set_where(obs, "t", pl.col("split") == "test", pl.col("t") - timedelta(days=200))
    r = leakage.l9(early, features, tr, edges, n=0)
    assert not r["passed"] and r["test_moments_before_learn_ends"] > 0


def test_l10_address_format_and_helper_columns(w):
    obs, tr = w["obs"], w["transfers"]
    assert leakage.l10(obs, tr)["passed"]
    r = leakage.l10(set_where(obs, "wallet", obs_id(0), "0x" + "ab" * 20), tr)
    assert not r["passed"] and r["observation_wallets_not_in_t_form"] == 1
    wallet = obs["wallet"][0]
    broken = wallet[:-1] + ("A" if wallet[-1] != "A" else "B")
    r = leakage.l10(set_where(obs, "wallet", obs_id(0), broken), tr)
    assert not r["passed"] and r["failed_checksums"] >= 1
    r = leakage.l10(obs, tr.with_columns(pl.lit(1).alias("month")))
    assert not r["passed"] and r["helper_columns_left"] == ["month"]


def test_l11_batches_and_comparison_wallets_in_two_splits(w, p4):
    obs, sb = w["obs"], w["set_b"]
    f2 = p4.row("F2", "1h")["obs_id"]  # F1 and F2 share a batch
    r = leakage.l11(set_where(obs, "split", obs_id(f2), "tune"), sb)
    assert not r["passed"] and r["batches_in_two_splits"] == 1
    a1 = obs.filter((pl.col("group") == "set_a") & (pl.col("wallet") == p4.a["A1"]))
    r = leakage.l11(set_where(obs, "split", obs_id(a1["obs_id"][0]), "test"), sb)
    assert not r["passed"] and r["comparison_wallets_in_two_splits"] == 1
    tune = obs.filter((pl.col("group") == "set_a") & (pl.col("split") == "tune"))["obs_id"][0]
    pair = pl.DataFrame({"case_obs_id": [f2], "obs_id": [tune], "gap_hours": [0.0]})
    r = leakage.l11(obs, pl.concat([sb, pair]))
    assert not r["passed"] and r["set_b_pairs_across_splits"] == 1


def test_l12_voted_only_wallets_after_their_vote(w, p4):
    voted = pl.col("wallet") == p4.a["V1"]
    reg = set_where(w["registry"], "first_vote_at", voted, utc(2024, 11, 1))
    r = leakage.l12(w["obs"], reg)
    assert not r["passed"] and r["voted_only_rows_at_or_after_the_vote"] > 0


def test_l13_a_model_that_cannot_drop_balance_type_features(monkeypatch):
    assert leakage.l13()["passed"]
    monkeypatch.setattr(
        leakage, "feature_columns", lambda balance=True, moment=None: list(FEATURES)
    )
    r = leakage.l13()
    assert not r["passed"] and r["problems"] > 0


def test_l13_a_set_that_keeps_the_totals_that_rebuild_net_flow(monkeypatch):
    r = leakage.l13()
    assert r["totals_that_rebuild_net_flow"] == 8 and r["balance_type_features"] == 5
    original = leakage.feature_columns

    def keeps_totals(balance=True, moment=None):
        cols = original(balance, moment)
        return cols if balance else [*cols, "in_usdt_30d", "out_usdt_30d"]

    monkeypatch.setattr(leakage, "feature_columns", keeps_totals)
    r = leakage.l13()
    assert not r["passed"] and r["problems"] > 0


def test_l14_held_out_data_test_detail_and_the_test_reader(w, p4, monkeypatch, tmp_path):
    obs, tr = w["obs"], w["transfers"]
    lock, progress = tmp_path / "analysis-lock.md", tmp_path / "progress.md"
    progress.write_text("# Progress\n", encoding="utf-8")

    def check(o=obs, t=tr, s=p4.summary):
        return leakage.l14(o, t, s, p4.out, lock, progress)

    assert check()["passed"]
    late = pl.concat([tr, tr.head(1).with_columns(pl.lit(utc(2026, 11, 2)).alias("ts"))])
    r = check(t=late)
    assert not r["passed"] and r["transfers_from_the_held_out_period"] == 1
    r = check(o=set_where(obs, "t", obs_id(0), utc(2026, 11, 2)))
    assert not r["passed"] and r["observations_from_the_held_out_period"] == 1
    detail = json.loads(json.dumps(p4.summary))
    detail["observations"]["test"]["frozen_wallets"] = 1
    assert check(s=detail)["test_detail_in_the_summary"] and not check(s=detail)["passed"]
    with monkeypatch.context() as m:
        m.setattr(build, "read_features", lambda *args, **kwargs: pl.DataFrame())
        r = check()
        assert not r["passed"] and r["test_features_shut_before_the_lock"] is False
    lock.write_text("# Analysis lock\n", encoding="utf-8")
    digest = hashlib.sha256(lock.read_bytes()).hexdigest()
    progress.write_text(f"# Progress\nAnalysis lock SHA-256: {digest}\n", encoding="utf-8")
    r = check()
    assert r["passed"] and r["analysis_lock_recorded"]
