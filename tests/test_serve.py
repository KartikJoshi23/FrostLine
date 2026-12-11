"""P9's read-only API, the live service's link to the trial store, and P13's checks, on made-up
stores. Every wallet is made up and valid in form only."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from datetime import UTC, date, datetime, timedelta

import polars as pl
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from frostline import kg
from frostline.config import ROOT
from frostline.evaluate.checks import VERDICTS
from frostline.live import messages as msg
from frostline.live.hub import Hub
from frostline.live.service import live_router
from frostline.live.trial_link import RevealFeed, lists_lookup
from frostline.qa import never_frozen, rerun, wording
from frostline.serve.api import OPENAPI_FILE, create_api, openapi_text
from frostline.serve.results import MOMENTS, RESULTS, VERSIONS, Paths, trial
from frostline.trial import lists
from frostline.trial.reveal import reveal
from frostline.tron import hex_to_base58

TS = pl.Datetime("us", "UTC")


def made_up(tag: str) -> str:
    return hex_to_base58(hashlib.sha256(f"p9 {tag}".encode()).hexdigest()[:40])


FROZEN, OTHER, NEIGHBOUR, LISTED = (made_up(t) for t in ("frozen", "other", "neighbour", "listed"))
S = datetime(2026, 12, 10, 12, tzinfo=UTC)


def utc(*a) -> datetime:
    return datetime(*a, tzinfo=UTC)


@pytest.fixture
def store(tmp_path):
    """A made-up result store: empty reports, a registry and an evidence graph."""
    paths = Paths(
        reports=tmp_path / "reports",
        trial_public=tmp_path / "trial",
        trial_store=tmp_path / "trial_store",
        registry=tmp_path / "wallets.parquet",
        edges_base=tmp_path / "edges.parquet",
        edges_transfer=tmp_path / "transfer_edges.parquet",
        quota=tmp_path / "quota.json",
        queries=tmp_path / "queries.jsonl",
        data_checks={"Leakage checks L1 to L14 (P4)": tmp_path / "p4_leakage.json"},
        lock=tmp_path / "analysis-lock.md",
        progress=tmp_path / "progress.md",
        dist=tmp_path / "dist",
        time_machine=tmp_path / "p5_time_machine.json",
        notes=tmp_path / "notes",
    )
    paths.reports.mkdir()
    pl.DataFrame(
        {
            "wallet": [FROZEN, NEIGHBOUR, OTHER],
            "first_vote_at": [S, utc(2026, 9, 1), None],
            "first_freeze_at": [S + timedelta(minutes=23), utc(2026, 9, 1, 1), None],
        },
        schema={"wallet": pl.String, "first_vote_at": TS, "first_freeze_at": TS},
    ).write_parquet(paths.registry)
    rows = [
        (f"wallet:{FROZEN}", f"wallet:{NEIGHBOUR}", "paid", S - timedelta(days=100)),
        (f"wallet:{OTHER}", f"wallet:{FROZEN}", "paid", S - timedelta(days=20)),
        (f"wallet:{FROZEN}", f"wallet:{OTHER}", "paid", S + timedelta(days=1)),  # after S
        ("issuer:tether", f"wallet:{NEIGHBOUR}", "froze", utc(2026, 9, 1, 1)),
    ]
    pl.DataFrame(
        [
            {"src": a, "dst": b, "relation": r, "known_from": k, "source": "made up"}
            for a, b, r, k in rows
        ],
        schema=kg.EDGE_SCHEMA,
    ).write_parquet(paths.edges_base)
    paths.lock.write_text("the rules\n", encoding="utf-8")
    paths.progress.write_text("no lock yet\n", encoding="utf-8")
    return paths


# --- the API ----------------------------------------------------------------------------------


def test_every_route_is_get_and_the_openapi_file_is_frozen(store):
    app = create_api(store)
    methods = {m for r in app.routes if isinstance(r, APIRoute) for m in r.methods}
    assert methods == {"GET"}
    assert OPENAPI_FILE.read_text(encoding="utf-8") == openapi_text()


def test_results_wait_until_test_reports_exist(store):
    client = TestClient(create_api(store))
    for name in (
        "lead-times",
        "replay",
        "honest-counts",
        "sets",
        "type-grid",
        "star-map",
        "framing",
        "verdict",
        "held-out",
    ):
        got = client.get(f"/api/results/{name}").json()
        assert got == {"ready": False, "source": None, "data": None}, name
    tune_only = {"grid_tune": {"origin": {"grid": {"OFAC": {"test": {"OFAC": 0.8}}}}}}
    (store.reports / "p6_freeze_types.json").write_text(json.dumps(tune_only), "utf-8")
    assert client.get("/api/results/type-grid").json()["ready"] is False  # Tune is never shown


def test_results_from_test_reports(store):
    iv = {"value": 0.7, "low": 0.65, "high": 0.75}
    p5 = {
        "kept_model": {"name": "lightgbm"},
        "test_by_moment": {"lightgbm": {"7d": {"auroc": 0.91}}},
        "check_1_real_by_moment": {"7d": {"passed": True, "auroc": iv, "auroc_single_number": 0.6}},
        "check_2_better": {"passed": True},
        "check_3_useful": {"passed": False},
        "check_4_strong": {"result": {"passed": False}},
        "verdict": {"verdict": "It is real and better, but not useful at this scale.", "row": 4},
        "test_replay": {"right_per_1000": 6.5},
        "rq2_checklist_by_moment": {"7d": {"matched_sets": 9, "auroc": iv}, "1h": {"auroc": None}},
    }
    (store.reports / "p5_test.json").write_text(json.dumps(p5), "utf-8")
    p6 = {"grid_test": {"origin": {"grid": {
        "OFAC": {"test": {"OFAC": 0.8, "none": 0.6, "all": 0.7}},
        "none": {"test": {"OFAC": None, "none": 0.75, "all": 0.7}},
        "all": {"test": {}}}}}}  # fmt: skip
    (store.reports / "p6_freeze_types.json").write_text(json.dumps(p6), "utf-8")
    shares = {
        "any family": {
            "fees only": 0.0,
            "10 USDT": 0.1,
            "100 USDT": 0.3,
            "1,000 USDT": 0.5,
            "10,000 USDT": 0.9,
        }
    }
    never = "not reached with 10,000 USDT"
    p7 = {
        "cost_to_frame_test": {
            "framed_share": {v: shares for v in ("Full", "Clean", "Owner-only")},
            "median_cost_usdt": {
                "Full": {"any family": 100.0},
                "Clean": {"any family": never},
                "Owner-only": {"any family": never},
            },
            "versions": {
                "Full": {"line": 0.95},
                "Clean": {"line": 0.9},
                "Owner-only": {"line": 0.8},
            },
            "meter": {
                "payment_usdt": 10,
                "median_score": {
                    "Full": [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.96],
                    "Clean": [0.2] * 9,
                    "Owner-only": [0.1] * 9,
                },
            },
        }
    }
    (store.reports / "p7_cost_to_frame.json").write_text(json.dumps(p7), "utf-8")
    p8 = {"test": {"map": {"points": [{"x": 2.0, "y": 0.0, "cluster": 1, "type": "OFAC"},
                                       {"x": 4.0, "y": 10.0, "cluster": 2}]}}}  # fmt: skip
    (store.reports / "p8_clusters.json").write_text(json.dumps(p8), "utf-8")
    client = TestClient(create_api(store))
    lead = client.get("/api/results/lead-times").json()
    seven = next(r for r in lead["data"] if r["moment"] == "7d")
    assert lead["ready"] and seven["model"] == {"mid": 0.7, "lo": 0.65, "hi": 0.75}
    assert seven["single"] == {"mid": 0.6, "lo": None, "hi": None}
    assert seven["checklist"] == {"mid": 0.7, "lo": 0.65, "hi": 0.75}
    assert next(r for r in lead["data"] if r["moment"] == "1h")["checklist"] is None
    counts = client.get("/api/results/honest-counts").json()["data"]
    assert counts["1000"]["right"]["mid"] == 6.5 and counts["1000"]["wrong"]["mid"] == 993.5
    assert counts["1000"]["early"] is None
    sets = client.get("/api/results/sets").json()["data"]
    assert [s["auroc"]["mid"] for s in sets] == [0.91, 0.7]
    v = client.get("/api/results/verdict").json()["data"]
    assert [c["passed"] for c in v["checks"]] == [True, True, False, False]
    assert v["sentence"].startswith("It is real and better")
    grid = client.get("/api/results/type-grid").json()["data"]
    assert grid == {"types": ["OFAC", "none"], "grid": [[0.8, 0.6], [None, 0.75]]}
    framing = client.get("/api/results/framing").json()["data"]
    assert framing["framed"]["Full"][2] == 0.3 and framing["medianCost"] == {
        "Full": 100.0,
        "Clean": None,
        "Owner-only": None,
    }
    # Scene 7's meter and each version's line, as P7's step writes them.
    assert framing["meter"]["Full"][-1] == 0.96 and framing["meter"]["Clean"] == [0.2] * 9
    assert framing["lines"] == {"Full": 0.95, "Clean": 0.9, "Owner-only": 0.8}
    points = client.get("/api/results/star-map").json()["data"]
    assert [(p["x"], p["y"], p["type"]) for p in points] == [(0.0, 0.0, "OFAC"), (1.0, 1.0, None)]


def test_honest_counts_read_the_test_steps_honest_count(store):
    def band(mid, lo, hi):
        return {"value": mid, "low": lo, "high": hi}

    p5 = {
        "test_replay": {"right_per_1000": 41.2},
        "honest_count": {
            "100": None,  # no line set on Tune for this workload: left out
            "500": {"line": 0.97, "right": None, "early": None, "wrong": None},  # none judged
            "1000": {
                "line": 0.95,
                "warnings_judged": 210,
                "right": band(41.2, 30.0, 53.5),
                "early": band(29.0, 20.0, 39.0),
                "wrong": band(958.8, 946.5, 970.0),
            },
        },
    }
    (store.reports / "p5_test.json").write_text(json.dumps(p5), "utf-8")
    got = TestClient(create_api(store)).get("/api/results/honest-counts").json()
    assert got["ready"] and got["source"].endswith("the honest count of the Test replay")
    assert got["data"] == {
        "500": {"right": None, "early": None, "wrong": None},
        "1000": {
            "right": {"mid": 41.2, "lo": 30.0, "hi": 53.5},
            "early": {"mid": 29.0, "lo": 20.0, "hi": 39.0},
            "wrong": {"mid": 958.8, "lo": 946.5, "hi": 970.0},
        },
    }


def band(mid, lo, hi):
    return {"value": mid, "low": lo, "high": hi}


LINE = 0.9584987427279826
HELD_OUT = {  # a made-up report with the keys the held-out check writes (tests/test_heldout.py)
    "days": {"first": "2026-11-01", "last": "2026-12-04", "count": 34},
    "lock_day": "2026-12-05",
    "census": {"built_utc": "2026-12-08T10:00:00+00:00",
               "last_event_utc": "2026-12-08T09:12:00+00:00", "wallets": 9800,
               "wallets_sha256": "ab" * 32, "wallets_outside_the_fixed_seed_list": 420},
    "pull": {"A-2026-11": {"start": "2026-11-01", "end": "2026-12-01", "bytes_billed": 10**10,
                           "rows_by_part": {"transfer": 5000}}},
    "load": {"held_out_rows": 5000, "added": 4800},
    "kept_model": {"name": "lightgbm", "feature_set": "with_balance", "line": LINE},
    "statuses": {"scored": {"rows": 70000, "network_wallet_days": 1e6}},
    "replay": {"per_30_days": 990.0, "warnings_judged": 700, "right": 28.0, "wrong": 672.0,
               "right_per_1000": 40.0, "votes": 310, "caught": 12, "caught_early": 7,
               "missed_scored": 200, "missed_set_aside": 60, "missed_not_active": 38,
               "median_lead_days": 9.5, "scored_wallet_days": 1e6},
    "honest_count": {"warnings_judged": 700, "resamples": 2000, "units": 650,
                     "right": band(40, 20, 60), "early": band(25, 10, 40),
                     "wrong": band(960, 940, 980)},
    "open_warnings": {"warnings": 300, "weight": 1100.0, "right_so_far": 9.0,
                      "right_so_far_warnings": 9, "pending": 1091.0},
    "at_or_above_line_7d_before_vote": {"votes": 150, "scored": 90, "at_or_above_line": 6,
                                        "set_aside": 30, "not_active": 30},
    "screen": {"usdt_7d": {"warnings_kept": 80, "right_kept": 5, "warnings": 700, "right": 28}},
    "statement": "A made-up statement: the counts are small and their intervals wide.",
    "scored_utc": "2026-12-08T12:00:00+00:00",
}  # fmt: skip
TEST_AT_LINE = {  # the Test step's report, with views at other lines too
    "kept_model": {"name": "lightgbm", "line": LINE},
    "honest_count": {
        "500": {"line": 0.9619, "warnings_judged": 104, "right": band(4.6, 2.6, 8.9),
                "early": band(1.7, 0.7, 3.5), "wrong": band(995.4, 991.1, 997.4)},
        "1000": {"line": LINE, "warnings_judged": 128, "right": band(4.4, 2.5, 8.3),
                 "early": band(1.5, 0.6, 3.3), "wrong": band(995.6, 991.7, 997.5)},
    },
    "test_replay": {"warnings_judged": 128, "right_per_1000": 4.4, "votes": 3680, "caught": 50,
                    "caught_early": 17},
}  # fmt: skip


def test_the_held_out_check_stands_beside_the_test_results_at_its_line(store):
    """PK6: counts only, the Test months at the same line beside them, and no address anywhere."""
    (store.reports / "p5_heldout.json").write_text(json.dumps(HELD_OUT), "utf-8")
    (store.reports / "p5_test.json").write_text(json.dumps(TEST_AT_LINE), "utf-8")
    app = create_api(store)
    got = TestClient(app).get("/api/results/held-out").json()
    assert got["ready"] and got["source"].split(",")[0] == "reports/p5_heldout.json"
    assert "reports/p5_test.json" in got["source"]
    data = got["data"]
    assert {k: data[k] for k in ("first", "last", "days", "line")} == {
        "first": "2026-11-01",
        "last": "2026-12-04",
        "days": 34,
        "line": LINE,
    }
    assert data["censusUtc"] == "2026-12-08T10:00:00+00:00"
    assert data["scoredUtc"] == "2026-12-08T12:00:00+00:00"
    assert data["heldOut"] == {
        "right": {"mid": 40.0, "lo": 20.0, "hi": 60.0},
        "early": {"mid": 25.0, "lo": 10.0, "hi": 40.0},
        "wrong": {"mid": 960.0, "lo": 940.0, "hi": 980.0},
        "warningsJudged": 700,
        "votes": 310,
        "caught": 12,
        "caughtEarly": 7,
    }
    # Beside it, the Test months at the same line: the view of 1,000 warnings a month, not 500.
    assert data["test"] == {
        "right": {"mid": 4.4, "lo": 2.5, "hi": 8.3},
        "early": {"mid": 1.5, "lo": 0.6, "hi": 3.3},
        "wrong": {"mid": 995.6, "lo": 991.7, "hi": 997.5},
        "warningsJudged": 128,
        "votes": 3680,
        "caught": 50,
        "caughtEarly": 17,
    }
    assert (data["openWarnings"], data["rightSoFar"], data["pending"]) == (1100.0, 9.0, 1091.0)
    # The never-frozen check finds no address in the answer (plan 10.1, 13.2).
    assert never_frozen.check(app, {FROZEN, NEIGHBOUR}) == []


def test_the_held_out_check_stands_alone_when_the_test_ran_at_another_line(store):
    other = {**TEST_AT_LINE, "kept_model": {"name": "lightgbm", "line": 0.9}}
    (store.reports / "p5_test.json").write_text(json.dumps(other), "utf-8")
    # No warning judged: the honest count has no rates, as the check writes it then.
    none_judged = {**HELD_OUT, "honest_count": {"warnings_judged": 0, "right": None,
                                                "early": None, "wrong": None}}  # fmt: skip
    (store.reports / "p5_heldout.json").write_text(json.dumps(none_judged), "utf-8")
    got = TestClient(create_api(store)).get("/api/results/held-out").json()
    assert got["ready"] and got["source"] == "reports/p5_heldout.json, the held-out check"
    assert got["data"]["test"] is None
    assert got["data"]["heldOut"]["right"] is None and got["data"]["heldOut"]["votes"] == 310
    (store.reports / "p5_test.json").unlink()
    got = TestClient(create_api(store)).get("/api/results/held-out").json()
    assert got["ready"] and got["data"]["test"] is None


def test_every_report_in_main_reaches_its_scene(store):
    """PK3: the Test months' reports committed in reports/ are served as results, so no scene that
    has a report shows its sample. Scene 4's strip is kept with the data, out of git, and P8's
    Test map follows from list K: until they exist their answers are not ready, and their scenes
    keep the label "Sample data — not results"."""
    paths = dataclasses.replace(store, reports=ROOT / "reports")
    app = create_api(paths)
    client = TestClient(app)
    got = {name: client.get(f"/api/results/{name}").json() for name in RESULTS}
    p8 = json.loads((paths.reports / "p8_clusters.json").read_text(encoding="utf-8"))
    star_map = {"star-map"} if (p8.get("test") or {}).get("map") else set()
    # The held-out check writes its report once, on the master laptop (K3).
    held_out = {"held-out"} if (paths.reports / "p5_heldout.json").is_file() else set()
    assert {name for name, a in got.items() if a["ready"]} == {
        "lead-times",
        "honest-counts",
        "sets",
        "type-grid",
        "framing",
        "verdict",
    } | star_map | held_out
    for name, a in got.items():
        if a["ready"]:  # each answer names the report it comes from, which is in main
            assert (ROOT / a["source"].split(",")[0]).is_file(), name

    leads = got["lead-times"]["data"]
    assert [r["moment"] for r in leads] == list(MOMENTS) and all(r["model"] for r in leads)
    assert set(got["honest-counts"]["data"]) <= {"100", "500", "1000"}
    assert [s["key"] for s in got["sets"]["data"]] == ["A", "B"]
    grid = got["type-grid"]["data"]
    assert len(grid["grid"]) == len(grid["types"]) == len(grid["grid"][0])
    framing = got["framing"]["data"]
    assert set(framing["framed"]) == set(framing["lines"]) == set(VERSIONS)
    verdict = got["verdict"]["data"]
    assert verdict["sentence"] in VERDICTS and [c["n"] for c in verdict["checks"]] == [1, 2, 3, 4]
    assert never_frozen.check(app, {FROZEN, NEIGHBOUR}) == []


def test_the_time_machine_is_served_from_the_data_folder_and_names_no_wallet(store):
    strip = {
        "line": 0.95,
        "days": 2,
        "frozen_wallets": 1,
        "comparison_wallets": 1,
        "points": [
            {"id": "p0", "later": False, "x": 0.4, "path": [0.1, None, 0.2]},
            {"id": "p1", "later": True, "x": 0.7, "path": [0.97, 0.9, None]},
        ],
    }
    store.time_machine.write_text(json.dumps(strip), "utf-8")
    got = TestClient(create_api(store)).get("/api/results/replay")
    assert got.json() == {
        "ready": True,
        "source": "data/final/p5_time_machine.json, the Test replay (kept out of git)",
        "data": {k: strip[k] for k in ("line", "days", "points")},
    }
    assert never_frozen.check(create_api(store), {FROZEN, NEIGHBOUR}) == []


def test_the_trial_answer_holds_public_facts_and_counts_only(store):
    day = date(2026, 12, 5)
    lists.seal([(FROZEN, "all"), (OTHER, "all")], day, now=utc(2026, 12, 5, 6),
               public=store.trial_public, store=store.trial_store)  # fmt: skip
    folder = store.trial_public / "2026-12-05"
    (folder / "seal.json").write_text(
        json.dumps({"seal_utc": "2026-12-05T08:00:00Z", "bitcoin_height": 925_000}), "utf-8"
    )
    (store.trial_store / "2026-12-05" / "funnel.json").write_text(
        json.dumps(
            {"active_7d": 9_000_000, "screened": 3000, "status_scored": 1200, "above_line": 2}
        ),
        "utf-8",
    )
    judged = {"list_date": "2026-12-05", "days_elapsed": 6.0}
    judged |= {"hits_so_far": 1, "early_hits_so_far": 0}
    summary = {"kind": "verdict pending", "label": "so far", "lists": [judged]}
    (store.trial_public / "summary.json").write_text(json.dumps(summary), "utf-8")
    reveal(day, FROZEN, frozen_at=S + timedelta(minutes=23), now=S + timedelta(hours=1),
           public=store.trial_public, store=store.trial_store)  # fmt: skip
    got = TestClient(create_api(store)).get("/api/trial").json()
    assert got["lists"][0] | {} == {
        "listDate": "2026-12-05",
        "cutoff": "2026-12-05T00:00:00Z",
        "sealUtc": "2026-12-05T08:00:00Z",
        "root": got["lists"][0]["root"],
        "bitcoinBlock": 925_000,
        "size": 2,
        "daysElapsed": 6.0,
        "hitsSoFar": 1,
        "earlyHitsSoFar": 0,
    }
    assert got["funnel"] == {"active": 9_000_000, "screened": 3000, "scored": 1200, "aboveLine": 2}
    assert [(r["wallet"], r["frozenUtc"]) for r in got["reveals"]] == [
        (FROZEN, "2026-12-10T12:23:00Z")
    ]
    assert OTHER not in json.dumps(got)  # the list itself is never shown

    # Whether the lists are the trial comes from the Test verdict, as the report pack's Table 14
    # reads it, whatever a summary judged before the verdict says.
    assert got["kind"] == "verdict pending"  # no Test report yet
    for verdict, kind in ((VERDICTS[2], "demonstration"), (VERDICTS[-1], "trial")):
        (store.reports / "p5_test.json").write_text(
            json.dumps({"verdict": {"verdict": verdict}}), "utf-8"
        )
        assert TestClient(create_api(store)).get("/api/trial").json()["kind"] == kind
    (store.trial_public / "summary.json").unlink()  # not judged at all yet
    assert trial(store)["kind"] == "trial"


def test_a_day_without_a_list_shows_once_it_is_over_and_is_never_filled_in(store):
    """PK4: every day from the lock to 14 December that is over and has no root, as the report
    pack's Table 14 counts it (plan 6.9: a root is pushed within an hour of sealing)."""
    store.lock.write_text(
        "the rules\n\nAgreed by: the four members · Date: 5 December 2026\n", encoding="utf-8"
    )
    lists.seal([(FROZEN, "all")], date(2026, 12, 7), now=utc(2026, 12, 7, 6),
               public=store.trial_public, store=store.trial_store)  # fmt: skip

    def without(now: datetime) -> list[str]:
        return trial(store, now=now)["daysWithoutList"]

    assert without(utc(2026, 12, 5, 23)) == []  # the lock's own day is not over yet
    assert without(utc(2026, 12, 8, 0, 30)) == ["2026-12-05", "2026-12-06"]  # 7th: its list
    assert without(utc(2026, 12, 9, 0, 59)) == ["2026-12-05", "2026-12-06"]  # 8th: push hour
    assert without(utc(2026, 12, 9, 1)) == ["2026-12-05", "2026-12-06", "2026-12-08"]
    assert without(utc(2026, 12, 20)) == [
        f"2026-12-{d:02d}" for d in range(5, 15) if d != 7
    ]  # to 14 December, the last list day, and no further
    with pytest.raises(lists.SealRefused):  # a day without a list is never filled in later
        lists.seal([(FROZEN, "all")], date(2026, 12, 8), now=utc(2026, 12, 9, 6),
                   public=store.trial_public, store=store.trial_store)  # fmt: skip
    assert "2026-12-08" in without(utc(2026, 12, 20))

    got = TestClient(create_api(store)).get("/api/trial").json()  # counted to now
    assert [x["listDate"] for x in got["lists"]] == ["2026-12-07"]
    assert set(got["daysWithoutList"]) <= {f"2026-12-{d:02d}" for d in range(5, 15) if d != 7}


