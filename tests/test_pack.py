"""P13: the report tables, the slide inputs and the figures (frostline.qa.pack and figures), on
made-up reports. The addresses here are made up: one stands for a wallet the made-up trial says
Tether froze, the others fill the made-up sealed lists, which never show them. Every call writes
into tmp_path, never into the repository's reports/ or trial/."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime, timedelta

import pytest

from frostline.qa import figures, pack
from frostline.trial import lists
from frostline.tron import hex_to_base58

FROZEN = hex_to_base58(hashlib.sha256(b"p13 pack frozen").hexdigest()[:40])
AGREED = "## 14. Agreement\n\nAgreed by: A, B · Date: 5 December 2026\n"
NOW = datetime(2026, 12, 11, 12, tzinfo=UTC)  # 5 to 10 December are over, with their push hour


def band(value, low, high):
    return {"value": value, "low": low, "high": high}


def listed(n: int, start: int) -> list[tuple[str, str]]:
    return [(hex_to_base58(f"{i:040x}"), "b1") for i in range(start, start + n)]


def sealed_lists(root) -> dict[str, dict]:
    """Live lists sealed on 5 and 7 December, as the sealer writes them, and a rehearsal on 3
    December; the list of 5 December has its seal time, that of 7 December not yet."""
    trial, store = root / "trial", root / "store"
    out = {}
    for d, n in ((date(2026, 12, 5), 3), (date(2026, 12, 7), 2)):
        evening = datetime(d.year, d.month, d.day, 21, tzinfo=UTC)
        out[d.isoformat()] = lists.seal(
            listed(n, 10 * d.day), d, now=evening, public=trial, store=store
        )
    lists.seal(
        listed(2, 300),
        date(2026, 12, 3),
        rehearsal=True,
        now=datetime(2026, 12, 3, 21, tzinfo=UTC),
        public=trial,
        store=store,
    )
    seal = {
        "list_date": "2026-12-05",
        "bitcoin_height": 979001,
        "block_hash": "00" * 32,
        "seal_utc": "2026-12-05T21:30:00Z",
        "sources": ["https://mempool.space/api", "https://blockstream.info/api"],
        "checked": "made up",
    }
    (trial / "2026-12-05" / "seal.json").write_text(json.dumps(seal), encoding="utf-8")
    return out


def made_up_reports(root) -> pack.Sources:
    reports, trial = root / "reports", root / "trial"
    reports.mkdir(parents=True)
    trial.mkdir(parents=True)
    (root / "analysis-lock.md").write_text(AGREED, encoding="utf-8")
    sealed_lists(root)
    files = {
        "p2_benchmark.json": {
            "step_1": {
                "claims": [
                    {"name": "full_auc", "claimed": 0.969, "reproduced": 0.9687,
                     "same_to_three_decimals": True},
                    {"name": "behavioral_f1", "claimed": 0.881, "reproduced": 0.8864,
                     "same_to_three_decimals": False},
                ],
                "auroc": band(0.965, 0.957, 0.973),
                "auprc": band(0.95, 0.939, 0.96),
            },
            "step_2": {
                "removed": ["in_value", "out_value"],
                "auroc": band(0.948, 0.939, 0.958),
                "change_from_step_1": {"auroc": band(-0.017, -0.022, -0.013)},
            },
        },
        "p5_tune.json": {
            "kept_model": {
                "name": "lightgbm",
                "feature_set": "with_balance",
                "params": {"num_leaves": 15},
                "line": 0.9585,
                "lines": {
                    "100": {"line": 0.99, "per_month": 98.0},
                    "500": {"line": 0.97, "per_month": 480.0},
                    "1000": {"line": 0.9585, "per_month": 816.0},
                },
            },
            "tune_replay": {
                "lightgbm": {"per_month": 816.0, "right_per_1000": 6.5, "caught_early": 6,
                             "votes": 363}
            },
            "screen": {"choice": "usdt_7d"},
        },
        "p5_test.json": {
            "check_1_real_by_moment": {
                "7d": {"passed": True, "auroc": band(0.71, 0.66, 0.75),
                       "auroc_single_number": band(0.6, 0.55, 0.65),
                       "difference": band(0.11, 0.05, 0.16), "p_shuffle": 0.001},
                "90d": {"passed": False, "auroc": band(0.62, 0.55, 0.69),
                        "auroc_single_number": band(0.6, 0.53, 0.67)},
            },
            "check_2_better": {
                "passed": False,
                "checklist": {"early_model": 30, "early_baseline": 25,
                              "difference": band(5, -2.0, 11.0)},
                "single_number": {"early_model": 30, "early_baseline": 20,
                                  "difference": band(10, 3.0, 17.0)},
            },
            "check_3_useful": {"passed": False, "at_yield_line": band(-1e-5, -3e-5, 1e-5)},
            "check_4_strong": {"result": {"passed": False, "failed": ["without_listed_wallets"],
                                          "quarters": {"Q1": True, "Q2": True, "Q3": False,
                                                       "Q4": True}}},
            "verdict": {"verdict": "It is real, but no better than a checklist.", "row": 3},
            "test_replay": {"votes": 3000, "caught": 120, "caught_early": 70, "missed_scored": 2000,
                            "missed_set_aside": 500, "missed_not_active": 380,
                            "median_lead_days": 11.5, "per_month": 950.0, "right_per_1000": 37.0},
            "honest_count": {
                "100": {"line": 0.99, "per_month": 99.0, "right": band(96, 62, 131),
                        "early": band(70, 41, 99), "wrong": band(904, 869, 938)},
                "500": None,  # no line set on Tune for this view
                "1000": {"line": 0.9585, "per_month": 950.0, "right": band(37, 30, 45),
                         "early": band(21, 15, 28), "wrong": band(963, 955, 970)},
            },
            "rq1_against_set_b": {"7d": [
                {"feature": "usdt_7d", "value": 0.8, "low": 0.6, "high": 1.0, "q": 0.001,
                 "passes_fdr": True},
                {"feature": "age_days", "value": -0.2, "low": -0.4, "high": 0.0, "q": 0.2,
                 "passes_fdr": False},
            ]},
            "rq2_checklist_by_moment": {"7d": {"auroc": band(0.58, 0.53, 0.63)}},
        },
        "p5_waterfall.json": {
            "cumulative": {"2_on_our_pull": {"auroc": 0.95}, "7a_seven_days": {"auroc": 0.71}},
            "alone": {"3_cut_at_the_vote": {"auroc": 0.9}},
        },
        "p6_freeze_types.json": {
            "types": {"list_range": {
                "ever_frozen": {"wallets": 9000, "lower": 900, "upper": 1800, "lower_share": 0.1,
                                "upper_share": 0.2},
                "still_frozen": {"wallets": 8000, "lower": 700, "upper": 1500,
                                 "lower_share": 0.0875, "upper_share": 0.1875},
            }, "composition": {
                "frozen_wallets": 9000,
                "origin": {"OFAC": 300, "other list": 600, "none of the four lists": 8100},
                "ofac_timing": {"frozen more than a week before listing": 50,
                                "within two days": 250},
                "outcome": {"destroyed": 1000, "released": 900, "still frozen": 7100},
                "released_and_destroyed": 2, "mass_release_of_14_may_2026": 400,
                "regime_changes": [
                    {"from": "2023-12-01", "what": "OFAC auto-freezing begins", "source": "x"},
                    {"from": "2026-03-25", "to": "2026-04-02", "source": "y",
                     "what": "the March–April 2026 wave and its release"},
                ],
                "by_quarter": {
                    "2023Q4": {"freezes": 100, "origin": {"OFAC": 10, "none of the four lists": 90},
                               "outcome": {"still frozen": 100}},
                    "2026Q2": {"freezes": 50, "origin": {"other list": 5,
                                                         "none of the four lists": 45},
                               "outcome": {"released": 20, "still frozen": 30}},
                },
            }},
            "grid_test": {"origin": {"moment": "7d", "grid": {
                "OFAC": {"learn_wallets": 300, "test": {"OFAC": 0.8, "other list": 0.6,
                                                        "all": 0.65}},
                "other list": {"learn_wallets": 200, "test": {"OFAC": None, "other list": 0.7,
                                                              "all": 0.66}},
                "all": {"learn_wallets": 3000, "test": {"OFAC": 0.75, "other list": 0.7,
                                                        "all": 0.72}},
            }, "leave_one_out": {
                "OFAC": {"learn_wallets_without": 2700, "auroc_on_type_without_it": 0.71,
                         "auroc_on_type_with_all": 0.75, "auroc_on_all_without_it": 0.7,
                         "auroc_on_all_with_all": 0.72},
            }}, "outcome": {"moment": "7d", "grid": {
                "destroyed": {"learn_wallets": 900, "test": {"destroyed": 0.8, "released": 0.62,
                                                             "all": 0.7}},
                "released": {"learn_wallets": 120, "test": {"destroyed": 0.66, "released": 0.6,
                                                            "all": 0.64}},
                "all": {"learn_wallets": 3000, "test": {"destroyed": 0.78, "released": 0.68,
                                                        "all": 0.72}},
            }}},
            "court_test": {"court_wallets": 640, "with_real_transfers": 317,
                           "active_on_or_after_1_july_2024": 201,
                           "first_seen_on_or_after_1_july_2024": 129, "splits": ["test"],
                           "months_scored": 3, "comparison_rows": 3, "survivors": 3,
                           "claim": False, "auroc": 0.56, "auroc_95": [0.0, 1.0]},
        },
        "p7_cost_to_frame.json": {"cost_to_frame_test": {
            "targets_drawn": 200,
            "framed_share": {
                v: {"any family": dict(zip(pack.BUDGETS, shares, strict=True))}
                for v, shares in (("Full", (0.0, 0.1, 0.3, 0.6, 0.8)),
                                  ("Clean", (0.0, 0.02, 0.06, 0.2, 0.5)),
                                  ("Owner-only", (0.0, 0.0, 0.015, 0.05, 0.1)))
            },
            "median_cost_usdt": {"Full": {"any family": 140.0},
                                 "Clean": {"any family": "not reached with 10,000 USDT"},
                                 "Owner-only": {"any family": "not reached with 10,000 USDT"}},
            "versions": {"Full": {"line": 0.9585, "recall_at_line": 0.2},
                         "Clean": {"line": 0.9546, "recall_at_line": 0.18},
                         "Owner-only": {"line": 0.9726, "recall_at_line": 0.15}},
            "success_test": {"Clean": {"cut_at_100_usdt": 0.8, "halved": True, "recall_loss": 0.02},
                             "Owner-only": {"cut_at_100_usdt": 0.95, "halved": True,
                                            "recall_loss": 0.05}},
            "meter": {"payment_usdt": 10, "median_score": {"Full": [0.1, 0.3, 0.5],
                                                           "Clean": [0.1, 0.1, 0.1],
                                                           "Owner-only": [0.2, 0.2, 0.2]}},
        }},
        "p8_networks.json": {"test": {
            "red_flags": {"flags": {
                "rapid passthrough (A3)": {"annex_a": "A3", "later_frozen_share": 0.3,
                                           "set_b_share": 0.1, "odds_ratio": 3.8,
                                           "odds_ratio_95": [2.1, 6.0]},
                "round amounts (A7)": {"annex_a": "A7", "later_frozen_share": 0.2,
                                       "set_b_share": 0.2, "odds_ratio": 1.0,
                                       "odds_ratio_95": [0.7, 1.4]},
            }},
            "network": {"campaign_test": {"communities": 40, "batches": 120, "ari": 0.21,
                                          "p": 0.001}},
        }},
        "p8_offramp.json": {"test": {
            "all": {"wallets": 2000, "usdt": 5e7, "by_value": {"lower": 0.3, "upper": 0.55,
                                                                "unlabelled": 0.45},
                    "by_wallet": {"lower": 0.2, "upper": 0.4}},
            "ten_largest": {"wallets": 10, "usdt": 3e7, "by_value": {"lower": 0.5, "upper": 0.7}},
            "the_rest": {"wallets": 1990, "usdt": 2e7, "by_value": {"lower": 0.1, "upper": 0.3}},
            "cannot_say": "country, owner, payout, or whether a deposit was paid out",
        }},
        "p5_heldout.json": {
            "days": {"first": "2026-11-01", "last": "2026-12-04", "count": 34},
            "lock_day": "2026-12-05",
            "census": {"built_utc": "2026-12-08T10:00:00+00:00",
                       "last_event_utc": "2026-12-08T09:12:00+00:00", "wallets": 9800,
                       "wallets_sha256": "ab" * 32, "wallets_outside_the_fixed_seed_list": 420},
            "kept_model": {"name": "lightgbm", "feature_set": "with_balance", "line": 0.9585},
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
            "screen": {"usdt_7d": {"warnings_kept": 80, "right_kept": 5, "warnings": 700,
                                   "right": 28},
                       "transfers_7d": {"warnings_kept": 60, "right_kept": 3, "warnings": 700,
                                        "right": 28}},
            "statement": "A made-up statement: the counts are small and their intervals wide.",
            "scored_utc": "2026-12-08T12:00:00+00:00",
        },
        "p5_screen_test.json": {
            "kept_model": {"name": "lightgbm", "feature_set": "with_balance", "line": 0.9585},
            "days": {"first": "2026-01-01", "last": "2026-10-31", "count": 304},
            "screen_cap_per_day": 3000,
            "screen_number": "usdt_7d",
            "screen": {"usdt_7d": {"warnings_kept": 40, "right_kept": 2, "warnings": 900,
                                   "right": 48},
                       "transfers_7d": {"warnings_kept": 25, "right_kept": 1, "warnings": 900,
                                        "right": 48}},
            "test_replay": {"votes": 3000, "per_month": 950.0},
            "statement": "A made-up statement: counts only.",
        },
    }  # fmt: skip
    for name, body in files.items():
        (reports / name).write_text(json.dumps(body), encoding="utf-8")
    summary = {
        "kind": "demonstration",
        "label": "so far",
        "lists": [{"list_date": "2026-12-05", "size": 3, "bitcoin_height": 979001,
                   "seal_utc": "2026-12-05T21:30:00Z", "days_elapsed": 5.6, "window": "open",
                   "hits_so_far": 1, "early_hits_so_far": 0, "wrong": None, "pending": 2,
                   "voted_before_seal": 0}],
        "lists_waiting_for_seal_time": ["2026-12-07"],
        "votes": {"after_first_seal": 40, "caught": 1, "caught_early": 0, "missed": 30,
                  "set_aside": 9},
        "frozen_hits": [{"wallet": FROZEN, "list_date": "2026-12-05", "lead_days": 3.0}],
    }  # fmt: skip
    (trial / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    return pack.Sources(reports=reports, trial=trial, lock=root / "analysis-lock.md", now=NOW)


def section(text: str, number: int) -> str:
    """One table's part of tables.md."""
    start = text.index(f"## Table {number}. ")
    end = text.find("## Table ", start + 1)
    return text[start : end if end >= 0 else None]


