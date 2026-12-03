"""P5: the calendar replay, the four checks and the verdict, RQ1 and the waterfall (plan 6.1, 6.7,
RQ1, RQ2), on made-up data. No address here is a real wallet."""

from __future__ import annotations

import json
from datetime import timedelta

import numpy as np
import polars as pl
import pytest

from frostline.clean import transfers as clean
from frostline.evaluate import checks, replay, rq1, waterfall
from p4world import plain, transfer_frame, utc

TS = pl.Datetime("us", "UTC")
DAY = timedelta(days=1)
DAYS = replay.split_days("tune")


def registry_of(rows: list[tuple]) -> pl.DataFrame:
    return pl.DataFrame(
        rows,
        schema={
            "wallet": pl.String,
            "first_vote_at": TS,
            "first_freeze_at": TS,
            "batch_id": pl.Int64,
        },
        orient="row",
    )


def rows_of(items: list[tuple]) -> pl.DataFrame:
    """wallet, t, weight, in_registry, status, score."""
    return pl.DataFrame(
        items,
        schema={
            "wallet": pl.String,
            "t": TS,
            "weight": pl.Float64,
            "in_registry": pl.Boolean,
            "status": pl.String,
            "score": pl.Float64,
        },
        orient="row",
    )


# --- The calendar replay -------------------------------------------------------------------------


def test_the_tune_days():
    assert len(DAYS) == 92 and DAYS[0] == utc(2025, 10, 1) and DAYS[-1] == utc(2025, 12, 31)


def test_each_active_wallet_is_on_the_grid_each_day_until_its_vote():
    w1, w2, hub = plain(3, skip=900)
    tr = clean.classify(
        transfer_frame([(utc(2025, 10, 1, 12), hub, w1, 100), (utc(2025, 10, 5, 12), hub, w2, 100)])
    )
    registry = registry_of([(w2, utc(2025, 10, 10), None, 1)])
    g = replay.grid(DAYS, clean.sides(tr, [w1, w2]), registry)
    days_of = {w: g.filter(pl.col("wallet") == w)["t"].to_list() for w in (w1, w2)}
    # Active for t in (the transfer, 30 days after it]; never at or after the vote.
    assert days_of[w1] == [utc(2025, 10, 2) + i * DAY for i in range(30)]
    assert days_of[w2] == [utc(2025, 10, 6) + i * DAY for i in range(4)]


def test_a_wallet_is_listed_again_only_after_30_days():
    a = plain(1, skip=910)[0]
    rows = rows_of([(a, DAYS[i], 1.0, True, "scored", 0.9) for i in range(70)])
    warned = replay.warn(rows, "score", 0.5)["t"].to_list()
    assert warned == [DAYS[0], DAYS[31], DAYS[62]]
    assert replay.warn(rows, "score", 0.95).is_empty()


def test_the_line_gives_at_most_the_budget_of_warnings_a_month():
    wallets = plain(40, skip=920)
    rng = np.random.default_rng(5)
    rows = rows_of(
        [
            (w, d, 600.0 if i % 2 else 1.0, i % 2 == 0, "scored", float(rng.random()))
            for i, w in enumerate(wallets)
            for d in DAYS
        ]
    )
    line = replay.line_for(rows, "score", DAYS, 2000)
    assert replay.per_month(replay.warn(rows, "score", line), DAYS) <= 2000
    below = rows["score"].filter(rows["score"] < line).max()
    assert replay.per_month(replay.warn(rows, "score", below), DAYS) > 2000


def test_warnings_and_votes_are_judged_by_the_rules_of_rq2():
    v1, v2, v3, v4, v5, x, r = plain(7, skip=960)
    registry = registry_of(
        [
            (v1, utc(2025, 11, 20), None, 1),
            (v2, utc(2025, 11, 25), None, 1),
            (v3, utc(2025, 12, 10), None, 2),
            (v4, utc(2025, 12, 15), None, 3),
            (v5, utc(2025, 12, 20), None, 4),
            (r, None, None, None),
        ]
    )
    warnings = pl.DataFrame(
        [
            (v1, utc(2025, 11, 5), 1.0, True),  # 15 days before its vote: right and early
            (v2, utc(2025, 11, 22), 1.0, True),  # 3 days before: right, caught, not early
            (x, utc(2025, 11, 1), 600.0, False),  # a comparison wallet: wrong
            (r, utc(2025, 10, 10), 1.0, True),  # never voted on: wrong
            (r, utc(2025, 12, 15), 1.0, True),  # its 30 days end after the split: not judged
        ],
        schema={"wallet": pl.String, "t": TS, "weight": pl.Float64, "in_registry": pl.Boolean},
        orient="row",
    )
    rows = rows_of(
        [
            (v3, utc(2025, 12, 1), 1.0, True, "scored", 0.1),
            (v4, utc(2025, 12, 1), 1.0, True, "not_enough_history", None),
        ]
    )
    j = replay.judge(warnings, rows, registry, DAYS)
    assert (j["warnings_judged"], j["right"], j["wrong"]) == (4, 2.0, 601.0)
    assert (j["votes"], j["caught"], j["caught_early"]) == (5, 2, 1)
    assert (j["missed_scored"], j["missed_set_aside"], j["missed_not_active"]) == (1, 1, 1)
    leads = replay.vote_outcomes(warnings, rows, registry, DAYS)
    assert dict(leads.select("wallet", "lead_days").drop_nulls().iter_rows()) == {v1: 15.0, v2: 3.0}