def test_health_reads_the_lock_the_model_the_checks_the_queries_and_the_quota(store):
    lock_sha = hashlib.sha256(store.lock.read_bytes()).hexdigest()
    store.progress.write_text(f"lock recorded: {lock_sha}\n", encoding="utf-8")
    (store.reports / "p5_tune.json").write_text(
        json.dumps({"kept_model": {"name": "lightgbm", "file_sha256": "ab" * 32}}), "utf-8"
    )
    store.data_checks["Leakage checks L1 to L14 (P4)"].write_text(
        json.dumps({"failed": []}), "utf-8"
    )
    store.queries.write_text(
        json.dumps({"utc": "2026-12-02T10:00", "kind": "run", "purpose": "p3", "bytes_billed": 5})
        + "\n" + json.dumps({"utc": "x", "kind": "dry_run", "purpose": "p12"}) + "\n",
        encoding="utf-8",
    )  # fmt: skip
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    store.quota.write_text(json.dumps({today: 1713}), encoding="utf-8")
    got = TestClient(create_api(store)).get("/api/health").json()
    assert got["lock"] == {"recorded": True, "sha256": lock_sha}
    assert got["keptModel"] == {"name": "lightgbm", "sha256": "ab" * 32}
    assert got["dataChecks"] == [
        {"name": "Leakage checks L1 to L14 (P4)", "passed": True, "failed": []}
    ]
    assert got["lastBigQueryRun"]["purpose"] == "p3" and got["tronGridCallsToday"]["used"] == 1713


