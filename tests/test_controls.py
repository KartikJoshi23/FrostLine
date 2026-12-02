"""P4 moments and comparison sets on made-up data (plan 2.5, 2.6, 2.7)."""

from __future__ import annotations

import hashlib
from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest

from frostline.clean import transfers as clean
from frostline.controls import sets as controls
from frostline.tron import in_hash_sample
from p4world import addr, plain, sampled, transfer_frame, utc

TS = pl.Datetime("us", "UTC")
DAY, HOUR = timedelta(days=1), timedelta(hours=1)
DAY_MS = controls.DAY_MS
NO_STOP = pl.DataFrame(schema={"wallet": pl.String, "stop": TS})


def ms(d) -> int:
    return int(d.timestamp() * 1000)


def stop_frame(rows) -> pl.DataFrame:
    return pl.DataFrame(rows, schema={"wallet": pl.String, "stop": TS}, orient="row")


# --- Moments and the hash sample -----------------------------------------------------------------


def test_eight_moments_nearest_first():
    m = controls.moment_offsets()
    assert [x for x, _ in m] == ["1h", "1d", "3d", "7d", "14d", "30d", "60d", "90d"]
    assert m[0][1] == 3_600_000 and m[-1][1] == 90 * DAY_MS
    assert [controls.moment_hours(x) for x, _ in m] == [1, 24, 72, 168, 336, 720, 1440, 2160]


def test_the_hash_sample_is_the_pulls_and_the_part_and_ring_come_from_other_bytes():
    wallets = [addr(i) for i in range(1, 3001)]
    h = controls.wallet_hashes(wallets)
    assert h["sampled"].to_list() == [in_hash_sample(w) for w in wallets]
    assert h["ring"].dtype == pl.UInt64 and set(h["part"]) == set(controls.MODELLED)
    for w, part, ring in h.select("wallet", "part", "ring").head(50).iter_rows():
        d = hashlib.sha256(w.encode()).digest()
        assert part == controls.MODELLED[int.from_bytes(d[4:8], "big") % 3]
        assert ring == int.from_bytes(d[8:16], "big")


def test_only_later_frozen_wallets_of_learn_tune_and_test_get_moments():
    s = utc(2025, 3, 10, 12)
    registry = pl.DataFrame(
        [
            ("a", "learn", s, s + 2 * HOUR),
            ("b", "voted_only", s, None),
            ("c", "description", utc(2024, 3, 1), utc(2024, 3, 2)),
            ("d", "held_out", utc(2026, 11, 3), utc(2026, 11, 4)),
            ("e", "no_vote", None, s),
        ],
        schema={
            "wallet": pl.String,
            "split": pl.String,
            "first_vote_at": TS,
            "first_freeze_at": TS,
        },
        orient="row",
    ).with_columns(pl.lit(1, dtype=pl.Int64).alias("batch_id"))
    m = controls.frozen_moments(registry)
    assert set(m["wallet"]) == {"a"} and m.height == 8
    assert m.sort("t", descending=True)["t"].to_list() == [
        s - off for off in (HOUR, DAY, 3 * DAY, 7 * DAY, 14 * DAY, 30 * DAY, 60 * DAY, 90 * DAY)
    ]
    stops = dict(controls.stops(registry).iter_rows())
    assert stops == {"a": s, "b": s, "c": utc(2024, 3, 1), "d": utc(2026, 11, 3), "e": s}


# --- The pool ------------------------------------------------------------------------------------


def test_spans_that_overlap_or_touch_are_joined():
    s = pl.DataFrame(
        {"wallet": ["a", "a", "a", "b"], "start": [0, 5, 20, 0], "end": [10, 15, 30, 1]}
    )
    assert controls.merge_spans(s).rows() == [("a", 0, 15), ("a", 20, 30), ("b", 0, 1)]
    touch = pl.DataFrame({"wallet": ["a", "a"], "start": [0, 10], "end": [10, 12]})
    assert controls.merge_spans(touch).rows() == [("a", 0, 12)]


