"""P4 cleaning on made-up data (plan 2.4; 2.6, L10). No address here is a real wallet."""

from __future__ import annotations

import json
import re
from datetime import timedelta

import polars as pl
import pytest

from frostline.clean import transfers as clean
from frostline.tron import is_address
from p4world import LOOK_COPIED, LOOK_SENDER, addr, month_file, transfer_frame, utc

W, P, Q, X, S2, B, B2, H = (addr(i) for i in range(201, 209))
R, L = addr(LOOK_COPIED), addr(LOOK_SENDER)
ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}|0x[0-9a-fA-F]{40}")
SECOND = timedelta(seconds=1)


def by_key(marked: pl.DataFrame) -> dict:
    return {(r["src"], r["dst"], r["ts"]): r for r in marked.iter_rows(named=True)}


def test_the_lookalike_key_is_the_two_characters_after_t_and_the_last_four():
    keys = pl.DataFrame({"a": [R, L]}).select(clean.lookalike_key(pl.col("a")))["a"].to_list()
    assert keys == [R[1:3] + R[-4:]] * 2
    assert R != L and is_address(R) and is_address(L)


def test_small_inbound_transfers_carry_the_moment_they_stop_counting_as_planted():
    rows = [
        (utc(2025, 1, 1), P, W, 1),  # P never sends more than 10, W never pays P
        (utc(2025, 1, 2), Q, W, 5),  # Q sends 50 elsewhere on 1 February
        (utc(2025, 2, 1), Q, X, 50),
        (utc(2025, 1, 3), S2, W, 3),  # W pays S2 on 1 March
        (utc(2025, 3, 1), W, S2, 2),
        (utc(2025, 1, 4), B, W, 10),  # exactly the line: small
        (utc(2025, 1, 5), B2, W, 10.000001),  # just over the line: not small
    ]
    m = clean.classify(transfer_frame(rows))
    assert m.columns == [*clean.COLUMNS, *clean.MARKS]
    by = by_key(m)
    p = by[(P, W, utc(2025, 1, 1))]
    assert p["small"] and p["planted_until"] is None and p["lookalike_from"] is None
    assert by[(Q, W, utc(2025, 1, 2))]["planted_until"] == utc(2025, 2, 1)
    assert by[(S2, W, utc(2025, 1, 3))]["planted_until"] == utc(2025, 3, 1)
    assert by[(B, W, utc(2025, 1, 4))]["small"]
    assert by[(B, W, utc(2025, 1, 4))]["planted_until"] is None
    for key in [(Q, X, utc(2025, 2, 1)), (B2, W, utc(2025, 1, 5))]:
        assert not by[key]["small"] and by[key]["planted_until"] is None
    # The mark belongs to the receiver's side: the payer's side of a transfer is never small.
    assert not clean.sides(m).filter(~pl.col("inbound"))["small"].any()


def test_a_small_transfer_is_planted_at_every_t_up_to_its_planted_until():
    m = clean.classify(transfer_frame([(utc(2025, 1, 2), Q, W, 5), (utc(2025, 2, 1), Q, X, 50)]))
    q = m.filter(pl.col("dst") == W)

    def planted(t):
        return q.select(clean.planted_at(pl.lit(t)))[0, 0]

    assert planted(utc(2025, 1, 20)) and planted(utc(2025, 2, 1))
    assert not planted(utc(2025, 2, 1) + SECOND)
    never = clean.classify(transfer_frame([(utc(2025, 1, 1), P, W, 1)]))
    assert never.select(clean.planted_at(pl.lit(utc(2026, 10, 31))))[0, 0]


def test_the_planted_line_can_be_moved_for_the_repeats_at_1_and_100_usdt():
    rows = [(utc(2025, 1, 1), P, W, 5), (utc(2025, 1, 2), Q, W, 50)]
    at = {u: clean.classify(transfer_frame(rows), clean.line_micro(u)) for u in (1, 10, 100)}
    assert at[1]["small"].to_list() == [False, False]
    assert at[10]["small"].to_list() == [True, False]
    assert at[100]["small"].to_list() == [True, True]


def test_a_planted_sender_that_copies_a_real_counterparty_is_marked_lookalike():
    rows = [
        (utc(2025, 1, 10), W, R, 500),  # R becomes a real counterparty of W
        (utc(2025, 1, 1), L, W, 0.4),  # before that
        (utc(2025, 2, 1), L, W, 0.5),  # after that
    ]
    m = by_key(clean.classify(transfer_frame(rows)))
    assert m[(L, W, utc(2025, 1, 1))]["lookalike_from"] == utc(2025, 1, 10)
    assert m[(L, W, utc(2025, 2, 1))]["lookalike_from"] == utc(2025, 1, 10)
    # For the evidence graph, a pair counts only once the copied wallet was real.
    assert clean.lookalike_pairs(transfer_frame(rows)).rows() == [(L, R, utc(2025, 2, 1))]