def test_evidence_is_shown_for_frozen_wallets_only_and_names_no_neighbour(store):
    client = TestClient(create_api(store))
    got = client.get(f"/api/evidence/{FROZEN}")
    assert got.status_code == 200
    graph = got.json()
    roles = sorted(n["role"] for n in graph["nodes"])
    assert roles == ["centre", "counterparty", "frozen"]  # the transfer after S is not shown
    assert all(-180 <= e["firstDay"] < 0 for e in graph["edges"])
    assert NEIGHBOUR not in got.text and OTHER not in got.text and FROZEN not in got.text
    assert client.get(f"/api/evidence/{OTHER}").status_code == 404
    assert client.get(f"/api/evidence/{made_up('nobody')}").status_code == 404


def test_scene_9_gets_the_latest_frozen_wallet_without_sending_one(store):
    got = TestClient(create_api(store)).get("/api/evidence").json()
    assert got["ready"] and got["data"]["wallet"] == FROZEN  # frozen after NEIGHBOUR
    assert sorted(n["role"] for n in got["data"]["nodes"]) == ["centre", "counterparty", "frozen"]
    assert NEIGHBOUR not in json.dumps(got) and OTHER not in json.dumps(got)
    day = date(2026, 12, 5)
    lists.seal([(NEIGHBOUR, "all")], day, now=utc(2026, 12, 5, 6),
               public=store.trial_public, store=store.trial_store)  # fmt: skip
    reveal(day, NEIGHBOUR, frozen_at=utc(2026, 12, 6), now=utc(2026, 12, 6, 1),
           public=store.trial_public, store=store.trial_store)  # fmt: skip
    got = TestClient(create_api(store)).get("/api/evidence").json()
    assert got["data"]["wallet"] == NEIGHBOUR  # a revealed entry comes first
    store.registry.unlink()
    got = TestClient(create_api(store)).get("/api/evidence").json()
    assert got == {"ready": False, "source": None, "data": None}