def test_before_any_result_every_table_says_what_it_waits_for(tmp_path):
    sources = pack.Sources(
        reports=tmp_path / "reports", trial=tmp_path / "trial", lock=tmp_path / "lock.md"
    )
    ts = pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    assert len(ts) == len(pack.BUILDERS) and all(t.missing for t in ts)
    tables = (tmp_path / "tables.md").read_text(encoding="utf-8")
    slides = (tmp_path / "slides.md").read_text(encoding="utf-8")
    assert tables.count("## Table ") == len(pack.BUILDERS)
    assert tables.count(pack.LOCK) == 8  # P5 to P7 on the Test months
    assert tables.count(pack.P8_TEST) == 2  # Tables 12 and 13: P8's Test step (K2)
    assert tables.count(pack.HELD_OUT) == 1  # Table 15: the held-out check (K3)
    assert "No live list yet" in section(tables, 14)
    assert slides.count("## Slide ") == len(pack.SLIDE_PLAN)
    assert slides.count(pack.STANDARD) == len(pack.SLIDE_PLAN)
    on_a_slide = {n for _, numbers in pack.SLIDE_PLAN for n in numbers}
    assert on_a_slide == set(range(1, len(pack.BUILDERS) + 1))  # every table reaches a slide


def test_made_up_reports_fill_every_table_with_their_numbers(tmp_path):
    sources = made_up_reports(tmp_path)
    ts = pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    assert [t.number for t in ts if t.missing] == []
    tables = (tmp_path / "tables.md").read_text(encoding="utf-8")
    slides = (tmp_path / "slides.md").read_text(encoding="utf-8")
    assert "| full AUC | 0.969 | 0.9687 | yes |" in tables
    assert "| Line for 100 warnings a month | 0.9900 (98 a month on Tune) |" in tables
    assert "| Verdict | It is real, but no better than a checklist. |  |" in tables
    assert (
        "| 7 days | 0.710 (0.660 to 0.750) | 0.600 (0.550 to 0.650) | 0.580 (0.530 to 0.630) |"
        in tables
    )
    # Scene 5's views: the one without a Tune line is left out.
    assert "| 100 a month | 0.9900 | 99 | 96.0 (62.0 to 131.0) |" in tables
    assert "500 a month" not in tables
    assert "not reached with 10,000 USDT" in tables
    assert "| Ever frozen | 9,000 | 900 (10.0%) | 1,800 (20.0%) |" in tables
    assert "1 of 2 red flags are more common in later-frozen wallets" in slides
    assert "- 2 lists published, from 5 December to 7 December. (Table 14)" in slides
    assert "- 1 hit and 0 early hits, so far. (Table 14)" in slides
    assert (
        "- The held-out days, 2026-11-01 to 2026-12-04, scored once after the lock: 40.0 (20.0 to "
        "60.0) right per 1,000 judged warnings; 7 of 310 public votes caught early. (Table 15)"
    ) in slides
    # Every slide carries the standard sentence, and no slide names a wallet.
    assert slides.count(pack.STANDARD) == len(pack.SLIDE_PLAN)
    assert FROZEN not in tables and FROZEN not in slides