def test_the_honest_count_per_1000_warnings_with_batch_bands():
    v1, v2, v3, x, r = plain(5, skip=1000)
    registry = registry_of(
        [
            (v1, utc(2025, 11, 20), None, 1),
            (v2, utc(2025, 11, 25), None, 1),  # the same freeze batch as v1
            (v3, utc(2025, 12, 8), None, 2),
            (r, None, None, None),
        ]
    )
    warnings = pl.DataFrame(
        [
            (v1, utc(2025, 11, 5), 1.0, True),  # 15 days before its vote: right and early
            (v2, utc(2025, 11, 22), 1.0, True),  # 3 days before: right, not early
            (v3, utc(2025, 12, 1), 1.0, True),  # 7 days before: right and early
            (x, utc(2025, 11, 1), 600.0, False),  # a comparison wallet: wrong
            (r, utc(2025, 10, 10), 1.0, True),  # never voted on: wrong
        ],
        schema={"wallet": pl.String, "t": TS, "weight": pl.Float64, "in_registry": pl.Boolean},
        orient="row",
    )
    judged = replay.judged_warnings(warnings, registry, DAYS)
    got = replay.honest_count(judged, registry, n=200)
    assert got["warnings_judged"] == 5 and got["units"] == 4  # v1 and v2 move together
    total = 3 + 601
    assert got["right"]["value"] == pytest.approx(1000 * 3 / total, abs=1e-6)
    assert got["early"]["value"] == pytest.approx(1000 * 2 / total, abs=1e-6)
    assert got["wrong"]["value"] == pytest.approx(1000 * 601 / total, abs=1e-6)
    for name in ("right", "early", "wrong"):
        assert got[name]["low"] <= got[name]["value"] <= got[name]["high"]
    assert replay.honest_count(judged.clear(), registry) == {
        "warnings_judged": 0,
        "right": None,
        "early": None,
        "wrong": None,
    }


def test_the_time_machine_gives_scores_by_day_before_the_vote_and_no_wallet():
    f, c = plain(2, skip=1040)
    s = utc(2025, 12, 20, 15)  # the vote, in the afternoon
    rows = rows_of(
        [
            (f, utc(2025, 12, 20), 1.0, True, "scored", 0.91),  # 00:00 on the vote's day: d = 0
            (f, utc(2025, 12, 18), 1.0, True, "scored", 0.5),  # d = 2
            (f, utc(2025, 12, 17), 1.0, True, "not_enough_history", None),  # d = 3, set aside
            (c, utc(2025, 12, 19), 600.0, False, "scored", 0.123456),  # its comparison wallet
        ]
    )
    shown = pl.DataFrame(
        {"wallet": [f, c], "s_at": [s, s], "later": [True, False]},
        schema={"wallet": pl.String, "s_at": TS, "later": pl.Boolean},
    )
    got = replay.time_machine(rows, "score", shown, line=0.9, back=3)
    assert (got["line"], got["days"]) == (0.9, 3)
    assert (got["frozen_wallets"], got["comparison_wallets"]) == (1, 1)
    paths = {p["later"]: p["path"] for p in got["points"]}
    assert paths[True] == [0.91, None, 0.5, None]
    assert paths[False] == [None, 0.1235, None, None]  # rounded to four digits
    assert sorted(p["id"] for p in got["points"]) == ["p0", "p1"]
    assert all(0 <= p["x"] <= 1 for p in got["points"])
    assert f not in json.dumps(got) and c not in json.dumps(got)