def test_scene_9_carries_the_latest_note_a_person_approved(store):
    store.notes.mkdir()

    def note(name, wallet, decision, text, written):
        record = {"wallet": wallet, "as_of": "2026-12-04T08:00:00+00:00", "note": text,
                  "source": "model", "tries": 1, "decision": decision, "model": "qwen3:4b",
                  "written": written}  # fmt: skip
        (store.notes / f"{name}.json").write_text(json.dumps(record), encoding="utf-8")

    def shown():
        return TestClient(create_api(store)).get("/api/evidence").json()["data"]["note"]

    assert shown() is None  # no note yet
    note("a", FROZEN, "not reviewed", "Not read by anyone yet.", "2026-12-04T08:01:00+00:00")
    note("b", FROZEN, "no", "Read and turned down.", "2026-12-04T08:02:00+00:00")
    note("c", NEIGHBOUR, "yes", "About another wallet.", "2026-12-04T08:03:00+00:00")
    assert shown() is None
    note("d", FROZEN, "yes", "An older approved note.", "2026-12-04T08:04:00+00:00")
    note("e", FROZEN, "yes", "The latest approved note.", "2026-12-04T08:05:00+00:00")
    assert shown() == {"text": "The latest approved note.", "asOf": "2026-12-04T08:00:00+00:00",
                       "model": "qwen3:4b", "source": "model"}  # fmt: skip
    # A note that breaks the wording rules or names a wallet is never served, approved or not.
    note("f", FROZEN, "yes", "This wallet looks suspicious.", "2026-12-04T08:06:00+00:00")
    note("g", FROZEN, "yes", f"It paid {NEIGHBOUR}.", "2026-12-04T08:07:00+00:00")
    assert shown()["text"] == "The latest approved note."