def test_a_real_transfer_puts_a_wallet_in_the_pool_for_the_30_days_after_it():
    w, v, u, hub, p, q, x = plain(7, skip=100)
    t0 = utc(2025, 3, 1)
    rows = [
        (t0, hub, w, 100),  # w: in the pool for t in (t0, t0 + 30 days]
        (t0, p, v, 1),  # v: planted for good, so never in the pool through it
        (t0, q, u, 2),  # u: only once q has sent more than 10 elsewhere
        (t0 + 5 * DAY, q, x, 50),
    ]
    sd = clean.sides(clean.classify(transfer_frame(rows)))
    got = {wallet: (s, e) for wallet, s, e in controls.pool_spans(sd, NO_STOP).iter_rows()}
    assert got[w] == (ms(t0), ms(t0 + 30 * DAY))
    assert v not in got
    assert got[u] == (ms(t0 + 5 * DAY), ms(t0 + 30 * DAY))
    # A wallet voted on or frozen leaves the pool at that moment.
    stopped = controls.pool_spans(sd, stop_frame([(w, t0 + 10 * DAY)]))
    assert dict((a, (s, e)) for a, s, e in stopped.iter_rows())[w] == (
        ms(t0),
        ms(t0 + 10 * DAY) - 1,
    )


def test_the_ring_draw_takes_the_first_pool_members_met_on_the_ring():
    rng = np.random.default_rng(20261202)
    origin = controls.data_start_ms()
    n = 2000
    wallets = [f"w{i:04d}" for i in range(n)]
    ring = pl.DataFrame(
        {"wallet": wallets, "ring": rng.integers(0, 2**64, n, dtype=np.uint64)},
        schema={"wallet": pl.String, "ring": pl.UInt64},
    )
    rows = []
    for w in wallets:
        for _ in range(int(rng.integers(0, 4))):
            start = origin + int(rng.integers(0, 900)) * DAY_MS + int(rng.integers(0, DAY_MS))
            rows.append((w, start, start + int(rng.integers(1, 60)) * DAY_MS))
    spans = controls.merge_spans(
        pl.DataFrame(
            rows, schema={"wallet": pl.String, "start": pl.Int64, "end": pl.Int64}, orient="row"
        )
    )
    pool = controls.Pool(ring, spans, origin)
    place = dict(ring.iter_rows())
    by_wallet: dict[str, list] = {}
    for w, s, e in spans.iter_rows():
        by_wallet.setdefault(w, []).append((s, e))
    for _ in range(40):
        t = origin + int(rng.integers(0, 950)) * DAY_MS + int(rng.integers(0, DAY_MS))
        start = int(rng.integers(0, 2**64, dtype=np.uint64))
        members = [w for w in wallets if any(s < t <= e for s, e in by_wallet.get(w, []))]
        order = sorted(members, key=lambda w: (place[w] < start, place[w]))
        assert [pool.names[i] for i in pool.draw(t, start, 20)] == order[:20]
        assert pool.size(t) == len(members)
        if order:
            left_out = pool.draw(t, start, 20, pool.index[order[0]])
            assert [pool.names[i] for i in left_out] == order[1:21]


def test_set_a_leaves_the_frozen_wallet_out_and_its_weights_add_up_to_the_pool():
    a, b, c, d = sampled("learn", 4)
    hub = plain(1, skip=200)[0]
    rows = [
        (utc(2025, 2, 20), hub, a, 100),
        (utc(2025, 2, 21), hub, b, 100),
        (utc(2025, 2, 22), c, hub, 100),
        (utc(2025, 1, 1), hub, d, 100),  # silent for over 30 days at t
    ]
    sd = clean.sides(clean.classify(transfer_frame(rows)))
    hashes = controls.wallet_hashes([a, b, c, d, hub])
    case = pl.DataFrame(
        {"obs_id": [0], "wallet": [a], "t": [utc(2025, 3, 1)], "split": ["learn"]},
        schema={"obs_id": pl.Int64, "wallet": pl.String, "t": TS, "split": pl.String},
    )
    got = controls.set_a(case, sd, hashes, NO_STOP)
    assert sorted(got["wallet"]) == sorted([b, c])
    assert got["pool_size"].to_list() == [2, 2]
    assert got["weight"].sum() == pytest.approx(200 * 3 * 2)
    got = controls.set_a(case, sd, hashes, stop_frame([(b, utc(2025, 2, 25))]))
    assert got["wallet"].to_list() == [c] and got["weight"].to_list() == [600.0]