def test_the_screen_keeps_each_days_highest_wallets_up_to_the_cap():
    a, b, c, v = plain(4, skip=980)
    day = DAYS[40]
    rows = rows_of(
        [(a, day, 600.0, False, "scored", 0.1), (b, day, 600.0, False, "scored", 0.1)]
        + [(c, day, 1.0, True, "scored", 0.1), (v, day, 1.0, True, "scored", 0.9)]
    ).with_columns(
        pl.Series("transfers_7d", [50, 40, 30, 1]),
        pl.Series("usdt_7d", [1.0, 2.0, 3.0, 4.0]),
        pl.Series("counterparties_7d", [1, 1, 1, 1]),
        pl.Series("largest_7d", [1.0, 1.0, 1.0, 1.0]),
    )
    registry = registry_of([(v, day + 5 * DAY, None, 1), (c, None, None, None)])
    warnings = replay.warn(rows, "score", 0.5)
    got = replay.screen(rows, warnings, registry, cap=1201)
    # By transfer count, a and b (1,200 places) come first and c takes the last place; v is lost.
    assert got["transfers_7d"] == {"warnings_kept": 0, "right_kept": 0, "warnings": 1, "right": 1}
    # By USDT, v comes first.
    assert got["usdt_7d"]["right_kept"] == 1
    assert replay.best_screen(got) == "usdt_7d"


# --- The four checks and the verdict ------------------------------------------------------------


def matched(n_sets: int = 40, members: int = 5, shift: float = 2.0, seed: int = 1):
    rng = np.random.default_rng(seed)
    rows = []
    for k in range(n_sets):
        rows.append((k, k, 0, f"batch {k // 2}", 1, rng.normal(shift)))
        rows += [
            (1000 + k * 10 + j, k, j + 1, f"wallet {k}-{j}", 0, rng.normal())
            for j in range(members)
        ]
    frame = pl.DataFrame(
        rows,
        schema={
            "obs_id": pl.Int64,
            "set_id": pl.Int64,
            "position": pl.Int32,
            "unit_key": pl.String,
            "label": pl.Int8,
            "x": pl.Float64,
        },
        orient="row",
    )
    return frame.with_columns(pl.col("unit_key").rank("dense").cast(pl.Int64).sub(1).alias("unit"))


def test_matched_sets_put_each_later_frozen_row_with_its_set_b_rows():
    table = pl.DataFrame(
        {
            "obs_id": [1, 2, 10, 11, 12, 13],
            "label": [1, 1, 0, 0, 0, 0],
            "moment": ["7d", "1h", "7d", "7d", "7d", "1h"],
            "unit": [0, 0, 1, 2, 3, 4],
        }
    )
    set_b = pl.DataFrame(
        {"case_obs_id": [1, 1, 2], "obs_id": [11, 10, 13], "gap_hours": [0.0, 1, 2]}
    )
    sets = checks.matched_sets(table, set_b, "7d")
    assert sets.select("obs_id", "set_id", "position", "label").rows() == [
        (1, 1, 0, 1),
        (10, 1, 1, 0),
        (11, 1, 2, 0),
    ]


def test_check_1_needs_a_real_paired_difference_and_a_small_shuffle_p():
    sets = matched()
    signal = sets["x"].to_numpy()
    noise = np.random.default_rng(9).normal(size=sets.height)
    got = checks.real(sets, signal, noise, n=200, permutations=200)
    assert got["passed"] and got["difference"]["low"] > 0 and got["p_shuffle"] < 0.01
    same = checks.real(sets, signal, signal, n=200, permutations=200)
    assert not same["passed"] and same["difference"]["value"] == 0


def test_check_2_compares_early_catches_at_the_same_workload():
    wallets = plain(30, skip=1000)

    def outcomes(early_from: int) -> pl.DataFrame:
        return pl.DataFrame(
            {
                "wallet": wallets,
                "batch_id": list(range(30)),
                "early": [i >= early_from for i in range(30)],
            }
        )

    better = checks.better(
        {"model": outcomes(5), "checklist": outcomes(25), "single_number": outcomes(20)}, n=300
    )
    assert better["passed"] and better["checklist"]["early_model"] == 25
    tie = checks.better(
        {"model": outcomes(5), "checklist": outcomes(5), "single_number": outcomes(25)}, n=300
    )
    assert not tie["passed"] and not tie["checklist"]["passed"] and tie["single_number"]["passed"]


def test_check_3_is_net_benefit_at_four_percent():
    wallets = plain(120, skip=1100)
    registry = pl.DataFrame({"wallet": wallets, "batch_id": list(range(120))})

    def judged(right: int, wrong: int) -> pl.DataFrame:
        return pl.DataFrame(
            {
                "wallet": wallets[: right + wrong],
                "weight": [1.0] * (right + wrong),
                "right": [True] * right + [False] * wrong,
            }
        )

    assert checks.useful(judged(20, 100), registry, 10_000, n=300)["passed"]  # 17% right
    failed = checks.useful(judged(2, 100), registry, 10_000, n=300)  # 2% right
    assert not failed["passed"] and set(failed["by_threshold"]) == {
        str(t) for t in checks.THRESHOLDS
    }