def test_the_cost_to_frame_gives_each_cut_and_recall_in_plain_words(tmp_path):
    sources = made_up_reports(tmp_path)
    pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    table = section((tmp_path / "tables.md").read_text(encoding="utf-8"), 11)
    slides = (tmp_path / "slides.md").read_text(encoding="utf-8")
    assert (
        "Clean: at 100 USDT it pushes 6.0% of comparison wallets over its line, against 30.0% for "
        "Full: a cut of 80.0% of Full's share. Its recall at its line is 18.0%, 2.0 points below "
        "Full's 20.0%."
    ) in table
    assert (
        "Plan 5.3's test of success, a cut of at least half at 100 USDT, is met by Clean and "
        "Owner-only."
    ) in table
    assert (
        "Scene 7's meter: with 2 planted payments of 10 USDT each, the median score of the "
        "comparison wallets drawn goes from 0.1000 to 0.5000 in Full (its line 0.9585), stays at "
        "0.1000 in Clean (its line 0.9546) and stays at 0.2000 in Owner-only (its line 0.9726)."
    ) in table
    assert (
        "- In the simulation, at 100 USDT planted payments pushed 30.0% of the comparison wallets "
        "over the Full version's line, 6.0% over the Clean version's and 1.5% over the Owner-only "
        "version's. (Table 11)"
    ) in slides
    assert "- Recall at each version's line: Full 20.0%, Clean 18.0%, Owner-only 15.0%." in slides


