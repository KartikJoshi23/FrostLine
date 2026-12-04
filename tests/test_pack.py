"""P13: the report tables, the slide inputs and the figures (frostline.qa.pack and figures), on
made-up reports. The one address here is made up, and stands for a wallet the made-up trial says
Tether froze. Every call writes into tmp_path, never into the repository's reports/."""

from __future__ import annotations

import hashlib
import json

import pytest

from frostline.qa import figures, pack
from frostline.tron import hex_to_base58

FROZEN = hex_to_base58(hashlib.sha256(b"p13 pack frozen").hexdigest()[:40])


def band(value, low, high):
    return {"value": value, "low": low, "high": high}


def made_up_reports(root) -> pack.Sources:
    reports, trial = root / "reports", root / "trial"
    reports.mkdir(parents=True)
    trial.mkdir(parents=True)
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
            }},
            "grid_test": {"origin": {"grid": {
                "OFAC": {"learn_wallets": 300, "test": {"OFAC": 0.8, "other list": 0.6,
                                                        "all": 0.65}},
                "other list": {"learn_wallets": 200, "test": {"OFAC": None, "other list": 0.7,
                                                              "all": 0.66}},
                "all": {"learn_wallets": 3000, "test": {"OFAC": 0.75, "other list": 0.7,
                                                        "all": 0.72}},
            }}},
        },
        "p7_cost_to_frame.json": {"cost_to_frame_test": {
            "framed_share": {v: {"any family": dict(zip(pack.BUDGETS, (0.0, 0.1, 0.3, 0.6, 0.8),
                                                        strict=True))}
                             for v in pack.VERSIONS},
            "median_cost_usdt": {"Full": {"any family": 140.0},
                                 "Clean": {"any family": "not reached with 10,000 USDT"},
                                 "Owner-only": {"any family": "not reached with 10,000 USDT"}},
            "versions": {v: {"recall_at_line": 0.2} for v in pack.VERSIONS},
            "success_test": {"Clean": {"cut_at_100_usdt": 0.8, "recall_loss": 0.02},
                             "Owner-only": {"cut_at_100_usdt": 0.95, "recall_loss": 0.05}},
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
    }  # fmt: skip
    for name, body in files.items():
        (reports / name).write_text(json.dumps(body), encoding="utf-8")
    summary = {
        "label": "so far",
        "lists": [{"list_date": "2026-12-05", "size": 1000, "days_elapsed": 6.0, "hits_so_far": 1,
                   "early_hits_so_far": 0}],
        "votes": {"after_first_seal": 40, "caught": 1, "caught_early": 0, "missed": 30,
                  "set_aside": 9},
        "frozen_hits": [{"wallet": FROZEN, "list_date": "2026-12-05", "lead_days": 3.0}],
    }  # fmt: skip
    (trial / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    return pack.Sources(reports=reports, trial=trial)


def test_before_any_result_every_table_says_what_it_waits_for(tmp_path):
    sources = pack.Sources(reports=tmp_path / "reports", trial=tmp_path / "trial")
    ts = pack.write(sources, tmp_path / "tables.md", tmp_path / "slides.md", tmp_path / "figures")
    assert len(ts) == len(pack.BUILDERS) and all(t.missing for t in ts)
    tables = (tmp_path / "tables.md").read_text(encoding="utf-8")
    slides = (tmp_path / "slides.md").read_text(encoding="utf-8")
    assert tables.count("## Table ") == len(pack.BUILDERS)
    assert tables.count(pack.LOCK) == 9  # the tables of the Test months
    assert slides.count("## Slide ") == len(pack.SLIDE_PLAN)
    assert slides.count(pack.STANDARD) == len(pack.SLIDE_PLAN)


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
    assert "- 1 list sealed; 1 hit and 0 early hits, so far. (Table 14)" in slides
    # Every slide carries the standard sentence, and no slide names a wallet.
    assert slides.count(pack.STANDARD) == len(pack.SLIDE_PLAN)
    assert FROZEN not in tables and FROZEN not in slides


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
