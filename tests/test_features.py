"""P4 features at t on made-up data (plan 3.1, 3.2, 3.7; 2.6, L13 and L14)."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime

import polars as pl
import pytest
from polars.testing import assert_frame_equal

from frostline import kg
from frostline.clean import transfers as clean
from frostline.features import build
from frostline.features.columns import FEATURES, GROUPS, feature_columns
from p4world import plain, transfer_frame, utc

TS = pl.Datetime("us", "UTC")
T = utc(2025, 6, 1)
W, A, B, C, D, E, P, FZ, FY = plain(9, skip=600)
NO_FACTS = pl.DataFrame(schema=kg.EDGE_SCHEMA)
ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}|0x[0-9a-fA-F]{40}")


def hours(a: datetime, b: datetime) -> float:
    return (b - a).total_seconds() / 3600


def days_before_t(a: datetime) -> float:
    return (T - a).total_seconds() / 86400


def one(wallet: str, t: datetime) -> pl.DataFrame:
    return pl.DataFrame(
        {"obs_id": [7], "wallet": [wallet], "t": [t]},
        schema={"obs_id": pl.Int64, "wallet": pl.String, "t": TS},
    )


def facts(rows) -> pl.DataFrame:
    return build.local_facts(
        pl.DataFrame(
            [
                {"src": s, "dst": d, "relation": r, "known_from": k, "source": "made up"}
                for s, d, r, k in rows
            ],
            schema=kg.EDGE_SCHEMA,
        )
    )


def tiny() -> dict[str, pl.DataFrame]:
    """One wallet W observed at T, with every kind of transfer the features must handle."""
    tr = transfer_frame(
        [
            (utc(2025, 5, 1, 10), A, W, 100),
            (utc(2025, 5, 2, 10), W, B, 60),
            (utc(2025, 5, 2, 10, 30), W, C, 30),
            (utc(2025, 5, 28, 9), B, W, 250),
            (utc(2025, 5, 28, 9, 20), P, W, 2),  # planted: P never sends more than 10
            (utc(2025, 5, 30, 12), W, A, 200),
            (utc(2025, 1, 15, 8), D, W, 50),
            (utc(2025, 6, 1), E, W, 70),  # at t: not used
            (utc(2025, 6, 2), W, A, 10),  # after t: not used
        ]
    )
    known = facts(
        [
            ("issuer:tether", f"wallet:{C}", "froze", utc(2025, 5, 20)),  # public before t
            ("issuer:tether", f"wallet:{B}", "froze", utc(2025, 7, 1)),  # public only after t
            ("issuer:tether", f"wallet:{FZ}", "froze", utc(2025, 4, 1)),
            ("issuer:tether", f"wallet:{FY}", "froze", utc(2025, 8, 1)),
            (f"wallet:{A}", f"wallet:{FZ}", "paid", utc(2025, 3, 1)),  # A: a shared funder by t
            (f"wallet:{D}", f"wallet:{FY}", "paid", utc(2025, 2, 1)),  # D: only after t
            (f"wallet:{P}", f"wallet:{FZ}", "paid_by_stranger", utc(2025, 3, 1)),
            (f"wallet:{W}", "list:OFAC", "listed_on", None),
        ]
    )
    return build.compute(one(W, T), clean.sides(clean.classify(tr), [W]), known)


def values(got: dict[str, pl.DataFrame], version: str) -> dict:
    f = got["features"].filter(pl.col("version") == version)
    assert f.height == 1
    return f.row(0, named=True)


# --- The feature list ----------------------------------------------------------------------------


def test_the_feature_list_is_written_in_one_place():
    assert len(FEATURES) == 87
    assert {f.group for f in FEATURES.values()} == set(GROUPS)
    assert {f.writer for f in FEATURES.values()} == {"owner", "stranger", "mixed"}
    assert {f.balance for f in FEATURES.values()} == {None, "balance", "rebuilds", "pass_through"}
    assert all(f.text for f in FEATURES.values())


def test_every_model_can_be_built_with_and_without_balance_type_features():
    assert feature_columns(True, "1h") == list(FEATURES)
    near, early = feature_columns(False, "1h"), feature_columns(False, "7d")
    for gone in ("net_flow_usdt_7d", "net_flow_usdt_180d", "pass_through_180d", "pass_through_30d"):
        assert gone not in near
    assert "pass_through_30d" in early and "pass_through_7d" in early
    assert "pass_through_180d" not in early and "net_flow_usdt_30d" not in early
    assert feature_columns(False, "3d") == near == feature_columns(False)
    # The inflow and outflow totals give net flow together, so neither is in the second set
    # (decided on 2 December 2026); the rest of the size group stays.
    for w in (7, 30, 90, 180):
        for gone in (f"in_usdt_{w}d", f"out_usdt_{w}d"):
            assert gone not in near and gone not in early
    assert "median_usdt_30d" in near and "max_usdt_30d" in early
    assert (len(FEATURES) - len(near), len(FEATURES) - len(early)) == (16, 13)


# --- Values worked out by hand -------------------------------------------------------------------


def test_the_full_version_by_hand():
    f = values(tiny(), "full")
    # 180 days: every transfer before t.
    assert (f["n_in_180d"], f["n_out_180d"]) == (4, 3)
    assert f["in_usdt_180d"] == pytest.approx(402) and f["out_usdt_180d"] == pytest.approx(290)
    assert f["median_usdt_180d"] == pytest.approx(60) and f["max_usdt_180d"] == pytest.approx(250)
    assert f["per_day_180d"] == pytest.approx(7 / 180)
    assert (f["active_days_180d"], f["max_per_hour_180d"]) == (5, 2)
    assert f["dwell_median_hours_180d"] == pytest.approx(24.5)
    assert f["pass_through_180d"] == pytest.approx(290 / 402)
    assert f["net_flow_usdt_180d"] == pytest.approx(112)
    assert (f["senders_180d"], f["receivers_180d"], f["counterparties_180d"]) == (4, 3, 5)
    assert f["top_share_180d"] == pytest.approx(310 / 692)  # B: 60 out and 250 in
    assert f["round_share_180d"] == pytest.approx(2 / 7)  # 100 and 200
    assert f["frozen_cp_share_180d"] == pytest.approx(1 / 5)  # C; B's freeze came after t
    assert f["reciprocity_180d"] == pytest.approx(2 / 5)  # A and B, both ways
    assert f["shared_funder_share_180d"] == pytest.approx(1 / 4)  # A; D's payee froze after t
    # 30 days, from 2 May 00:00.
    assert (f["n_in_30d"], f["n_out_30d"]) == (2, 3)
    assert f["median_usdt_30d"] == pytest.approx(60)
    assert f["new_share_30d"] == pytest.approx(3 / 4)  # B, C and P; A was seen on 1 May
    assert f["reciprocity_30d"] == pytest.approx(1 / 4)
    assert f["top_share_30d"] == pytest.approx(310 / 542)
    assert f["round_share_30d"] == pytest.approx(1 / 5)
    assert f["frozen_cp_share_30d"] == pytest.approx(1 / 4)
    assert f["shared_funder_share_30d"] == 0
    assert (f["active_days_30d"], f["max_per_hour_30d"]) == (3, 2)
    assert f["dwell_median_hours_30d"] == pytest.approx(24.5)
    # 7 days, from 25 May.
    assert (f["n_in_7d"], f["n_out_7d"]) == (2, 1)
    assert f["median_usdt_7d"] == pytest.approx(200)
    assert f["new_share_7d"] == pytest.approx(1 / 3)  # P
    assert f["dwell_median_hours_7d"] == pytest.approx(
        hours(utc(2025, 5, 28, 9, 20), utc(2025, 5, 30, 12))
    )
    assert (f["max_per_hour_7d"], f["reciprocity_7d"]) == (2, 0)
    # 90 days.
    assert f["new_share_90d"] == pytest.approx(1.0)
    assert f["shared_funder_share_90d"] == pytest.approx(1 / 3)
    # Life cycle.
    assert f["days_since_first"] == pytest.approx(days_before_t(utc(2025, 1, 15, 8)))
    assert f["days_since_last"] == pytest.approx(1.5)
    assert f["longest_silence_days"] == pytest.approx(
        days_before_t(utc(2025, 1, 15, 8)) - days_before_t(utc(2025, 5, 1, 10))
    )
    assert f["activation_ratio"] == pytest.approx((3 / 7) / (7 / 180))


def test_the_clean_version_leaves_out_the_planted_transfer():
    got = tiny()
    c = values(got, "clean")
    assert (c["n_in_180d"], c["n_in_7d"]) == (3, 1)
    assert c["in_usdt_180d"] == pytest.approx(400)
    assert c["median_usdt_180d"] == pytest.approx(80)
    assert (c["senders_180d"], c["counterparties_180d"]) == (3, 4)
    assert c["shared_funder_share_180d"] == pytest.approx(1 / 3)
    assert c["frozen_cp_share_180d"] == pytest.approx(1 / 4)
    assert c["top_share_180d"] == pytest.approx(310 / 690)
    assert c["dwell_median_hours_7d"] == pytest.approx(
        hours(utc(2025, 5, 28, 9), utc(2025, 5, 30, 12))
    )
    assert (c["max_per_hour_7d"], c["new_share_7d"]) == (1, 0)
    d = got["diagnostics"].row(0, named=True)
    assert (d["planted_in_7d"], d["planted_in_180d"], d["lookalike_in_180d"]) == (1, 1, 0)
    assert got["audit"].row(0) == (7, int(utc(2025, 5, 30, 12).timestamp() * 1000), 7)


def test_rates_near_the_data_start_divide_by_the_days_that_exist():
    w, h = plain(2, skip=700)
    tr = transfer_frame([(utc(2024, 1, 5), h, w, 100), (utc(2024, 1, 15), w, h, 50)])
    sd = clean.sides(clean.classify(tr), [w])
    f = values(build.compute(one(w, utc(2024, 1, 21)), sd, build.local_facts(NO_FACTS)), "full")
    assert f["per_day_180d"] == pytest.approx(2 / 20) and f["per_day_30d"] == pytest.approx(2 / 20)
    assert f["per_day_7d"] == pytest.approx(1 / 7)
    assert f["activation_ratio"] == pytest.approx((1 / 7) / (2 / 20))


def test_a_wallet_without_transfers_before_t_has_zero_counts_and_no_averages():
    w, h = plain(2, skip=710)
    sd = clean.sides(clean.classify(transfer_frame([(utc(2025, 2, 1), w, h, 50)])), [w])
    f = values(build.compute(one(w, utc(2025, 1, 1)), sd, build.local_facts(NO_FACTS)), "full")
    assert (f["n_in_180d"], f["counterparties_30d"], f["per_day_7d"]) == (0, 0, 0)
    assert f["median_usdt_180d"] is None and f["days_since_last"] is None
    assert f["activation_ratio"] is None and f["frozen_cp_share_180d"] is None


# --- The made-up world ---------------------------------------------------------------------------


def test_feature_tables_hold_both_versions_and_only_feature_columns(p4):
    f = p4.features()
    assert f.columns == ["obs_id", "version", *FEATURES]
    assert f.height == 2 * p4.obs().height
    assert set(f.group_by("obs_id").len()["len"]) == {2}


def test_no_feature_uses_a_transfer_at_or_after_t(p4):
    obs = p4.obs()
    assert obs.filter(pl.col("last_ts_used") >= pl.col("t")).is_empty()
    assert p4.row("F1", "1h")["last_ts_used"] == utc(2025, 3, 10, 8)


def test_planted_transfers_count_in_full_and_not_in_clean(p4):
    # Q's 5 USDT to F1 on 5 January counts as planted until Q sent 50 elsewhere on 20 February.
    at60 = p4.row("F1", "60d")["obs_id"]
    assert p4.feature(at60, "n_in_7d", "full") - p4.feature(at60, "n_in_7d", "clean") == 1
    # By 14 days before S it is real; L's 0.5 USDT of 1 February still counts as planted.
    at14 = p4.row("F1", "14d")["obs_id"]
    assert p4.feature(at14, "n_in_90d", "full") - p4.feature(at14, "n_in_90d", "clean") == 1
    d = p4.diagnostics().filter(pl.col("obs_id") == at14).row(0, named=True)
    assert (d["planted_in_90d"], d["lookalike_in_90d"]) == (1, 1)
    assert (d["zero_in_30d"], d["zero_out_30d"]) == (1, 1)


def test_a_neighbour_counts_as_frozen_only_once_its_freeze_was_public(p4):
    # A1 paid F5 on 20 July 2024; F5's freeze became public on 15 August 2024.
    before = p4.row("A1", "14d", "set_a", "F5")["obs_id"]
    after = p4.row("A1", "90d", "set_a", "F1")["obs_id"]
    assert p4.feature(before, "frozen_cp_share_180d") == 0
    assert p4.feature(after, "frozen_cp_share_180d") > 0
    # F1 paid F3 on 2 March 2025, but F3 was frozen only in November: F5 is its one frozen
    # counterparty.
    f1 = p4.row("F1", "1h")["obs_id"]
    cps = p4.feature(f1, "counterparties_180d")
    assert p4.feature(f1, "frozen_cp_share_180d") == pytest.approx(1 / cps)


def test_a_sender_counts_as_a_shared_funder_only_once_that_was_public(p4):
    # G paid F5 on 1 June 2024 and A3 on 1 July 2024; F5's freeze became public on 15 August.
    before = p4.row("A3", "14d", "set_a", "F5")["obs_id"]
    after = p4.row("A3", "90d", "set_a", "F1")["obs_id"]
    assert p4.feature(before, "shared_funder_share_180d") == 0
    senders = p4.feature(after, "senders_180d")
    assert p4.feature(after, "shared_funder_share_180d") == pytest.approx(1 / senders)


def test_the_features_do_not_depend_on_how_rows_are_cut_into_chunks(p4):
    obs = p4.obs().select("obs_id", "wallet", "t")
    sd = clean.sides(p4.transfers(), obs["wallet"].unique().to_list())
    got = build.compute(obs, sd, build.local_facts(p4.edges), chunk_rows=500)["features"]
    assert_frame_equal(got, p4.features())


def test_the_summary_gives_test_as_a_total_only(p4):
    assert set(p4.summary["observations"]["test"]) == {"rows", "note"}
    learn = p4.summary["observations"]["learn"]
    assert learn["frozen_wallets"] == 4 and learn["left_cut_observations"] == 19
    assert learn["frozen_by_status"] == {"not_enough_history": 8, "scored": 24}
    assert not ADDRESS.search(json.dumps(p4.summary))


def test_test_features_stay_shut_until_the_lock_is_recorded(p4, tmp_path):
    lock, progress = tmp_path / "analysis-lock.md", tmp_path / "progress.md"
    progress.write_text("# Progress\n", encoding="utf-8")

    def read(split: str, version: str = "clean") -> pl.DataFrame:
        return build.read_features(split, version, out_dir=p4.out, lock=lock, progress=progress)

    with pytest.raises(PermissionError):
        read("test")
    assert set(read("learn")["version"]) == {"clean"}
    assert set(read("tune", "full")["version"]) == {"full"}
    lock.write_text("# Analysis lock\n", encoding="utf-8")
    with pytest.raises(PermissionError):  # written, but its fingerprint is not recorded yet
        read("test")
    digest = hashlib.sha256(lock.read_bytes()).hexdigest()
    progress.write_text(f"# Progress\nAnalysis lock SHA-256: {digest}\n", encoding="utf-8")
    assert read("test").height > 0
    for split, version in (("held_out", "clean"), ("learn", "owner_only")):
        with pytest.raises(ValueError):
            read(split, version)