def test_the_cost_to_frame_says_so_plainly_when_no_wallet_is_pushed_over(tmp_path):
    """As on the Test months (5 December): no comparison wallet is pushed over in any version, so
    there is no cut to give, and a version may keep more recall than Full."""
    sources = made_up_reports(tmp_path)
    path = sources.reports / "p7_cost_to_frame.json"
    body = json.loads(path.read_text(encoding="utf-8"))
    test = body["cost_to_frame_test"]
    nothing = "not reached with 10,000 USDT"
    test["framed_share"] = {
        v: {"any family": dict.fromkeys(pack.BUDGETS, 0.0)} for v in pack.VERSIONS
    }
    test["median_cost_usdt"] = {v: {"any family": nothing} for v in pack.VERSIONS}
    for v, recall in (("Full", 0.00787), ("Clean", 0.00885), ("Owner-only", 0.0)):
        test["versions"][v]["recall_at_line"] = recall
    test["success_test"] = {
        "Clean": {"cut_at_100_usdt": None, "halved": None, "recall_loss": -0.00098},
        "Owner-only": {"cut_at_100_usdt": None, "halved": None, "recall_loss": 0.00787},
    }
    path.write_text(json.dumps(body), encoding="utf-8")
    pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    table = section((tmp_path / "tables.md").read_text(encoding="utf-8"), 11)
    slides = (tmp_path / "slides.md").read_text(encoding="utf-8")
    nothing_to_cut = (
        "at 100 USDT no comparison wallet is pushed over its line or over Full's, so there is "
        "nothing to cut."
    )
    assert (
        f"Clean: {nothing_to_cut} Its recall at its line is 0.9%, 0.1 points above Full's 0.8%."
    ) in table
    assert (
        f"Owner-only: {nothing_to_cut} Its recall at its line is 0.0%, 0.8 points below Full's "
        "0.8%."
    ) in table
    assert "is not reached: Full pushes no comparison wallet over at 100 USDT" in table
    assert "by –" not in table and "gives up" not in table and "-0." not in table
    assert (
        "- In the simulation, planted payments of up to 10,000 USDT pushed none of the 200 "
        "comparison wallets drawn over the line, in any of the three versions. (Table 11)"
    ) in slides
    assert "by –" not in slides