def test_the_same_app_serves_the_dashboard_and_the_live_feed(store):
    (store.dist / "assets").mkdir(parents=True)
    (store.dist / "index.html").write_text("<!doctype html><title>FrostLine</title>", "utf-8")
    (store.dist / "assets" / "app.js").write_text("console.log(1)", "utf-8")
    hub = Hub()
    client = TestClient(create_api(store, live_router=live_router(hub)))
    assert "FrostLine" in client.get("/").text and "FrostLine" in client.get("/console").text
    assert client.get("/assets/app.js").text == "console.log(1)"
    assert client.get("/api/nothing").status_code == 404
    assert "FrostLine" in client.get("/../progress.md").text  # never a file outside dist
    assert client.get("/live/health").json()["mode"] == "starting"


# --- P13's checks -------------------------------------------------------------------------------


def test_the_never_frozen_check_passes_a_clean_api_and_catches_a_leak(store, monkeypatch):
    frozen = {FROZEN, NEIGHBOUR}
    assert never_frozen.check(create_api(store), frozen) == []
    from frostline.serve import results

    real = results.trial
    monkeypatch.setattr(
        results,
        "trial",
        lambda p: real(p) | {"reveals": [{"wallet": OTHER, "listDate": "x", "root": "y"}]},
    )
    problems = never_frozen.check(create_api(store), frozen)
    assert problems == ["/api/trial: an address of a wallet that was not frozen"]