# --- History, statuses and Set B -----------------------------------------------------------------


def test_history_counts_real_transfers_so_far_and_the_first_seen_month():
    w, hub, p, q, x = plain(5, skip=400)
    rows = [
        (utc(2024, 3, 5), hub, w, 100),
        (utc(2024, 2, 1), p, w, 1),  # planted for good: never real
        (utc(2024, 1, 10), q, w, 2),  # planted until q sends 50 elsewhere on 1 June
        (utc(2024, 6, 1), q, x, 50),
        (utc(2025, 1, 1), w, hub, 40),
    ]
    sd = clean.sides(clean.classify(transfer_frame(rows)), [w])
    ts = [utc(2024, 3, 1), utc(2024, 4, 1), utc(2024, 7, 1), utc(2025, 2, 1)]
    obs = pl.DataFrame(
        {"obs_id": [0, 1, 2, 3], "wallet": [w] * 4, "t": ts},
        schema={"obs_id": pl.Int64, "wallet": pl.String, "t": TS},
    )
    h = controls.history_at(obs, sd).sort("obs_id")
    assert h["real_so_far"].to_list() == [0, 1, 2, 3]
    assert h["first_seen"].to_list() == [None, "2024-03", "2024-01", "2024-01"]


def test_statuses_go_guard_then_very_busy_then_not_enough_history():
    ws = plain(8, skip=500)
    obs = pl.DataFrame(
        {
            "obs_id": list(range(8)),
            "wallet": ws,
            "t": [utc(2025, 3, 1)] * 8,
            "real_so_far": [50, 50, 50, 2, 10, 3, 50, 50],
        },
        schema={"obs_id": pl.Int64, "wallet": pl.String, "t": TS, "real_so_far": pl.Int64},
    )
    clean_f = pl.DataFrame(
        {
            "obs_id": list(range(8)),
            "n_in_30d": [5000, 1, 3000, 1, 0, 1, 1, 1],
            "n_out_30d": [1, 0, 2001, 1, 0, 0, 0, 0],
            "counterparties_90d": [5, 1001, 5, 2, 2, 1000, 5, 5],
        }
    )
    guarded = pl.DataFrame(
        {
            "wallet": [ws[0], ws[6], ws[7]],
            "month": [date(2025, 1, 1), date(2024, 8, 1), date(2025, 3, 1)],
        }
    )
    got = controls.statuses(obs, clean_f, guarded).sort("obs_id")["status"].to_list()
    assert got == [
        "output_guard",  # the guarded January overlaps the 180 days before t
        "very_busy",  # 1,001 counterparties in 90 days
        "very_busy",  # 5,001 transfers in 30 days
        "not_enough_history",  # 2 real transfers so far
        "not_enough_history",  # none in the 30 days before t
        "scored",  # 3 so far, 1,000 counterparties: on the lines, not over them
        "scored",  # the guarded August 2024 ends before the 180 days
        "scored",  # the guarded March 2025 starts at t
    ]


def test_a_later_frozen_wallet_without_a_real_transfer_before_s_is_not_warnable():
    obs = pl.DataFrame(
        {
            "obs_id": [0, 1, 2, 3],
            "group": ["frozen", "frozen", "frozen", "set_a"],
            "wallet": ["a", "b", "a", "c"],
            "moment": ["1h", "1h", "90d", "1h"],
            "real_so_far": [0, 4, 9, 5],
        }
    )
    assert controls.warnable(obs).rows() == [("a", False), ("b", True)]


