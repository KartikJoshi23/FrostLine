"""P6, D2 (plan 5.2, RQ4) on made-up data: origins and outcomes, the composition, the list range,
the type grid, the court-label test, and the Test months shut until the lock. Every wallet is made
up (tests/p4world.py), and no output may name one."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, date, datetime

import polars as pl
import pytest

from frostline.evaluate import freeze_types as ft
from frostline.features import build
from frostline.models import data, p5
from p4world import plain

W = plain(10, skip=800)
ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}")
TS = pl.Datetime("us", "UTC")


def utc(*args) -> datetime:
    return datetime(*args, tzinfo=UTC)


def made_up() -> tuple[pl.DataFrame, pl.DataFrame]:
    rows = [
        (W[0], utc(2025, 3, 1), None, None),
        (W[1], utc(2025, 3, 1), None, None),
        (W[2], utc(2025, 6, 1), None, None),
        (W[3], utc(2025, 6, 1), None, None),
        (W[4], utc(2025, 6, 1), None, None),
        (W[5], utc(2025, 6, 1), None, None),
        (W[6], utc(2026, 5, 1), utc(2026, 5, 14, 20), None),
        (W[7], utc(2026, 2, 1), None, utc(2026, 3, 1)),
        (W[8], utc(2026, 2, 1), utc(2026, 2, 10), utc(2026, 2, 5)),
        (W[9], None, None, None),  # voted on, never frozen
    ]
    registry = pl.DataFrame(
        rows,
        schema={
            "wallet": pl.String,
            "first_freeze_at": TS,
            "first_release_at": TS,
            "first_destroy_at": TS,
        },
        orient="row",
    )
    entries = pl.DataFrame(
        [
            (W[0], "OFAC", date(2025, 3, 15), True),  # frozen 14 days before the listing
            (W[1], "OFAC", date(2025, 2, 28), True),  # within two days
            (W[2], "OFAC", date(2025, 1, 10), True),  # listed first
            (W[3], "OFAC", date(2023, 5, 1), True),  # a 2023 date: unreliable
            (W[4], "OFAC", date(2025, 6, 5), True),  # frozen 4 days before the listing
            (W[5], "NBCTF", date(2025, 5, 1), True),
        ],
        schema={
            "wallet": pl.String,
            "source": pl.String,
            "listed_on": pl.Date,
            "active": pl.Boolean,
        },
        orient="row",
    )
    return registry, entries


def test_each_freeze_gets_one_origin_and_one_outcome():
    t = ft.freeze_types(*made_up())
    by = {r["wallet"]: r for r in t.iter_rows(named=True)}
    assert t.height == 9 and W[9] not in by
    assert [by[w]["ofac_timing"] for w in W[:5]] == [
        "frozen more than a week before listing",
        "within two days",
        "frozen after listing",
        "2023 date, unreliable",
        "frozen 3 to 7 days before listing",
    ]
    assert [by[w]["origin"] for w in (W[0], W[5], W[6])] == [
        "OFAC",
        "other list",
        "none of the four lists",
    ]
    assert (by[W[5]]["other_list"], by[W[0]]["quarter"]) == ("NBCTF", "2025Q1")
    assert [by[w]["outcome"] for w in W[5:9]] == [
        "still frozen",
        "released",
        "destroyed",
        "destroyed",
    ]
    assert by[W[6]]["mass_release"] and by[W[8]]["released_and_destroyed"]


def test_composition_and_the_range_of_freezes_matched_to_lists():
    t = ft.freeze_types(*made_up())
    c = ft.composition(t)
    assert c["origin"] == {"OFAC": 5, "none of the four lists": 3, "other list": 1}
    assert c["outcome"] == {"destroyed": 2, "released": 1, "still frozen": 6}
    assert c["by_quarter"]["2025Q2"]["freezes"] == 4 and c["regime_changes"]
    r = ft.list_range(t)
    assert (r["ever_frozen"]["lower"], r["ever_frozen"]["upper"]) == (3, 6)
    assert (r["still_frozen"]["wallets"], r["still_frozen"]["lower"]) == (6, 3)
    assert r["ever_frozen"]["lower_share"] == pytest.approx(3 / 9)


def logistic(table: pl.DataFrame):
    return p5.fit("logistic", {"C": 1.0}, table, "with_balance")


def tables(p4):
    kw = {"out_dir": p4.out, "registry": p4.registry_path, "lock": p4.lock, "progress": p4.progress}
    return data.table("learn", **kw), data.table("tune", **kw)


def world_types(p4) -> pl.DataFrame:
    registry = p4.registry()
    ofac = [p4.a["F1"], p4.a["F3"]]
    entries = pl.DataFrame(
        {
            "wallet": ofac,
            "source": ["OFAC"] * 2,
            "listed_on": [date(2024, 1, 2)] * 2,
            "active": [True] * 2,
        },
        schema={
            "wallet": pl.String,
            "source": pl.String,
            "listed_on": pl.Date,
            "active": pl.Boolean,
        },
    )
    return ft.freeze_types(registry, entries)


def test_the_grid_learns_on_each_type_and_tests_on_every_type(p4, monkeypatch):
    monkeypatch.setattr(ft, "MIN_TRAIN_WALLETS", 1)
    learn, tune = tables(p4)
    got = ft.type_grid(learn, tune, world_types(p4), "origin", logistic, "with_balance")
    assert set(got["grid"]) == {"OFAC", "none of the four lists", "all"}
    for cell in got["grid"].values():
        assert set(cell["test"]) == {"OFAC", "none of the four lists", "all"}
        assert all(v is None or 0 <= v <= 1 for v in cell["test"].values())
    assert got["grid"]["OFAC"]["learn_wallets"] == 1
    assert set(got["leave_one_out"]) == {"OFAC", "none of the four lists"}
    assert not ADDRESS.search(json.dumps(got))


def test_a_type_with_too_few_wallets_is_not_learned_on(p4, monkeypatch):
    monkeypatch.setattr(ft, "MIN_TRAIN_WALLETS", 2)
    learn, tune = tables(p4)
    got = ft.type_grid(learn, tune, world_types(p4), "origin", logistic, "with_balance")
    assert set(got["grid"]["OFAC"]["test"].values()) == {None}


def test_the_court_test_scores_court_wallets_against_matched_wallets(p4):
    learn, _ = tables(p4)
    court = [p4.a["E0"], p4.a["E1"], p4.a["E2"]]
    got = ft.court_test(
        court,
        p4.transfers(),
        p4.registry(),
        build.local_facts(p4.edges),
        logistic(learn),
        "with_balance",
        ("tune",),
    )
    assert got["court_wallets"] == 3 and got["with_real_transfers"] == 3
    assert got["months_scored"] <= 3 * 3  # three Tune months at most for each wallet
    assert got["claim"] is False  # fewer than 150 survivors: a description with no claim
    assert got["auroc"] is None or 0 <= got["auroc"] <= 1
    assert not ADDRESS.search(json.dumps(got))


def test_the_court_auroc_and_its_band_come_from_resampling_court_wallets(p4):
    learn, tune = tables(p4)
    model = logistic(learn)
    rows = tune.with_columns(
        pl.when(pl.col("label") == 1)
        .then(pl.col("wallet"))
        .otherwise(pl.col("case_obs_id").cast(pl.String))
        .alias("unit")
    )
    got = ft.court_auroc(rows, model, "with_balance")
    assert 0 <= got["auroc"] <= 1
    lo, hi = got["auroc_95"]
    assert 0 <= lo <= hi <= 1
    assert ft.court_auroc(rows.filter(pl.col("label") == 0), model, "with_balance") == {
        "auroc": None,
        "auroc_95": None,
    }


def test_court_months_use_no_hindsight_and_stop_at_a_vote(p4):
    sd = p4.transfers()
    from frostline.clean import transfers as clean

    e0 = p4.a["E0"]
    sides = clean.sides(sd, [e0])
    registry = pl.DataFrame(
        {"wallet": [e0], "first_vote_at": [utc(2025, 11, 15)], "first_freeze_at": [None]},
        schema={"wallet": pl.String, "first_vote_at": TS, "first_freeze_at": TS},
    )
    cases = ft.court_cases([e0], sides, registry, ("tune",))
    assert cases["t"].to_list() == [utc(2025, 10, 1), utc(2025, 11, 1)]  # not 1 December


def test_test_months_wait_for_the_lock(tmp_path):
    lock, progress = tmp_path / "lock.md", tmp_path / "progress.md"
    lock.write_text("rules\n", encoding="utf-8")
    progress.write_text("no lock yet\n", encoding="utf-8")
    assert ft._splits(False, lock, progress) == ("tune",)
    with pytest.raises(ft.StepRefused, match="analysis lock"):
        ft._splits(True, lock, progress)
    progress.write_text(hashlib.sha256(lock.read_bytes()).hexdigest(), encoding="utf-8")
    assert ft._splits(True, lock, progress) == ("test",)


def test_the_types_report_holds_aggregates_only(tmp_path, monkeypatch):
    registry, entries = made_up()
    lists = tmp_path / "lists"
    lists.mkdir()
    entries.write_parquet(lists / "list_entries.parquet")
    registry.write_parquet(tmp_path / "wallets.parquet")
    monkeypatch.setattr(ft, "LISTS", lists)
    monkeypatch.setattr(ft, "REPORT", tmp_path / "p6.json")
    monkeypatch.setattr(ft.build, "REGISTRY", tmp_path / "wallets.parquet")
    monkeypatch.setattr(
        ft, "_write", lambda report: (tmp_path / "p6.json").write_text(json.dumps(report))
    )
    assert ft.main(["types"]) == 0
    text = (tmp_path / "p6.json").read_text(encoding="utf-8")
    assert '"list_range"' in text and not ADDRESS.search(text)