def test_the_live_lists_show_every_day_from_the_lock_with_its_list_or_no_list(tmp_path):
    sources = made_up_reports(tmp_path)
    roots = {
        d: json.loads((sources.trial / d / "root.json").read_text(encoding="utf-8"))["root"]
        for d in ("2026-12-05", "2026-12-07")
    }
    pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    tables = (tmp_path / "tables.md").read_text(encoding="utf-8")
    table = section(tables, 14)
    slides = (tmp_path / "slides.md").read_text(encoding="utf-8")
    five, seven = roots["2026-12-05"][:16], roots["2026-12-07"][:16]
    assert f"| 2026-12-05 | Published | `{five}…` | 979001 | 3 | 5.6 | 1 | 0 |" in table
    assert "| 2026-12-06 | No list | – | – | – | – | – | – |" in table
    assert f"| 2026-12-07 | Published | `{seven}…` | pending | 2 | – | – | – |" in table
    for d in (8, 9, 10):
        assert f"| 2026-12-{d:02d} | No list |" in table
    # 11 December is not over; the rehearsal of 3 December is not a live list.
    assert "2026-12-11" not in table and "2026-12-03" not in tables
    assert "Judged once the Bitcoin block that sets the seal time is known: 2026-12-07." in table
    assert "Totals so far: 40 public votes after the earliest seal; caught 1," in table
    assert (
        "- No list on 6, 8, 9 and 10 December: a day without a published root is a day without "
        "a list, never filled in later. (Table 14)"
    ) in slides
    assert (
        '- With the Test verdict "It is real, but no better than a checklist.", the lists are '
        "shown as a demonstration of the method, not a trial (6.9). (Table 14)"
    ) in slides
    # The files read are named with their SHA-256, the seal not fetched yet as not written.
    assert "- `trial/2026-12-05/seal.json`: SHA-256 `" in tables
    assert "- `trial/2026-12-07/seal.json`: not written yet" in tables
    assert "- `docs/analysis-lock.md`: SHA-256 `" in tables