def test_set_b_cells_are_four_coarse_bands_measured_at_t():
    clean_f = pl.DataFrame(
        {
            "obs_id": [0, 1, 2, 3],
            "days_since_last": [0.5, 3.0, 10.0, None],
            "n_in_180d": [2, 30, 600, 0],
            "n_out_180d": [3, 30, 600, 0],
            "in_usdt_180d": [10.0, 5_000.0, 2e6, 0.0],
            "out_usdt_180d": [0.0, 6_000.0, 0.0, 0.0],
        }
    )
    history = pl.DataFrame(
        {"obs_id": [0, 1, 2, 3], "first_seen": ["2024-01", "2025-03", None, "2024-05"]}
    )
    got = dict(controls.cells(clean_f, history).iter_rows())
    assert got == {0: "0.0.0.2024-01", 1: "1.1.2.2025-03", 2: None, 3: None}


def test_set_b_takes_the_nearest_unused_set_a_rows_of_the_same_split_and_cell():
    t0 = utc(2025, 3, 1)
    rows = [
        (0, "frozen", "learn", "w1", t0, "scored", "X"),
        (1, "frozen", "learn", "w2", t0 + HOUR, "scored", "X"),
        (2, "frozen", "learn", "w3", t0, "not_enough_history", "X"),
        (10, "set_a", "learn", "u1", t0 - 2 * DAY, "scored", "X"),
        (11, "set_a", "learn", "u2", t0, "scored", "X"),
        (12, "set_a", "learn", "w1", t0 + HOUR, "scored", "X"),  # w1 itself
        (13, "set_a", "learn", "u3", t0 + 3 * HOUR, "scored", "X"),
        (14, "set_a", "learn", "u4", t0 + 6 * DAY, "scored", "X"),
        (15, "set_a", "learn", "u5", t0 + 8 * DAY, "scored", "X"),  # too far
        (16, "set_a", "tune", "u6", t0, "scored", "X"),  # another split
        (17, "set_a", "learn", "u7", t0, "scored", "Y"),  # another cell
        (18, "set_a", "learn", "u8", t0, "very_busy", "X"),  # not scored
    ]
    obs = pl.DataFrame(
        rows,
        schema={
            "obs_id": pl.Int64,
            "group": pl.String,
            "split": pl.String,
            "wallet": pl.String,
            "t": TS,
            "status": pl.String,
            "cell": pl.String,
        },
        orient="row",
    )
    got = controls.match_set_b(obs, per_case=3).rows()
    assert got == [(0, 11, 0.0), (0, 13, 3.0), (0, 10, 48.0), (1, 12, 0.0), (1, 14, 143.0)]


# --- The made-up world ---------------------------------------------------------------------------


def test_each_later_frozen_wallet_of_learn_tune_and_test_has_eight_moments(p4):
    obs = p4.obs()
    frozen = obs.filter(pl.col("group") == "frozen")
    names = ("F1", "F2", "F5", "F7", "F3", "F6", "F4")
    assert set(frozen["wallet"]) == {p4.a[n] for n in names}
    assert set(frozen.group_by("wallet").len()["len"]) == {8}
    assert not {p4.a["D1"], p4.a["H1"]} & set(obs["wallet"])
    f1 = frozen.filter(pl.col("wallet") == p4.a["F1"]).sort("t", descending=True)
    assert f1["moment"].to_list() == ["1h", "1d", "3d", "7d", "14d", "30d", "60d", "90d"]
    assert f1["t"][0] == utc(2025, 3, 10, 11)


def test_set_a_weights_add_up_to_the_estimated_pool(p4):
    a = p4.obs().filter(pl.col("group") == "set_a")
    per = a.group_by("case_obs_id").agg(pl.col("weight").sum(), pl.col("pool_size").first())
    assert np.allclose(per["weight"].to_numpy(), 600 * per["pool_size"].to_numpy())


def test_a_voted_only_wallet_serves_before_its_vote_and_never_after(p4):
    p4.row("V1", "90d", "set_a", "F1")
    p4.row("V1", "60d", "set_a", "F1")
    a = p4.obs().filter((pl.col("group") == "set_a") & (pl.col("wallet") == p4.a["V1"]))
    assert a["t"].max() < utc(2025, 2, 1)