def test_the_never_frozen_check_reads_the_report_pack_and_trial_files(tmp_path):
    (tmp_path / "tables.md").write_text(f"Revealed after its freeze: {FROZEN}.", "utf-8")
    (tmp_path / "reveals.json").write_text(json.dumps([{"wallet": OTHER}]), "utf-8")
    (tmp_path / "figure.png").write_bytes(OTHER.encode())  # not a text file: not read
    problems = never_frozen.check_files([tmp_path], {FROZEN})
    assert problems == [f"{tmp_path / 'reveals.json'}: an address of a wallet that was not frozen"]
    assert never_frozen.check_files([tmp_path / "tables.md"], {FROZEN}) == []


def test_the_wording_check_reads_outputs(tmp_path):
    (tmp_path / "ok.json").write_text(
        json.dumps({"note": "A simulated innocent wallet; the Clean version."}), "utf-8"
    )
    (tmp_path / "bad.json").write_text(
        json.dumps({"note": "This wallet is suspicious and safe."}), "utf-8"
    )
    # the deck's slide pages and figures are read too
    (tmp_path / "slide.html").write_text("<h1>The verdict</h1>", "utf-8")
    (tmp_path / "figure.svg").write_text("<svg><text>the best wallets</text></svg>", "utf-8")
    found = wording.scan([tmp_path])
    assert list(found) == [str(tmp_path / "bad.json"), str(tmp_path / "figure.svg")]
    assert found[str(tmp_path / "bad.json")] == ["suspicious", "safe"]
    assert found[str(tmp_path / "figure.svg")] == ["first, only, best"]
    assert wording.main([str(tmp_path / "ok.json")]) == 0