def test_with_the_trial_verdict_the_lists_are_the_live_trial(tmp_path):
    sources = made_up_reports(tmp_path)
    path = sources.reports / "p5_test.json"
    body = json.loads(path.read_text(encoding="utf-8"))
    body["verdict"] = {"verdict": "Useful early warning.", "row": 1}
    path.write_text(json.dumps(body), encoding="utf-8")
    assert pack.live_trial(sources).headline[-1] == (
        'With the Test verdict "Useful early warning.", the lists are the live trial (6.9).'
    )
    path.unlink()
    assert pack.live_trial(sources).headline[-1].startswith("The Test verdict is pending")


def test_a_day_counts_without_a_list_once_it_is_over_with_the_hour_to_push_its_root(tmp_path):
    lock = tmp_path / "analysis-lock.md"
    lock.write_text(AGREED, encoding="utf-8")

    def days(*moment):
        now = datetime(*moment, tzinfo=UTC)
        return pack.Sources(tmp_path / "reports", tmp_path / "trial", lock, now).list_days()

    assert days(2026, 12, 5, 23) == []
    assert days(2026, 12, 6, 0, 59) == []  # a root sealed late on 5 December may still come
    assert days(2026, 12, 6, 1) == [date(2026, 12, 5)]
    assert days(2026, 12, 20) == [date(2026, 12, 5) + timedelta(days=i) for i in range(10)]
    lock.write_text("Agreed by: ____ (names) · Date: ____\n", encoding="utf-8")
    assert days(2026, 12, 20) == []  # before the lock is agreed, no day is missed


def test_the_held_out_table_reads_its_report(tmp_path):
    sources = made_up_reports(tmp_path)
    pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    table = section((tmp_path / "tables.md").read_text(encoding="utf-8"), 15)
    for row in (
        "| Held-out days | 2026-11-01 to 2026-12-04 (34 days) |",
        "| Kept model and line | lightgbm on with_balance, line 0.9585 |",
        "| Census date (the registry copy the check judges with) | 2026-12-08 10:00 UTC |",
        "| Right per 1,000 judged warnings | 40.0 (20.0 to 60.0) |",
        "| Caught early: warned at least 7 days before | 7 |",
        "| Of them right so far | 9 |",
        "| Of them scored on that run | 90 |",
        "| Of them at or above the line on that run | 6 |",
        "| Warnings the live screen (usdt_7d) would keep | 80 of 700; right: 5 of 28 |",
    ):
        assert row in table, row
    assert "A made-up statement: the counts are small and their intervals wide." in table
    assert "ab" * 32 not in table  # the census file's SHA-256 is the report's, not the table's

    path = sources.reports / "p5_heldout.json"
    body = json.loads(path.read_text(encoding="utf-8"))
    body["honest_count"] = {"warnings_judged": 0, "right": None, "early": None, "wrong": None}
    path.write_text(json.dumps(body), encoding="utf-8")
    t = pack.heldout(sources)
    assert ["Right per 1,000 judged warnings", "–"] in t.rows
    assert "no warning had its 30 days end inside them" in t.headline[0]


def test_the_test_replay_table_shows_what_the_live_screen_would_keep(tmp_path):
    """GS13 (lock, section 6): the Test replay's warnings that the locked screen would keep, at
    the screen number the Tune step chose, and nothing once the count is not written."""
    sources = made_up_reports(tmp_path)
    t = pack.replay_counts(sources)
    assert ["Warnings the live screen (usdt_7d) would keep", "40 of 900; right: 2 of 48"] in t.rows
    assert any("the 3,000 wallets that moved the most USDT" in note for note in t.notes)
    assert t.headline[-1] == (
        "Of the 48 later-frozen wallets the replay warned in the 30 days before their vote, the "
        "live screen (usdt_7d, 3,000 wallets a day) would have kept 2."
    )
    (sources.reports / "p5_screen_test.json").unlink()
    t = pack.replay_counts(sources)
    assert not any(row[0].startswith("Warnings the live screen") for row in t.rows)
    assert t.notes == [] and len(t.headline) == 1