def test_a_wallet_frozen_without_a_vote_leaves_the_pool_at_its_freeze(p4):
    p4.row("N1", "60d", "set_a", "F7")
    a = p4.obs().filter((pl.col("group") == "set_a") & (pl.col("wallet") == p4.a["N1"]))
    assert a["t"].max() < utc(2025, 5, 1)


def test_a_wallet_voted_on_later_may_serve_before_its_vote(p4):
    row = p4.row("F3", "1h", "set_a", "F1")
    assert row["split"] == "learn" and row["t"] < utc(2025, 11, 5, 8)
    assert p4.summary["observations"]["learn"]["set_a_wallets_voted_on_later"] == 3


def test_a_frozen_wallet_in_the_sample_is_left_out_of_its_own_draw(p4):
    case = p4.row("F4", "1h")
    a = p4.obs().filter((pl.col("group") == "set_a") & (pl.col("case_obs_id") == case["obs_id"]))
    assert p4.a["F4"] not in set(a["wallet"])
    assert set(a["wallet"]) == {p4.a[f"E{i}"] for i in range(6)}
    assert set(a["pool_size"]) == {6} and set(a["weight"]) == {600.0}


def test_statuses_and_coverage_in_the_world(p4):
    assert p4.row("A2", "1h", "set_a", "F1")["status"] == "output_guard"
    assert p4.row("A2", "90d", "set_a", "F1")["status"] == "scored"
    assert p4.row("ABUSY", "14d", "set_a", "F1")["status"] == "very_busy"
    assert p4.row("ABUSY", "90d", "set_a", "F1")["status"] == "scored"
    assert p4.row("ATHIN", "7d", "set_a", "F1")["status"] == "not_enough_history"
    obs = p4.obs().filter(pl.col("group") == "frozen")
    for name in ("F2", "F6"):
        rows = obs.filter(pl.col("wallet") == p4.a[name])
        assert set(rows["status"]) == {"not_enough_history"} and set(rows["warnable"]) == {False}
    f1 = p4.row("F1", "1h")
    assert f1["warnable"] and f1["status"] == "scored" and f1["first_seen"] == "2024-02"
    assert p4.summary["observations"]["learn"]["frozen_wallets_not_warnable"] == 1


def test_moments_cut_by_the_left_edge_are_marked(p4):
    assert p4.row("F5", "90d")["left_cut"] and p4.row("F5", "60d")["left_cut"]
    assert not p4.row("F5", "30d")["left_cut"] and not p4.row("F5", "1h")["left_cut"]
    assert p4.row("F5", "90d")["history_days"] == pytest.approx(137 + 10 / 24)


def test_set_b_in_the_world_follows_its_rules(p4):
    obs = p4.obs()
    sb = p4.set_b()
    case = obs.select(
        pl.col("obs_id").alias("case_obs_id"),
        *[
            pl.col(c).alias(f"case_{c}")
            for c in ("group", "split", "cell", "t", "status", "wallet")
        ],
    )
    j = sb.join(case, on="case_obs_id").join(
        obs.select("obs_id", "group", "split", "cell", "t", "status", "wallet"), on="obs_id"
    )
    assert j.height == sb.height > 0
    assert {"learn", "tune"} <= set(j["split"])
    assert set(j["case_group"]) == {"frozen"} and set(j["group"]) == {"set_a"}
    assert (j["case_split"] == j["split"]).all() and (j["case_cell"] == j["cell"]).all()
    assert set(j["case_status"]) == set(j["status"]) == {"scored"}
    assert (j["case_wallet"] != j["wallet"]).all()
    gap = (j["t"] - j["case_t"]).dt.total_milliseconds().abs().to_numpy() / 3_600_000
    assert (gap <= 7 * 24).all() and np.allclose(gap, j["gap_hours"].to_numpy())
    assert sb["obs_id"].n_unique() == sb.height
    assert sb.group_by("case_obs_id").len()["len"].max() <= 5
