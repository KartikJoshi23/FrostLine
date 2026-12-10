"""The held-out check (plan 6.9; analysis lock, section 11): its days, its queries, the census,
the load and the judging, and one run on the made-up world of tests/p4world.py. No network, and
no address here is a real wallet."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date, timedelta

import numpy as np
import polars as pl
import pyarrow as pa
import pytest

from frostline.evaluate import heldout, replay
from frostline.qa import pack
from frostline.serve import results
from frostline.serve.api import HeldOut
from frostline.tron import bigquery_form
from p4world import MICRO, TS, addr, month_file, regular, utc

ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}|0x[0-9a-fA-F]{40}")
LOCK_DAY = date(2026, 12, 5)
PARTS = [f"B-2026-{m:02d}" for m in range(5, 11)] + ["A-2026-11", "A-2026-12"]


def lock_files(folder, recorded=True, agreed="5 December 2026"):
    lock = folder / "analysis-lock.md"
    lock.write_text(
        f"# Analysis lock (made up)\n\nAgreed by: A, B · Date: {agreed}\n", encoding="utf-8"
    )
    sha = hashlib.sha256(lock.read_bytes()).hexdigest()
    progress = folder / "progress.md"
    progress.write_text(f"Lock `{sha if recorded else ''}`\n", encoding="utf-8")
    return {"lock": lock, "progress": progress}


class Strict(dict):
    """A report that fails on any key it lacks, nested ones included."""

    def get(self, key, default=None):
        assert key in self, f"the report pack reads {key!r}, which the report lacks"
        value = self[key]
        return Strict(value) if isinstance(value, dict) else value


class StrictSources(pack.Sources):
    """The report pack's sources, each report read as Strict."""

    def read(self, name):
        found = super().read(name)
        return Strict(found) if isinstance(found, dict) else found


def seed_file(folder, wallets):
    path = folder / "seed_wallets.csv"
    path.write_text("wallet\n" + "".join(f"{w}\n" for w in wallets), encoding="utf-8")
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def registry_dir(folder, wallets, built="2026-12-05T14:45:14+00:00"):
    folder.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(
        {"wallet": wallets, "first_freeze_at": [utc(2026, 11, 10)] * len(wallets)},
        schema={"wallet": pl.String, "first_freeze_at": TS},
    ).write_parquet(folder / "wallets.parquet")
    for name in ("events.parquet", "proposals.parquet"):
        pl.DataFrame({"x": [1]}).write_parquet(folder / name)
    summary = {"built_utc": built, "last_event_utc": "2026-12-05T13:09:24+00:00"}
    (folder / "summary.json").write_text(json.dumps({**summary, "wallets": len(wallets)}), "utf-8")
    return folder


def test_the_held_out_days_run_from_1_november_to_the_day_before_the_lock(tmp_path):
    files = lock_files(tmp_path)
    assert heldout.lock_day(files["lock"]) == LOCK_DAY
    days = heldout.held_out_days(LOCK_DAY)
    assert len(days) == 34
    assert days[0] == utc(2026, 11, 1) and days[-1] == utc(2026, 12, 4)
    draft = lock_files(tmp_path, agreed="–")
    with pytest.raises(heldout.Refused):
        heldout.lock_day(draft["lock"])


def test_the_queries_read_180_days_before_1_november_and_the_held_out_days():
    got = heldout.parts(LOCK_DAY)
    assert [heldout.part_name(k, s) for k, s, _ in got] == PARTS
    assert got[0][1:] == (date(2026, 5, 1), date(2026, 6, 1))  # 1 November less 180 days: 4 May
    assert got[-2][1:] == (date(2026, 11, 1), date(2026, 12, 1))
    assert got[-1][1:] == (date(2026, 12, 1), LOCK_DAY)