def test_the_range_table_gives_the_freezes_by_type_and_by_quarter(tmp_path):
    sources = made_up_reports(tmp_path)
    pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    table = section((tmp_path / "tables.md").read_text(encoding="utf-8"), 9)
    slides = (tmp_path / "slides.md").read_text(encoding="utf-8")
    # The range's note stays under the range, before the grids that follow it.
    assert table.index("Lower: on a list") < table.index("Every wallet ever frozen (9,000)")
    assert "| origin: none of the four lists | 8,100 | 90.0% |" in table
    assert "| outcome: still frozen | 7,100 | 78.9% |" in table
    assert "counts as destroyed (2 wallets). 400 wallets were released" in table
    assert table.index("| within two days | 250 |") < table.index("| frozen more than a week")
    assert "| 2023Q4 | 100 | 10 | 0 | 90 | 0 | 0 | 100 | OFAC auto-freezing begins |" in table
    # The wave runs from March into April: it is named in both quarters it touches, and its
    # first quarter is shown although no wallet was first frozen in it.
    assert "| 2026Q1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | the March–April 2026 wave" in table
    assert "| 2026Q2 | 50 | 0 | 5 | 45 | 0 | 20 | 30 | the March–April 2026 wave" in table
    assert table.index("| 2023Q4 |") < table.index("| 2026Q1 |") < table.index("| 2026Q2 |")
    assert (
        "- Of 9,000 wallets ever frozen, 300 are on the OFAC list, 600 on another list and 8,100 "
        "on none of the four lists; 7,100 are still frozen. (Table 9)"
    ) in slides


def test_the_type_table_gives_both_grids_leave_one_out_and_the_court_test(tmp_path):
    sources = made_up_reports(tmp_path)
    pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    table = section((tmp_path / "tables.md").read_text(encoding="utf-8"), 10)
    slides = (tmp_path / "slides.md").read_text(encoding="utf-8")
    assert "| Learn on an origin, then test on | OFAC | other list | all |" in table
    assert "| Learn on an outcome, then test on | destroyed | released | all |" in table
    assert "| released (120 wallets) | 0.660 | 0.600 | 0.640 |" in table
    assert "| origin: OFAC | 2,700 | 0.710 | 0.750 | 0.700 | 0.720 |" in table
    # P6's grid scores the later-frozen wallets against Set A at its weights, not Set B, at the
    # moment its report names; the headlines say so too.
    assert "Each AUROC is at 7 days before the vote: the later-frozen wallets" in table
    assert "against Set A, the population sample" in table and "Set B is not used" in table
    assert (
        "- Learned on every origin and tested on each, AUROC against Set A (the population sample)"
        " at 7 days before the vote ranges from 0.700 to 0.750 across the 2 origins in the Test "
        "months. (Table 10)"
    ) in slides
    # 3 survivors are fewer than plan 5.2 asks: a description, with no AUROC.
    assert "| Wallets named in the Taiwanese court labels | 640 |" in table
    assert "| With a real transfer in the main pull | 317 |" in table
    assert "| Surviving cleaning and matching in the Test months | 3 |" in table
    assert "| AUROC | not reported: no claim |" in table
    assert "3 surviving wallets are fewer than the 150 the plan asks" in table
    assert "0.560" not in table
    assert "from 0.680 to 0.780 across the 2 outcomes in the Test months. (Table 10)" in slides
    assert "- The court-label test makes no claim: 3 court-named wallets" in slides

    p6 = sources.reports / "p6_freeze_types.json"
    body = json.loads(p6.read_text(encoding="utf-8"))
    body["court_test"] |= {"survivors": 160, "claim": True, "auroc": 0.6, "auroc_95": [0.5, 0.7]}
    p6.write_text(json.dumps(body), encoding="utf-8")
    pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    table = section((tmp_path / "tables.md").read_text(encoding="utf-8"), 10)
    assert "| AUROC | 0.600 (0.500 to 0.700) |" in table
    assert "The 95% band comes from resampling court wallets." in table
    assert "makes no claim" not in (tmp_path / "slides.md").read_text(encoding="utf-8")

    del body["court_test"]
    p6.write_text(json.dumps(body), encoding="utf-8")
    pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    table = section((tmp_path / "tables.md").read_text(encoding="utf-8"), 10)
    assert "The court-label test (plan 5.2, step 4) has not run on the Test months yet." in table

    # A report that names no moment, or one per grid that differ: no moment is claimed.
    del body["grid_test"]["outcome"]["moment"]
    p6.write_text(json.dumps(body), encoding="utf-8")
    pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    table = section((tmp_path / "tables.md").read_text(encoding="utf-8"), 10)
    slides = (tmp_path / "slides.md").read_text(encoding="utf-8")
    assert "Each AUROC: the later-frozen wallets" in table and "7 days" not in table
    assert "(the population sample) ranges from 0.680 to 0.780 across the 2 outcomes" in slides
    assert "(the population sample) at 7 days before the vote ranges from 0.700" in slides