def test_a_counterparty_that_paid_more_than_the_line_is_real_too():
    rows = [(utc(2025, 1, 10), R, W, 50), (utc(2025, 2, 1), L, W, 1)]
    m = by_key(clean.classify(transfer_frame(rows)))
    assert m[(L, W, utc(2025, 2, 1))]["lookalike_from"] == utc(2025, 1, 10)
    small_in = [(utc(2025, 1, 10), R, W, 5), (utc(2025, 2, 1), L, W, 1)]
    m = by_key(clean.classify(transfer_frame(small_in)))
    assert m[(L, W, utc(2025, 2, 1))]["lookalike_from"] is None


def test_each_transfer_is_seen_from_both_sides_and_only_inflows_can_be_small():
    m = clean.classify(transfer_frame([(utc(2025, 1, 1), P, W, 1), (utc(2025, 1, 1), W, X, 50)]))
    sd = clean.sides(m)
    out = sd.filter(~pl.col("inbound"))
    assert not out["small"].any()
    assert out["planted_until"].null_count() == out.height == 2
    w = sd.filter(pl.col("wallet") == W)
    assert w["inbound"].to_list() == [True, False]  # at the same moment, the inflow first
    assert set(clean.sides(m, [W])["wallet"]) == {W}


def write(folder, month, rows, guard=(), extra=()):
    folder.mkdir(parents=True, exist_ok=True)
    frame = month_file(month, rows, list(guard), list(extra))
    frame.write_parquet(folder / f"{month}.parquet")
    return frame


def test_the_pull_is_loaded_in_one_format_with_zero_value_records_kept_apart(tmp_path):
    rows = [
        (utc(2025, 1, 2), W, H, 5),
        (utc(2025, 1, 3), H, W, 0),
        (utc(2025, 1, 4), H, W, 7),
        (utc(2025, 1, 5), H, W, -3),
    ]
    write(tmp_path / "pull", "2025-01", rows, guard=[X])
    s = clean.build(tmp_path / "pull", tmp_path / "out")
    t = pl.read_parquet(tmp_path / "out" / "transfers.parquet")
    assert t.columns == [*clean.COLUMNS, *clean.MARKS]
    assert t.height == 2 and set(t["src"]) | set(t["dst"]) == {W, H}
    z = pl.read_parquet(tmp_path / "out" / "zero_value.parquet")
    assert z.columns == list(clean.COLUMNS[:-1])
    assert z.select("ts", "src", "dst").rows() == [(utc(2025, 1, 3), H, W)]
    g = pl.read_parquet(tmp_path / "out" / "guarded.parquet")
    assert g["wallet"].to_list() == [X]
    assert (s["transfers"], s["zero_value"], s["unreadable_amount"]) == (2, 1, 1)
    assert (s["guarded_wallet_months"], s["months"], s["small_inbound"]) == (1, 1, 2)
    text = (tmp_path / "out" / "summary.json").read_text(encoding="utf-8")
    assert not ADDRESS.search(text)
    assert set(json.loads(text)["file_sha256"]) == {"2025-01"}


@pytest.mark.parametrize("case", ["held_out", "before_the_start", "twice", "empty"])
def test_the_load_refuses_rows_it_cannot_trust(tmp_path, case):
    pull = tmp_path / "pull"
    if case == "held_out":
        write(pull, "2026-11", [(utc(2026, 11, 2), W, H, 5)])
    elif case == "before_the_start":
        write(pull, "2023-12", [(utc(2023, 12, 31), W, H, 5)])
    else:
        frame = month_file("2025-01", [(utc(2025, 1, 2), W, H, 5), (utc(2025, 1, 3), H, W, 6)])
        transfer = pl.col("part") == "transfer"
        if case == "twice":
            frame = pl.concat([frame, frame.filter(transfer).head(1)])
        else:
            frame = frame.with_columns(pl.when(transfer).then(None).otherwise("dst").alias("dst"))
        pull.mkdir(parents=True)
        frame.write_parquet(pull / "2025-01.parquet")
    with pytest.raises(ValueError):
        clean.load(pull)


def test_the_load_needs_the_pull(tmp_path):
    with pytest.raises(FileNotFoundError):
        clean.load(tmp_path)


def test_the_made_up_world_is_cleaned_as_planned(p4):
    s = p4.clean_summary
    assert (s["months"], s["zero_value"], s["guarded_wallet_months"]) == (34, 2, 1)
    # P to F1 twice and to F2 once, Q to F1, L to F1; only Q's stops counting as planted.
    assert (s["small_inbound"], s["small_never_real_in_the_data"]) == (5, 4)
    assert s["small_with_lookalike_sender"] == 1
    t = p4.transfers()
    assert t.filter(pl.col("amount_micro") <= 0).is_empty()
    assert all(is_address(w) for w in set(t["src"]) | set(t["dst"]))
    looks = t.filter(pl.col("lookalike_from").is_not_null())
    assert looks.select("src", "dst", "lookalike_from").rows() == [
        (p4.a["L"], p4.a["F1"], utc(2025, 1, 10, 10))
    ]