def test_the_queries_read_the_fixed_seed_list_and_every_registry_wallet(tmp_path):
    seeds, sha = seed_file(tmp_path, [addr(1), addr(2)])
    registry = pl.DataFrame({"wallet": [addr(2), addr(3)]})
    everyone, topup, got = heldout.picked(registry, seeds, official=sha)
    assert got == sha
    assert everyone == sorted(bigquery_form(addr(i)) for i in (1, 2, 3))
    assert topup == [bigquery_form(addr(3))]
    with pytest.raises(heldout.Refused):
        heldout.picked(registry, seeds, official="0" * 64)


class FakeJob:
    def __init__(self, name):
        self.job_id = f"job-{name}"
        self.total_bytes_billed = 10

    def result(self):
        return []

    def to_arrow(self, create_bqstorage_client=True):
        return pa.table({"part": ["transfer", "month_total"], "kept_transfers": [None, 1]})


class FakeClient:
    def __init__(self, each=10):
        self.each, self.ran, self.params = each, [], {}

    def dry_run(self, sql, *, purpose, params=()):
        self.params[purpose] = {p.name: p for p in params}
        return self.each

    def run(self, sql, *, purpose, params=(), limit_bytes=None):
        self.ran.append(purpose)
        return FakeJob(purpose)


@pytest.fixture
def pull_world(tmp_path, monkeypatch):
    built = {"graph": 0}

    def graph(registry, out):
        built["graph"] += 1
        out.mkdir(parents=True, exist_ok=True)
        (out / "summary.json").write_text("{}", encoding="utf-8")

    monkeypatch.setattr(heldout.kg, "build", graph)
    seeds, sha = seed_file(tmp_path, [addr(1), addr(2)])
    return {
        **lock_files(tmp_path),
        "registry_dir": registry_dir(tmp_path / "registry", [addr(2), addr(3)]),
        "out": tmp_path / "heldout",
        "raw_dir": tmp_path / "raw",
        "seeds_path": seeds,
        "official": sha,
        "query_log": tmp_path / "queries.jsonl",
        "built": built,
    }


def test_the_pull_reads_each_query_once_for_one_registry_copy(pull_world):
    w = {k: v for k, v in pull_world.items() if k != "built"}
    gc = FakeClient()
    rows = heldout.pull(gc, 10**12, **w)
    assert [r["part"] for r in rows] == PARTS
    assert sorted(p.stem for p in w["raw_dir"].glob("*.parquet")) == sorted(PARTS)
    assert pull_world["built"]["graph"] == 1
    b = gc.params["heldout-dry-B-2026-05"]
    a = gc.params["heldout-dry-A-2026-11"]
    assert b["seeds"].values == [bigquery_form(addr(3))] and b["frozen"].values == []
    assert a["seeds"].values == sorted(bigquery_form(addr(i)) for i in (1, 2, 3))
    assert len(a["frozen"].values) == 2
    assert {r["census_wallets_sha256"] for r in rows} == {
        hashlib.sha256((w["out"] / "registry" / "wallets.parquet").read_bytes()).hexdigest()
    }
    # Again: nothing left to read, and the copy is kept even if the registry moves on.
    registry_dir(w["registry_dir"], [addr(2), addr(3), addr(4)])
    assert heldout.pull(gc, 10**12, **w) == [] and len(gc.ran) == len(PARTS)


def test_the_pull_refuses_before_the_lock_past_its_approval_or_the_free_tier(pull_world):
    w = {k: v for k, v in pull_world.items() if k != "built"}
    with pytest.raises(heldout.Refused, match="approved"):
        heldout.pull(FakeClient(each=10), 79, **w)
    row = {"utc": "2026-12-05T10:00:00+00:00", "kind": "run", "bytes_billed": 1024**4 - 50}
    w["query_log"].write_text(json.dumps(row) + "\n", encoding="utf-8")
    with pytest.raises(heldout.Refused, match="free tier"):
        heldout.pull(FakeClient(each=10), 10**12, now=utc(2026, 12, 5, 16), **w)
    w["query_log"].unlink()
    with pytest.raises(heldout.Refused, match="untouched"):
        heldout.pull(FakeClient(), 10**12, **{**w, **lock_files(w["out"].parent, recorded=False)})
    assert not w["raw_dir"].exists()