def test_the_rerun_never_fetches_and_waits_for_the_lock():
    names = [
        "trongrid_events",
        "freeze_registry",
        "main_pull",
        "features",
        "p5_tune",
        "p5_graphsage",
        "p5_test",
        "waterfall_steps",
    ]
    assert rerun.plan(names, lock_recorded=False) == [
        "freeze_registry",
        "features",
        "p5_tune",
        "p5_graphsage",
    ]
    assert rerun.plan(names, lock_recorded=True) == [
        "freeze_registry",
        "features",
        "p5_tune",
        "p5_test",
        "waterfall_steps",
    ]
    diff = rerun.compare({"a": "1", "b": "2", "c": "3"}, {"a": "1", "b": "9", "d": "4"})
    assert diff == {"changed": ["b"], "missing": ["c"], "new": ["d"]}


def test_a_file_holding_the_time_of_its_run_is_compared_on_everything_else(tmp_path):
    def parquet(name, **columns):
        path = tmp_path / f"{name}.parquet"
        pl.DataFrame(columns).write_parquet(path)
        return rerun.digest(path)

    first = parquet("a", src=["x", "y"], run_id=["2026-12-05T14:50:37+00:00"] * 2)
    again = parquet("b", src=["x", "y"], run_id=["2026-12-10T17:00:00+00:00"] * 2)
    other = parquet("c", src=["x", "z"], run_id=["2026-12-05T14:50:37+00:00"] * 2)
    assert first == again != other
    assert first.startswith(rerun.WITHOUT_RUN_TIME)
    plain = tmp_path / "plain.parquet"
    pl.DataFrame({"src": ["x"]}).write_parquet(plain)
    assert rerun.digest(plain) == hashlib.sha256(plain.read_bytes()).hexdigest()

    def report(name, **content):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(content), encoding="utf-8")
        return rerun.digest(path)

    two_days = (
        report("d", run_at="2026-12-02", failed=[]),
        report("e", run_at="2026-12-10", failed=[]),
    )
    assert two_days[0] == two_days[1]
    assert report("f", run_at="2026-12-02", failed=[1]) != two_days[0]
    assert report("h", failed=[]) == hashlib.sha256(b'{"failed": []}').hexdigest()