def test_the_red_flags_table_adds_the_service_flags_and_says_which_cannot_be_tested(tmp_path):
    sources = made_up_reports(tmp_path)
    networks = sources.reports / "p8_networks.json"
    body = json.loads(networks.read_text(encoding="utf-8"))
    body["test"]["red_flags"]["service_flags"] = {
        "list_f": {"bridge": 5, "swap": 10},
        "flags": {
            "A3": {"annex_a": "A3", "rule": "Transfers both to and from a labelled exchange",
                   "not_testable": "list F names no exchange"},
            "A8": {"annex_a": "A8", "rule": "A transfer with a bridge in the 30 days before t",
                   "later_frozen_share": 0.05, "set_b_share": 0.01, "odds_ratio": 5.2,
                   "odds_ratio_95": [1.9, 14.0]},
        },
    }  # fmt: skip
    networks.write_text(json.dumps(body), encoding="utf-8")
    pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    tables = (tmp_path / "tables.md").read_text(encoding="utf-8")
    slides = (tmp_path / "slides.md").read_text(encoding="utf-8")
    assert (
        "| A transfer with a bridge in the 30 days before t (list F) | A8 | 5.0% | 1.0% |" in tables
    )
    assert "A3 (Transfers both to and from a labelled exchange): not testable" in tables
    assert "Service labels from list F (5 bridge, 10 swap)" in tables
    assert "2 of 3 red flags are more common in later-frozen wallets" in slides


def test_writing_stops_on_a_banned_word_or_a_full_address(tmp_path):
    sources = made_up_reports(tmp_path)
    networks = sources.reports / "p8_networks.json"
    body = json.loads(networks.read_text(encoding="utf-8"))
    flags = body["test"]["red_flags"]["flags"]
    flags["a suspicious pattern (A9)"] = flags.pop("round amounts (A7)")
    networks.write_text(json.dumps(body), encoding="utf-8")
    with pytest.raises(ValueError, match="banned words"):
        pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    assert not (tmp_path / "tables.md").exists() and not (tmp_path / "slides.md").exists()

    sources = made_up_reports(tmp_path / "again")
    types = sources.reports / "p6_freeze_types.json"
    body = json.loads(types.read_text(encoding="utf-8"))
    grid = body["grid_test"]["origin"]["grid"]
    grid[FROZEN] = grid.pop("other list")
    types.write_text(json.dumps(body), encoding="utf-8")
    with pytest.raises(ValueError, match="full address"):
        pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")


def test_the_standard_sentence_is_the_one_the_test_report_carries():
    from frostline.models import p5

    assert pack.STANDARD == p5.STATEMENT


def test_before_any_result_no_figure_is_drawn(tmp_path):
    sources = pack.Sources(reports=tmp_path / "reports", trial=tmp_path / "trial")
    pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    assert not (tmp_path / "figures").exists()


def test_each_table_with_a_report_gets_its_figure_and_a_rerun_gives_the_same_files(tmp_path):
    sources = made_up_reports(tmp_path)
    out = tmp_path / "figures"
    ts = pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", out)
    drawn = {t.number: t.figure for t in ts if t.figure}
    assert drawn == {
        number: f"reports/figures/{name}.png" for name, (number, _, _) in figures.FIGURES.items()
    }
    files = sorted(out.iterdir())
    assert [f.name for f in files] == sorted(f"{name}.png" for name in figures.FIGURES)
    assert all(f.read_bytes().startswith(b"\x89PNG") for f in files)
    tables = (tmp_path / "tables.md").read_text(encoding="utf-8")
    slides = (tmp_path / "slides.md").read_text(encoding="utf-8")
    assert "Figure: `reports/figures/lead_times.png`." in tables
    assert "- Figure for this slide: `reports/figures/honest_count.png` (Table 6)" in slides
    first = {f.name: f.read_bytes() for f in files}
    pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", out)
    assert {f.name: f.read_bytes() for f in sorted(out.iterdir())} == first


def test_close_bounds_of_a_range_keep_their_labels_apart():
    """Bounds three points apart, as P6's list range on 3 December (7.5% and 10.6%), print side
    by side with one decimal, as in Table 9, not over each other."""
    fig = figures.rq4_range(
        {"types": {"list_range": {"ever_frozen": {"lower_share": 0.075, "upper_share": 0.106}}}}
    )
    fig.canvas.draw()
    labels = [t for t in fig.axes[0].texts if t.get_text().endswith("%")]
    assert [t.get_text() for t in labels] == ["7.5%", "10.6%"]
    lower, upper = (t.get_window_extent() for t in labels)
    assert lower.x1 <= upper.x0


def test_a_figure_with_a_banned_word_or_text_off_the_page_is_refused():
    fig, _ = figures._frame("A suspicious title")
    with pytest.raises(ValueError, match="banned words"):
        figures.check(fig, "made-up figure")
    fig, _ = figures._frame("A title " + "far too long for the page " * 6)
    with pytest.raises(ValueError, match="runs off the figure"):
        figures.check(fig, "made-up figure")
    fig, _ = figures._frame("A fine title")
    figures.check(fig, "made-up figure")