def test_the_pull_needs_a_registry_built_after_the_held_out_days(pull_world):
    w = {k: v for k, v in pull_world.items() if k != "built"}
    registry_dir(w["registry_dir"], [addr(2)], built="2026-12-04T23:00:00+00:00")
    with pytest.raises(heldout.Refused, match="before the held-out days end"):
        heldout.pull(FakeClient(), 10**12, **w)


def transfer_row(month, ts, src, dst, usdt, tx, k=0):
    return {
        "part": "transfer",
        "month": date(int(month[:4]), int(month[5:]), 1),
        "ts": ts,
        "tx": tx,
        "log_index": k,
        "src": bigquery_form(src),
        "dst": bigquery_form(dst),
        "amount_micro": round(usdt * MICRO),
    }


def raw_parts(raw_dir, a_rows=(), b_extra=None, guard=None):
    """The eight files of a held-out pull; b_extra maps a "B" part to extra rows."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    for name in PARTS:
        month = name[2:]
        rows = list(a_rows) if name == "A-2026-11" else []
        frame = month_file(month, rows, (guard or {}).get(name, []), (b_extra or {}).get(name, []))
        frame.write_parquet(raw_dir / f"{name}.parquet")


def main_dir(folder, rows):
    folder.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(
        rows,
        schema=dict(
            zip(
                heldout.clean.COLUMNS,
                (TS, pl.String, pl.Int64, pl.String, pl.String, pl.Int64),
                strict=True,
            )
        ),
        orient="row",
    ).write_parquet(folder / "transfers.parquet")
    pl.DataFrame({"wallet": [addr(9)], "month": [date(2025, 1, 1)]}).write_parquet(
        folder / "guarded.parquet"
    )
    (folder / "summary.json").write_text(
        json.dumps({"file_sha256": {"2026-06": "f" * 64}}), "utf-8"
    )
    return folder


def test_the_load_adds_the_held_out_rows_once_and_marks_them_with_the_rest(tmp_path):
    top, seed, other = addr(3), addr(1), addr(5)
    twice = "aa" * 32
    main = main_dir(tmp_path / "main", [(utc(2026, 6, 2), twice, 0, top, seed, 20 * MICRO)])
    b_extra = {
        "B-2026-06": [
            transfer_row("2026-06", utc(2026, 6, 2), top, seed, 20, twice),  # already there
            transfer_row("2026-06", utc(2026, 6, 3), top, other, 30, "bb" * 32),  # new
            transfer_row("2026-06", utc(2026, 6, 4), seed, other, 40, "cc" * 32),  # not a top-up
        ]
    }
    november = [(utc(2026, 11, 2), seed, top, 5.0), (utc(2026, 11, 3), top, other, 0.0)]
    guard = {"B-2026-07": [top, other], "A-2026-11": [seed]}
    raw_parts(tmp_path / "raw", november, b_extra, guard)
    got = heldout.load(LOCK_DAY, [bigquery_form(top)], tmp_path / "raw", main)
    assert got["counts"]["already_in_the_main_pull"] == 1
    assert got["counts"]["zero_value"] == 1
    t = got["transfers"]
    assert t.height == 3 and set(t["tx"]) >= {twice, "bb" * 32}
    assert set(heldout.clean.MARKS) <= set(t.columns)
    assert t.filter(pl.col("ts") >= utc(2026, 11, 1))["small"].to_list() == [True]
    g = got["guarded"]
    assert set(g["wallet"]) == {addr(9), top, seed}
    assert set(got["file_sha256"]) == {"2026-06", *PARTS}


def test_the_load_refuses_an_incomplete_pull_and_rows_outside_a_query(tmp_path):
    main = main_dir(tmp_path / "main", [])
    raw_parts(tmp_path / "raw")
    (tmp_path / "raw" / "A-2026-12.parquet").unlink()
    with pytest.raises(heldout.Refused, match="not complete"):
        heldout.load(LOCK_DAY, [], tmp_path / "raw", main)
    late = [(utc(2026, 12, 6), addr(1), addr(2), 50.0)]
    raw_parts(tmp_path / "raw2")
    month_file("2026-12", late).write_parquet(tmp_path / "raw2" / "A-2026-12.parquet")
    with pytest.raises(heldout.Refused, match="outside"):
        heldout.load(LOCK_DAY, [], tmp_path / "raw2", main)


def test_open_warnings_are_right_so_far_or_pending_never_wrong():
    days = heldout.held_out_days(LOCK_DAY)
    census = utc(2026, 12, 5, 14)
    registry = pl.DataFrame(
        {"wallet": ["a", "b", "c"], "first_vote_at": [utc(2026, 11, 20), utc(2026, 12, 3), None]},
        schema={"wallet": pl.String, "first_vote_at": TS},
    )
    warnings = pl.DataFrame(
        {
            "wallet": ["a", "b", "c", "c"],
            "t": [utc(2026, 11, 2), utc(2026, 11, 20), utc(2026, 11, 25), utc(2026, 11, 3)],
            "weight": [1.0, 1.0, 600.0, 600.0],
            "in_registry": [True, True, False, False],
        },
        schema={"wallet": pl.String, "t": TS, "weight": pl.Float64, "in_registry": pl.Boolean},
    )
    got = heldout.still_open(warnings, registry, days, census)
    # a's warning (2 November) ended inside the held-out days; c's of 3 November too.
    assert got == {
        "warnings": 2,
        "weight": 601.0,
        "right_so_far": 1.0,
        "right_so_far_warnings": 1,
        "pending": 600.0,
    }


def test_seven_days_before_the_vote_reads_the_daily_run_of_that_day():
    days = heldout.held_out_days(LOCK_DAY)
    registry = pl.DataFrame(
        {
            "wallet": ["a", "b", "c", "d", "e"],
            "first_vote_at": [
                utc(2026, 11, 20, 15),  # run of 13 November: scored above the line
                utc(2026, 11, 21, 9),  # run of 14 November: set aside
                utc(2026, 11, 22, 1),  # run of 15 November: no row, not active
                utc(2026, 11, 5),  # run of 29 October: before the held-out days
                utc(2026, 12, 20),  # run of 13 December: after them
            ],
        },
        schema={"wallet": pl.String, "first_vote_at": TS},
    )
    rows = pl.DataFrame(
        {
            "wallet": ["a", "b", "a"],
            "t": [utc(2026, 11, 13), utc(2026, 11, 14), utc(2026, 11, 12)],
            "status": ["scored", "very_busy", "scored"],
            "score": [0.97, None, 0.1],
        },
        schema={"wallet": pl.String, "t": TS, "status": pl.String, "score": pl.Float64},
    )
    got = heldout.before_vote(rows, registry, days, "score", 0.9585)
    assert got == {"votes": 3, "scored": 1, "at_or_above_line": 1, "set_aside": 1, "not_active": 1}


class Model:
    def score(self, X):
        return np.linspace(0.0, 1.0, len(X))


def test_the_check_on_the_made_up_world_scores_once_and_keeps_counts_only(p4, tmp_path):
    a = p4.a
    registry = p4.registry()
    held = a["H1"]  # voted on 10 November 2026: outside the fixed seed list of this world
    seeds, sha = seed_file(tmp_path, [w for w in registry["wallet"].to_list() if w != held])
    out = tmp_path / "heldout"
    copy = out / "registry"
    copy.mkdir(parents=True)
    registry.write_parquet(copy / "wallets.parquet")
    summary = {
        "built_utc": "2026-12-05T14:45:14+00:00",
        "last_event_utc": "2026-12-05T13:09:24+00:00",
    }
    (copy / "summary.json").write_text(json.dumps({**summary, "wallets": registry.height}), "utf-8")
    (out / "kg").mkdir()
    pl.read_parquet(p4.root / "kg" / "edges.parquet").write_parquet(out / "kg" / "edges.parquet")
    hubs = [f"H{k}" for k in (0, 2, 3, 4)] + ["H1"]
    november = []
    for i in range(6):
        november += regular(f"E{i}", utc(2026, 11, 1, i), utc(2026, 11, 30), 2, hubs, 30 + i)
    named = [(ts, a[s], a[d], usdt) for ts, s, d, usdt in sorted(november, key=lambda r: r[0])]
    b_extra = {
        "B-2026-10": [transfer_row("2026-10", utc(2026, 10, 20), held, a["X"], 120, "dd" * 32)]
    }
    raw_parts(tmp_path / "raw", named, b_extra)
    files = lock_files(tmp_path)
    where = {
        **files,
        "out": out,
        "raw_dir": tmp_path / "raw",
        "transfers_dir": p4.transfers_dir,
        "seeds_path": seeds,
        "official": sha,
        "report": tmp_path / "p5_heldout.json",
        "kept": (Model(), "with_balance", 0.5),
        "n": 20,
    }
    r = heldout.check(**where)
    assert r["days"] == {"first": "2026-11-01", "last": "2026-12-04", "count": 34}
    assert r["census"]["wallets_outside_the_fixed_seed_list"] == 1
    assert r["load"]["added"] == len(named) + 1
    assert r["statuses"]["scored"]["rows"] > 0
    assert set(r["replay"]) >= {"per_30_days", "warnings_judged", "votes", "caught", "caught_early"}
    assert set(r["open_warnings"]) == {
        "warnings",
        "weight",
        "right_so_far",
        "right_so_far_warnings",
        "pending",
    }
    assert set(r["screen"]) == set(replay.SCREEN)
    text = where["report"].read_text(encoding="utf-8")
    assert not ADDRESS.search(text)
    assert b"\r\n" not in where["report"].read_bytes()  # LF on every laptop, as git keeps it
    # The read-only API serves the report as the check writes it (PK6).
    served = results.held_out(results.Paths(reports=tmp_path))
    assert served["ready"] and HeldOut.model_validate(served).data.days == 34
    # The report pack's held-out table reads only keys the check writes (GS5). A dash in it is
    # a value the made-up world lacks: the stand-in model has no name, and no warning is judged.
    shown = tmp_path / "pack"
    shown.mkdir()
    (shown / "p5_heldout.json").write_text(text, encoding="utf-8")
    choice = next(iter(replay.SCREEN))
    (shown / "p5_tune.json").write_text(json.dumps({"screen": {"choice": choice}}), "utf-8")
    rows = dict(pack.heldout(StrictSources(reports=shown)).rows)
    assert rows["Held-out days"] == "2026-11-01 to 2026-12-04 (34 days)"
    assert "–" not in rows[f"Warnings the live screen ({choice}) would keep"]
    with pytest.raises(heldout.Refused, match="scored once"):
        heldout.check(**where)


def test_the_check_refuses_before_the_lock_and_without_a_pull(tmp_path):
    with pytest.raises(heldout.Refused, match="untouched"):
        heldout.check(**lock_files(tmp_path, recorded=False), report=tmp_path / "r.json")
    with pytest.raises(heldout.Refused, match="no registry copy"):
        heldout.check(**lock_files(tmp_path), out=tmp_path / "none", report=tmp_path / "r.json")


def test_the_census_date_must_follow_the_held_out_days():
    late = {"built_utc": "2026-12-05T00:00:00+00:00"}
    assert heldout.check_census(late, LOCK_DAY) == utc(2026, 12, 5)
    with pytest.raises(heldout.Refused):
        heldout.check_census({"built_utc": "2026-12-04T23:59:59+00:00"}, LOCK_DAY)
    assert timedelta(days=heldout.HISTORY_DAYS) == timedelta(days=180)