def test_check_4_and_the_verdict_table():
    ok = {"real": {"passed": True}, "better": {"passed": True}}
    bad = {"real": {"passed": True}, "better": {"passed": False}}
    strong = checks.strong({"clean_version": ok}, {"Q1": ok, "Q2": ok, "Q3": ok, "Q4": bad})
    assert strong["passed"]
    weak = checks.strong({"clean_version": bad}, {"Q1": ok, "Q2": bad, "Q3": ok, "Q4": bad})
    assert weak["failed"] == ["clean_version", "three of four Test quarters"]
    every = {m: True for m in ("1h", "1d", "3d", "7d", "14d", "30d", "60d", "90d")}
    none = dict.fromkeys(every, False)
    assert checks.verdict(none, True, True, strong)["verdict"] == checks.VERDICTS[0]
    near = none | {"1h": True, "1d": True}
    assert checks.verdict(near, True, True, strong)["verdict"] == checks.VERDICTS[1]
    assert checks.verdict(every, False, True, strong)["verdict"] == checks.VERDICTS[2]
    assert checks.verdict(every, True, False, strong)["verdict"] == checks.VERDICTS[3]
    promising = checks.verdict(every, True, True, weak)
    assert promising["verdict"] == checks.VERDICTS[4] and promising["failed"] == weak["failed"]
    assert checks.verdict(every, True, True, strong)["verdict"] == "Useful early warning."
    far = none | {"30d": True}
    assert checks.verdict(far, True, True, strong)["verdict"] is None


# --- RQ1 -----------------------------------------------------------------------------------------


def test_benjamini_hochberg():
    q = rq1.benjamini_hochberg(np.array([0.01, 0.04, 0.03, 0.2]))
    assert q == pytest.approx([0.04, 0.04 * 4 / 3, 0.04 * 4 / 3, 0.2])


def test_standardised_differences_against_set_b():
    sets = matched(n_sets=60, shift=1.5).with_columns(
        pl.Series("noise", np.random.default_rng(3).normal(size=60 * 6))
    )
    out = {r["feature"]: r for r in rq1.differences(sets, ["x", "noise"], n=300)}
    assert out["x"]["passes_fdr"] and out["x"]["low"] > 0.5 and abs(out["x"]["value"] - 1.5) < 0.5
    assert not out["noise"]["passes_fdr"] and out["noise"]["low"] < 0 < out["noise"]["high"]


# --- The waterfall -------------------------------------------------------------------------------


def test_the_benchmarks_features_rebuilt_from_our_transfers():
    w, a, b, p = plain(4, skip=1200)
    tr = clean.classify(
        transfer_frame(
            [
                (utc(2025, 1, 1), a, w, 100),
                (utc(2025, 1, 3), w, b, 50),
                (utc(2025, 1, 2), p, w, 2),  # planted: p never sends more than 10
                (utc(2025, 1, 4), a, w, 0.005),  # dust, also planted (under 10 USDT)
                (utc(2025, 1, 9), a, w, 500),  # after the cut
            ]
        )
    )
    sd = clean.sides(tr, [w])
    cuts = pl.DataFrame(
        {"key": [0], "wallet": [w], "cut": [utc(2025, 1, 5)]},
        schema={"key": pl.UInt32, "wallet": pl.String, "cut": TS},
    )
    dust = waterfall.zenodo_features(sd, cuts, "dust").row(0, named=True)
    assert (dust["n_tx"], dust["n_in"], dust["n_out"], dust["dust_in"], dust["n_in_all"]) == (
        3,
        2,
        1,
        1,
        3,
    )
    assert dust["max_tx"] == 100 and dust["median_tx"] == 50
    assert dust["round_frac"] == pytest.approx(1 / 3) and dust["dust_in_frac"] == pytest.approx(
        1 / 3
    )
    assert dust["active_days"] == pytest.approx(2.0) and dust["tx_per_day"] == pytest.approx(1.5)
    cleaned = waterfall.zenodo_features(sd, cuts, "clean").row(0, named=True)
    # The clean rule leaves out p's 2 USDT, which is planted, but keeps a's 0.005 USDT: a had sent
    # 100 USDT before, so its small transfer is not planted (plan 2.4), dust or not.
    assert (cleaned["n_tx"], cleaned["n_in"], cleaned["std_tx"]) == (
        3,
        2,
        pytest.approx(np.std([100, 50, 0.005], ddof=1)),
    )


def test_the_waterfall_waits_for_the_lock(tmp_path):
    empty = pl.DataFrame()
    with pytest.raises(PermissionError):
        waterfall.run(empty, empty, empty, {}, {}, tmp_path / "lock.md", tmp_path / "progress.md")