def test_the_rerun_runs_on_the_registry_as_locked_and_puts_the_refreshed_one_back(
    tmp_path, monkeypatch
):
    p1_registry, p1_kg = tmp_path / "registry", tmp_path / "kg"
    lock_registry, lock_kg = tmp_path / "registry-lock", tmp_path / "kg-lock"
    for folder, files in {
        p1_registry: {"summary.json": "refreshed", "wallets.parquet": "refreshed wallets"},
        p1_kg: {"edges.parquet": "refreshed edges", "transfer_edges.parquet": "P4's facts"},
        lock_registry: {"summary.json": "locked", "wallets.parquet": "locked wallets"},
        lock_kg: {"edges.parquet": "locked edges", "nodes.parquet": "locked nodes"},
    }.items():
        folder.mkdir()
        for name, text in files.items():
            (folder / name).write_text(text, encoding="utf-8")
    seen = []
    monkeypatch.setattr(rerun.locked, "ensure", lambda: seen.append("checked"))

    def cut(into):
        into.mkdir(parents=True)
        return into

    monkeypatch.setattr(rerun.locked, "raw_as_locked", cut)

    def read(folder):
        return {p.name: p.read_text(encoding="utf-8") for p in sorted(folder.iterdir())}

    work = tmp_path / "work"
    folders = ((p1_registry, lock_registry), (p1_kg, lock_kg))
    with (
        pytest.raises(RuntimeError, match="a step failed"),
        rerun.on_the_registry_as_locked(work, folders) as config,
    ):
        assert seen == ["checked"]
        assert config == {"ops": {"freeze_registry": {"config": {"raw_dir": str(work / "raw")}}}}
        assert read(p1_registry) == read(lock_registry)
        assert read(p1_kg) == {
            "edges.parquet": "locked edges",
            "nodes.parquet": "locked nodes",
            "transfer_edges.parquet": "P4's facts",
        }
        (p1_registry / "wallets.parquet").write_text("rebuilt", encoding="utf-8")
        raise RuntimeError("a step failed")
    assert read(p1_registry) == {
        "summary.json": "refreshed",
        "wallets.parquet": "refreshed wallets",
    }
    assert read(p1_kg) == {
        "edges.parquet": "refreshed edges",
        "transfer_edges.parquet": "P4's facts",
    }


def test_the_rerun_runs_each_step_with_its_checks_and_a_failed_blocking_check_stops_it():
    import dagster as dg

    ran = []

    @dg.asset
    def first():
        ran.append("first")
        return dg.MaterializeResult()

    @dg.asset(deps=[first])
    def second():
        ran.append("second")
        return dg.MaterializeResult()

    @dg.asset_check(asset=first, blocking=True)
    def first_is_right():
        return dg.AssetCheckResult(passed=False)

    made_up = dg.Definitions(assets=[first, second], asset_checks=[first_is_right])
    result = rerun.run(["first", "second"], {}, made_up)
    assert not result.success
    assert ran == ["first"]


# --- the live service and the trial store -------------------------------------------------------


def test_a_freeze_says_whether_the_wallet_was_on_a_list_before_its_vote(tmp_path):
    public, store = tmp_path / "trial", tmp_path / "trial_store"
    lookup = lists_lookup(public, store)
    assert lookup(LISTED, None) == {"status": "no lists yet"}
    lists.seal(
        [(LISTED, "all")], date(2026, 12, 5), now=utc(2026, 12, 5, 6), public=public, store=store
    )
    (public / "2026-12-05" / "seal.json").write_text(
        json.dumps({"seal_utc": "2026-12-05T08:00:00Z"}), "utf-8"
    )
    vote = int(utc(2026, 12, 12, 8).timestamp() * 1000)
    assert lookup(LISTED, vote) == {
        "status": "on our list",
        "since": "2026-12-05",
        "daysBeforeVote": 7.0,
    }
    early_vote = int(utc(2026, 12, 5, 7).timestamp() * 1000)  # before the seal: does not count
    assert lookup(LISTED, early_vote) == {"status": "not on our lists"}
    assert lookup(OTHER, vote) == {"status": "not on our lists"}
    lists.seal(
        [(OTHER, "all")],
        date(2026, 12, 4),
        rehearsal=True,
        now=utc(2026, 12, 4, 6),
        public=public,
        store=store,
    )
    assert lookup(OTHER, vote) == {"status": "not on our lists"}  # rehearsals never count


def test_reveals_are_sent_once_each_and_pass_the_message_rules(tmp_path):
    public, store = tmp_path / "trial", tmp_path / "trial_store"
    day = date(2026, 12, 5)
    lists.seal([(LISTED, "all")], day, now=utc(2026, 12, 5, 6), public=public, store=store)
    feed = RevealFeed(public)
    assert feed() == []
    reveal(
        day,
        LISTED,
        frozen_at=utc(2026, 12, 12, 9),
        now=utc(2026, 12, 12, 10),
        public=public,
        store=store,
    )
    sent = feed()
    assert len(sent) == 1 and feed() == []
    m = sent[0]
    assert (m["kind"], m["wallet"], m["listDate"]) == ("trial_reveal", LISTED, "2026-12-05")
    assert msg.check(sent) == []
    assert msg.check([{k: v for k, v in m.items() if k != "frozenUtc"}]) != []
