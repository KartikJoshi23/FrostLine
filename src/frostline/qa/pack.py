"""P13: the report tables and the slide inputs (plan 9.2, P13; 9.4, stage 3; 13.1, row 10).

    uv run python -m frostline.qa.pack     # reports/tables.md, reports/slide_inputs.md, figures

Every number is read from a report an earlier step wrote (reports/*.json, trial/summary.json), and
each table names its file and keys; nothing here is computed beyond rounding, shares and sorting.
A table whose report does not exist yet says so and what it waits for, so the pack can be rebuilt
at any time and fills in as the steps run. Results of the Test months come only from
p5_test.json, p5_waterfall.json and the "test" parts of the P6 to P8 reports, which exist only
after the analysis lock (6.6); what the Tune months fixed before the lock is shown apart, as what
it is.

The outputs hold aggregates only. Writing stops if a text holds a full address (10.1, rule 4) or a
banned word (10.2), with the checks the rest of P13 uses, so the pack never holds what the wording
and never-frozen checks would reject.

The slide inputs are a plain document for NotebookLM (13.1, row 10): one section per message, its
numbers with their table, the standard sentence on every section, and the terms of 10.2 to use.
The figures (frostline.qa.figures) go to reports/figures/, one for each table whose report exists
and whose numbers draw well; each table names its figure, and each slide lists the figures for it.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from frostline.config import ROOT
from frostline.qa.never_frozen import ADDRESS
from frostline.qa.wording import banned_words

REPORTS = ROOT / "reports"
TRIAL = ROOT / "trial"
TABLES = REPORTS / "tables.md"
SLIDES = REPORTS / "slide_inputs.md"
FIGURES = REPORTS / "figures"
STANDARD = (
    "A freeze is an issuer decision. This score measures resemblance to wallets frozen in the "
    "past. It is not evidence of wrongdoing."
)
LOCK = "Not run yet: it waits for the analysis lock (plan 6.6)."
MOMENTS = ("90d", "60d", "30d", "14d", "7d", "3d", "1d", "1h")
LABEL = {
    "90d": "90 days",
    "60d": "60 days",
    "30d": "30 days",
    "14d": "14 days",
    "7d": "7 days",
    "3d": "3 days",
    "1d": "1 day",
    "1h": "1 hour",
}
VIEWS = ("100", "500", "1000")
VERSIONS = ("Full", "Clean", "Owner-only")
BUDGETS = ("fees only", "10 USDT", "100 USDT", "1,000 USDT", "10,000 USDT")
TOP_FEATURES = 10
READ = (
    "reports/p2_benchmark.json",
    "reports/p5_tune.json",
    "reports/p5_test.json",
    "reports/p5_waterfall.json",
    "reports/p6_freeze_types.json",
    "reports/p7_cost_to_frame.json",
    "reports/p8_networks.json",
    "reports/p8_offramp.json",
    "trial/summary.json",
)
SAY = (  # plan 10.2, the "Say" column
    "later-frozen wallet; wallet Tether froze on [date]",
    "resembles wallets that were later frozen",
    "resemblance score, percentile",
    "comparison wallet; not frozen at that time",
    "released by the issuer",
    "appears to reach a service labelled as an exchange",
    "on our sealed list since [date]",
    "a public vote to freeze started",
    "we found no published tool that does all of these",
    "not enough history to score",
)
WATERFALL = {
    "2_on_our_pull": "2. The anchor: the authors' features and cut, on our own pull",
    "3_cut_at_the_vote": "3. Cut at the public vote (S minus 1 hour)",
    "4_cleaning": "4. Our cleaning instead of the dust rule",
    "5a_set_a": "5a. Comparison wallets from Set A",
    "5b_set_b": "5b. Comparison wallets from Set B",
    "6_batch_cap": "6. Each batch's learning weight capped",
    "7a_seven_days": "7a. Seven days before the vote",
    "7b_thirty_days": "7b. Thirty days before the vote",
}


# --- numbers as the tables show them ------------------------------------------------------------


def _is_number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def num(x: Any, digits: int = 3) -> str:
    return f"{x:,.{digits}f}" if _is_number(x) else "–"


def count(x: Any) -> str:
    return f"{round(x):,}" if _is_number(x) else "–"


def pct(x: Any, digits: int = 1) -> str:
    return f"{100 * x:.{digits}f}%" if _is_number(x) else "–"


def iv(x: Any, digits: int = 3) -> str:
    """{value, low, high} as "value (low to high)"; a bare number as itself."""
    if isinstance(x, dict):
        if not _is_number(x.get("value")):
            return "–"
        lo, hi = x.get("low"), x.get("high")
        band = (
            f" ({num(lo, digits)} to {num(hi, digits)})"
            if _is_number(lo) and _is_number(hi)
            else ""
        )
        return num(x["value"], digits) + band
    return num(x, digits)


def yes(x: Any) -> str:
    return "–" if x is None else ("yes" if x else "no")


# --- tables -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Sources:
    reports: Path = REPORTS
    trial: Path = TRIAL

    def read(self, name: str) -> Any:
        folder, file = name.split("/", 1)
        path = (self.trial if folder == "trial" else self.reports) / file
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


@dataclass
class Table:
    title: str
    plan: str
    source: str
    header: list[str]
    rows: list[list[str]] = field(default_factory=list)
    missing: str | None = None
    notes: list[str] = field(default_factory=list)
    headline: list[str] = field(default_factory=list)  # sentences for the slide inputs
    number: int = 0
    figure: str | None = None  # its figure in reports/figures/, once drawn

    def markdown(self) -> str:
        out = [
            f"## Table {self.number}. {self.title}",
            "",
            f"Plan {self.plan}. Source: {self.source}.",
            "",
        ]
        if self.missing:
            return "\n".join([*out, self.missing, ""])
        out += ["| " + " | ".join(self.header) + " |", "|" + "---|" * len(self.header)]
        out += ["| " + " | ".join(c.replace("|", "/") for c in row) + " |" for row in self.rows]
        out.append("")
        for note in self.notes:
            out += [note, ""]
        if self.figure:
            out += [f"Figure: `{self.figure}`.", ""]
        return "\n".join(out)


def benchmark(s: Sources) -> Table:
    t = Table(
        "The Zenodo benchmark, rebuilt",
        "6.1, steps 1 and 2 (P2)",
        "reports/p2_benchmark.json, step_1 and step_2",
        ["Figure", "Reported", "Rebuilt", "Same to three decimals"],
    )
    r = s.read("reports/p2_benchmark.json")
    if r is None:
        t.missing = "Not run yet: `uv run python -m frostline.evaluate.benchmark` (P2)."
        return t
    one, two = r.get("step_1") or {}, r.get("step_2") or {}
    claims = one.get("claims") or []
    for c in claims:
        name = c["name"].replace("_", " ").replace("auc", "AUC").replace("f1", "F1")
        name = name.replace("behavioral", "behavioural")
        t.rows.append(
            [
                name,
                num(c.get("claimed")),
                num(c.get("reproduced"), 4),
                yes(c.get("same_to_three_decimals")),
            ]
        )
    t.notes.append(
        f"Step 1, the authors' behavioural features: AUROC {iv(one.get('auroc'))}, AUPRC "
        f"{iv(one.get('auprc'))}, with 95% intervals."
    )
    aucs = [c for c in claims if "auc" in c["name"]]
    same = sum(bool(c.get("same_to_three_decimals")) for c in aucs)
    t.headline.append(
        f"{same} of the {len(aucs)} AUC figures the benchmark reports were rebuilt to three "
        "decimals."
    )
    if two:
        change = (two.get("change_from_step_1") or {}).get("auroc")
        removed = ", ".join(two.get("removed") or [])
        t.notes.append(
            f"Step 2, without the features that rebuild the balance ({removed}): AUROC "
            f"{iv(two.get('auroc'))}, a change of {iv(change)} from step 1."
        )
        t.headline.append(
            f"Without the features that rebuild the balance, AUROC changes by {iv(change)}."
        )
    return t


def waterfall(s: Sources) -> Table:
    t = Table(
        "The AUC waterfall, steps 2 to 7",
        "6.1 (P5)",
        "reports/p5_waterfall.json, cumulative and alone",
        ["Step", "AUROC, steps taken in turn", "AUROC, this step alone"],
    )
    r = s.read("reports/p5_waterfall.json")
    if r is None:
        t.missing = LOCK
        return t
    cum, alone = r.get("cumulative") or {}, r.get("alone") or {}
    for key, label in WATERFALL.items():
        t.rows.append(
            [
                label,
                num((cum.get(key) or {}).get("auroc"), 4),
                num((alone.get(key) or {}).get("auroc"), 4),
            ]
        )
    t.notes.append(
        "Steps 1 and 2 on the authors' data are in Table 1. Each step is also taken alone on the "
        "anchor, because order matters (6.1)."
    )
    first = (cum.get("2_on_our_pull") or {}).get("auroc")
    seven = (cum.get("7a_seven_days") or {}).get("auroc")
    t.headline.append(
        f"From the anchor on our own pull to seven days before the vote against Set B, AUROC goes "
        f"from {num(first, 4)} to {num(seven, 4)}."
    )
    return t


def tune(s: Sources) -> Table:
    t = Table(
        "Fixed on the Tune months, before the lock",
        "3.3, 6.7, 6.9 (P5)",
        "reports/p5_tune.json, kept_model, tune_replay and screen",
        ["What", "Value"],
    )
    r = s.read("reports/p5_tune.json")
    if r is None:
        t.missing = "Not run yet: `uv run python -m frostline.models.p5 tune` (P5)."
        return t
    k = r["kept_model"]
    rep = (r.get("tune_replay") or {}).get(k["name"]) or {}
    params = ", ".join(f"{a} {b}" for a, b in (k.get("params") or {}).items())
    t.rows += [
        ["Kept model", f"{k['name']} ({params})" if params else k["name"]],
        ["Feature set", str(k.get("feature_set", "–"))],
        ["Warning line, for 1,000 warnings a month", num(k.get("line"), 4)],
        ["Warnings a month at that line, Tune replay", count(rep.get("per_month"))],
    ]
    lines = k.get("lines") or {}
    for budget in sorted(lines, key=int):
        if budget != "1000":
            v = lines[budget]
            t.rows.append(
                [
                    f"Line for {int(budget):,} warnings a month",
                    f"{num(v.get('line'), 4)} ({count(v.get('per_month'))} a month on Tune)",
                ]
            )
    t.rows += [
        ["Screen for the live lists", str((r.get("screen") or {}).get("choice", "–"))],
        ["Right warnings per 1,000, Tune replay", num(rep.get("right_per_1000"), 1)],
        [
            "Votes caught early, Tune replay",
            f"{count(rep.get('caught_early'))} of {count(rep.get('votes'))}",
        ],
    ]
    t.notes.append(
        "The Tune months are where the model, the line and the screen were chosen. These figures "
        "fixed the method before the lock; they are not results of the Test months."
    )
    if not lines:
        t.notes.append(
            "The lines for 100 and 500 warnings a month are added before the lock by "
            "`uv run python -m frostline.models.p5 lines`."
        )
    t.headline.append(
        f"Before the lock, on the Tune months, the kept model was {k['name']}, with its warning "
        "line "
        f"at a score of {num(k.get('line'), 4)} (about {count(rep.get('per_month'))} warnings a "
        "month network-wide)."
    )
    return t


def four_checks(s: Sources) -> Table:
    t = Table(
        "The four checks and the verdict",
        "6.7 (P5)",
        "reports/p5_test.json, check_1_real_by_moment, check_2_better, check_3_useful, "
        "check_4_strong and verdict",
        ["Check", "What was measured", "Passed"],
    )
    r = s.read("reports/p5_test.json")
    if r is None:
        t.missing = LOCK
        return t
    c1 = (r.get("check_1_real_by_moment") or {}).get("7d") or {}
    t.rows.append(
        [
            "1. Real",
            f"AUROC against Set B at 7 days {iv(c1.get('auroc'))}; strongest single number "
            f"{iv(c1.get('auroc_single_number'))}; difference {iv(c1.get('difference'))}; "
            f"p from shuffling labels by batch {num(c1.get('p_shuffle'), 4)}",
            yes(c1.get("passed")),
        ]
    )
    c2 = r.get("check_2_better") or {}
    parts = []
    for key, word in (("checklist", "checklist"), ("single_number", "strongest single number")):
        v = c2.get(key) or {}
        parts.append(
            f"early catches {count(v.get('early_model'))} against {count(v.get('early_baseline'))} "
            f"for the {word}, difference {iv(v.get('difference'), 1)}"
        )
    t.rows.append(["2. Better", "; ".join(parts), yes(c2.get("passed"))])
    c3 = r.get("check_3_useful") or {}
    t.rows.append(
        [
            "3. Useful",
            f"net benefit at the 4% yield line {iv(c3.get('at_yield_line'), 5)}",
            yes(c3.get("passed")),
        ]
    )
    c4 = (r.get("check_4_strong") or {}).get("result") or {}
    failed = [f.replace("_", " ") for f in c4.get("failed") or []]
    held = sum(bool(v) for v in (c4.get("quarters") or {}).values())
    what = "held in every variant" if not failed else "not held: " + ", ".join(failed)
    t.rows.append(["4. Strong", f"{what}; {held} of 4 Test quarters", yes(c4.get("passed"))])
    v = r.get("verdict") or {}
    sentence = v.get("verdict") or v.get("note") or "–"
    t.rows.append(["Verdict", sentence, ""])
    t.notes.append("All four checks are made at 7 days before the vote, as fixed before testing.")
    t.headline.append(f"The verdict, one of six sentences fixed before the Test: {sentence}")
    passed = [row[0] for row in t.rows[:4] if row[2] == "yes"]
    t.headline.append(
        f"Checks passed: {', '.join(passed) if passed else 'none'} (of 1. Real, 2. Better, "
        "3. Useful, 4. Strong)."
    )
    return t


def lead_times(s: Sources) -> Table:
    t = Table(
        "How early: AUROC against Set B at the eight moments",
        "RQ2, 6.3 (P5)",
        "reports/p5_test.json, check_1_real_by_moment and rq2_checklist_by_moment",
        ["Before the vote", "Our model", "Strongest single number", "Checklist"],
    )
    r = s.read("reports/p5_test.json")
    if r is None:
        t.missing = LOCK
        return t
    real, chk = r.get("check_1_real_by_moment") or {}, r.get("rq2_checklist_by_moment") or {}
    for m in MOMENTS:
        if m in real or m in chk:
            a = real.get(m) or {}
            t.rows.append(
                [
                    LABEL[m],
                    iv(a.get("auroc")),
                    iv(a.get("auroc_single_number")),
                    iv((chk.get(m) or {}).get("auroc")),
                ]
            )
    t.notes.append(
        "AUROC with 95% intervals from resampling freeze batches; all three on the same matched "
        "sets of later-frozen wallets and their Set B wallets."
    )
    seven = real.get("7d") or {}
    t.headline.append(
        f"At 7 days before the vote, AUROC against Set B is {iv(seven.get('auroc'))} for our model "
        f"and {iv(seven.get('auroc_single_number'))} for the strongest single number."
    )
    return t


def honest_count(s: Sources) -> Table:
    t = Table(
        "The honest count: right, early and wrong per 1,000 warnings",
        "RQ2, 6.2, 6.7 (P5); scene 5",
        "reports/p5_test.json, honest_count",
        ["Line set for", "Line", "Warnings a month on Test", "Right", "Early", "Wrong"],
    )
    r = s.read("reports/p5_test.json")
    if r is None:
        t.missing = LOCK
        return t
    views = r.get("honest_count") or {}
    for view in VIEWS:
        v = views.get(view)
        if isinstance(v, dict):
            t.rows.append(
                [
                    f"{int(view):,} a month",
                    num(v.get("line"), 4),
                    count(v.get("per_month")),
                    iv(v.get("right"), 1),
                    iv(v.get("early"), 1),
                    iv(v.get("wrong"), 1),
                ]
            )
    rep = r.get("test_replay") or {}
    if not t.rows and _is_number(rep.get("right_per_1000")):
        right = rep["right_per_1000"]
        t.rows.append(
            [
                "1,000 a month",
                "–",
                count(rep.get("per_month")),
                num(right, 1),
                "–",
                num(1000 - right, 1),
            ]
        )
        t.notes.append(
            "This Test report was written before the honest count: right and wrong only."
        )
    t.notes.append(
        "Early: right, with the public vote at least 7 days after the warning. Precision measured "
        "this way is a lower bound: some wallets not frozen at the time may be frozen later."
    )
    at_main = views.get("1000") if isinstance(views.get("1000"), dict) else None
    if at_main:
        t.headline.append(
            "Per 1,000 warnings at the line for 1,000 a month: "
            f"{iv(at_main.get('right'), 1)} right, "
            f"{iv(at_main.get('early'), 1)} early, {iv(at_main.get('wrong'), 1)} wrong."
        )
    return t


def replay_counts(s: Sources) -> Table:
    t = Table(
        "The calendar replay of the Test months",
        "RQ2 (P5)",
        "reports/p5_test.json, test_replay",
        ["What", "Count"],
    )
    r = s.read("reports/p5_test.json")
    if r is None:
        t.missing = LOCK
        return t
    rep = r.get("test_replay") or {}
    t.rows += [
        ["Public votes in the Test months", count(rep.get("votes"))],
        ["Caught: warned in the 30 days before the vote", count(rep.get("caught"))],
        ["Caught early: warned at least 7 days before", count(rep.get("caught_early"))],
        ["Missed, though scored", count(rep.get("missed_scored"))],
        ["Missed, set aside (not enough history to score)", count(rep.get("missed_set_aside"))],
        ["Missed, not active", count(rep.get("missed_not_active"))],
        ["Median lead time, days", num(rep.get("median_lead_days"), 1)],
        ["Warnings a month at the line, network-wide", count(rep.get("per_month"))],
    ]
    t.headline.append(
        f"{count(rep.get('caught_early'))} of {count(rep.get('votes'))} public votes in the Test "
        "months were caught early: warned at least 7 days before."
    )
    return t


def rq1(s: Sources) -> Table:
    t = Table(
        f"RQ1: the {TOP_FEATURES} largest differences from Set B at 7 days",
        "RQ1 (P5)",
        "reports/p5_test.json, rq1_against_set_b",
        ["Feature", "Standardised difference", "q", "Passes 5% false-discovery control"],
    )
    r = s.read("reports/p5_test.json")
    if r is None:
        t.missing = LOCK
        return t
    rows = [
        d for d in (r.get("rq1_against_set_b") or {}).get("7d") or [] if _is_number(d.get("value"))
    ]
    for d in sorted(rows, key=lambda d: -abs(d["value"]))[:TOP_FEATURES]:
        t.rows.append([d["feature"], iv(d), num(d.get("q"), 4), yes(d.get("passes_fdr"))])
    passing = sum(bool(d.get("passes_fdr")) for d in rows)
    t.headline.append(
        f"{passing} of {len(rows)} features differ from Set B at 7 days after false-discovery "
        "control at 5%."
    )
    return t


def rq4_range(s: Sources) -> Table:
    t = Table(
        "RQ4: freezes matched to dated public lists, as a range",
        "RQ4, 5.2 (P6)",
        "reports/p6_freeze_types.json, types.list_range",
        ["Wallets", "Count", "Lower bound", "Upper bound"],
    )
    r = ((s.read("reports/p6_freeze_types.json") or {}).get("types") or {}).get("list_range")
    if not r:
        t.missing = "Not run yet: `uv run python -m frostline.evaluate.freeze_types types` (P6)."
        return t
    for key, label in (("ever_frozen", "Ever frozen"), ("still_frozen", "Still frozen")):
        v = r.get(key) or {}
        t.rows.append(
            [
                label,
                count(v.get("wallets")),
                f"{count(v.get('lower'))} ({pct(v.get('lower_share'))})",
                f"{count(v.get('upper'))} ({pct(v.get('upper_share'))})",
            ]
        )
    t.notes.append(
        "Lower: on a list with a usable date no later than two days after the freeze. Upper: on "
        "any of the four lists (OFAC, UK, EU, NBCTF)."
    )
    ever = r.get("ever_frozen") or {}
    t.headline.append(
        f"Between {pct(ever.get('lower_share'))} and {pct(ever.get('upper_share'))} of ever-frozen "
        "wallets were matched to dated public lists."
    )
    return t


def type_grid(s: Sources) -> Table:
    t = Table(
        "D2: learn on one freeze origin, test on another (Test months)",
        "5.2, steps 2 and 3 (P6)",
        "reports/p6_freeze_types.json, grid_test.origin",
        ["Learn on"],
    )
    g = (
        ((s.read("reports/p6_freeze_types.json") or {}).get("grid_test") or {}).get("origin") or {}
    ).get("grid")
    if not g:
        t.missing = LOCK
        return t
    types = sorted(k for k in g if k != "all") + (["all"] if "all" in g else [])
    t.header = ["Learn on, then test on", *types]
    for a in types:
        test = g[a].get("test") or {}
        t.rows.append(
            [
                f"{a} ({count(g[a].get('learn_wallets'))} wallets)",
                *[num(test.get(b)) for b in types],
            ]
        )
    t.notes.append("AUROC of later-frozen wallets of each origin against Set B, at 7 days.")
    every = (g.get("all") or {}).get("test") or {}
    values = [every[b] for b in types if b != "all" and _is_number(every.get(b))]
    if values:
        t.headline.append(
            f"Learned on every origin, AUROC on the Test months ranges from {num(min(values))} to "
            f"{num(max(values))} across the {len(values)} origins."
        )
    return t


def cost_to_frame(s: Sources) -> Table:
    t = Table(
        "D3: the cost to push a comparison wallet over the line (Test months)",
        "5.3 (P7)",
        "reports/p7_cost_to_frame.json, cost_to_frame_test",
        ["Version", *[f"Pushed over, {b}" for b in BUDGETS], "Median cost", "Recall at its line"],
    )
    r = (s.read("reports/p7_cost_to_frame.json") or {}).get("cost_to_frame_test")
    if not r:
        t.missing = LOCK
        return t
    shares, costs = r.get("framed_share") or {}, r.get("median_cost_usdt") or {}
    versions = r.get("versions") or {}
    for v in VERSIONS:
        family = (shares.get(v) or {}).get("any family") or {}
        cost = (costs.get(v) or {}).get("any family")
        shown = f"{count(cost)} USDT" if _is_number(cost) else str(cost or "–")
        t.rows.append(
            [
                v,
                *[pct(family.get(b)) for b in BUDGETS],
                shown,
                pct((versions.get(v) or {}).get("recall_at_line")),
            ]
        )
    success = r.get("success_test") or {}
    for v in ("Clean", "Owner-only"):
        x = success.get(v) or {}
        t.notes.append(
            f"{v}: cuts the share pushed over at 100 USDT by {pct(x.get('cut_at_100_usdt'))}, and "
            f"gives up {pct(x.get('recall_loss'))} of Full's recall at its line."
        )
    t.notes.append(
        "Simulated offline on a copy of the data, by any family of planted payments: nothing is "
        "sent on-chain, no method is published, and simulated records never enter learning."
    )
    clean = success.get("Clean") or {}
    t.headline.append(
        f"At 100 USDT, the Clean version cuts the share of comparison wallets pushed over the line "
        f"by {pct(clean.get('cut_at_100_usdt'))}, against the Full version."
    )
    return t


def red_flags(s: Sources) -> Table:
    t = Table(
        "RQ3: red flags in later-frozen wallets and in Set B (Test months)",
        "RQ3, 3.4 (P8)",
        "reports/p8_networks.json, test.red_flags and test.network.campaign_test",
        ["Red flag", "FATF Annex A", "Later-frozen", "Set B", "Odds ratio"],
    )
    r = (s.read("reports/p8_networks.json") or {}).get("test")
    if not r:
        t.missing = LOCK
        return t
    red = r.get("red_flags") or {}
    flags = dict(red.get("flags") or {})
    service = red.get("service_flags") or {}
    for code, f in (service.get("flags") or {}).items():
        if "not_testable" in f:
            t.notes.append(f"{code} ({f.get('rule')}): not testable, {f['not_testable']}.")
        else:
            flags[f"{f.get('rule') or code} (list F)"] = f
    if service.get("not_run"):
        t.notes.append(f"The red flags from service labels did not run: {service['not_run']}.")
    if service.get("list_f"):
        kinds = ", ".join(f"{count(n)} {k}" for k, n in service["list_f"].items())
        t.notes.append(
            f"Service labels from list F ({kinds}): a flag counts a wallet's transfers with "
            "labelled contracts, either way, so a service reached through others is missed."
        )
    above = 0
    for name, f in flags.items():
        lo, hi = (f.get("odds_ratio_95") or [None, None])[:2]
        above += _is_number(lo) and lo > 1
        t.rows.append(
            [
                name,
                str(f.get("annex_a") or "–"),
                pct(f.get("later_frozen_share")),
                pct(f.get("set_b_share")),
                iv({"value": f.get("odds_ratio"), "low": lo, "high": hi}, 2),
            ]
        )
    camp = (r.get("network") or {}).get("campaign_test") or {}
    t.notes.append(
        f"Freeze batches against network communities: adjusted Rand index {num(camp.get('ari'))}, "
        f"p {num(camp.get('p'))} against shuffled batches ({count(camp.get('communities'))} "
        f"communities, {count(camp.get('batches'))} batches)."
    )
    t.headline.append(
        f"{above} of {len(flags)} red flags are more common in later-frozen wallets than in Set B, "
        "with the whole 95% interval of the odds ratio above 1."
    )
    return t


def offramp(s: Sources) -> Table:
    t = Table(
        "RQ5: where USDT sent out before the vote appears to go (Test months)",
        "RQ5, 2.1 (P8)",
        "reports/p8_offramp.json, test",
        [
            "Wallets",
            "Counted",
            "USDT",
            "Lower, by value",
            "Upper, by value",
            "Unlabelled, by value",
            "Lower, by wallet",
            "Upper, by wallet",
        ],
    )
    r = (s.read("reports/p8_offramp.json") or {}).get("test")
    if not r:
        t.missing = (
            "Not run yet: it needs list F (plan 2.1), and the Test months wait for the analysis "
            "lock (6.6)."
        )
        return t
    for key, label in (
        ("all", "All"),
        ("ten_largest", "The ten largest"),
        ("the_rest", "The rest"),
    ):
        b = r.get(key) or {}
        v, w = b.get("by_value") or {}, b.get("by_wallet") or {}
        t.rows.append(
            [
                label,
                count(b.get("wallets")),
                count(b.get("usdt")),
                pct(v.get("lower")),
                pct(v.get("upper")),
                pct(v.get("unlabelled")),
                pct(w.get("lower")),
                pct(w.get("upper")),
            ]
        )
    t.notes.append(
        "Lower: appears to reach a service labelled as an exchange in list F, directly or through "
        "a deposit-like wallet. Upper: adds deposit-like wallets whose onward destination is not "
        f"named. It cannot say: {r.get('cannot_say', '–')}."
    )
    every = (r.get("all") or {}).get("by_value") or {}
    t.headline.append(
        f"By value, between {pct(every.get('lower'))} and {pct(every.get('upper'))} of the USDT "
        "sent out before the vote appears to reach a service labelled as an exchange."
    )
    return t


def live_trial(s: Sources) -> Table:
    t = Table(
        "The live lists so far",
        "6.9 (P12)",
        "trial/summary.json",
        ["List date", "Wallets", "Days of 30", "Hits so far", "Early hits so far"],
    )
    r = s.read("trial/summary.json")
    if not r or not r.get("lists"):
        t.missing = (
            "No live list yet: lists begin at the analysis lock, one a day to 14 December (6.9)."
        )
        return t
    for x in r["lists"]:
        t.rows.append(
            [
                str(x.get("list_date")),
                count(x.get("size")),
                num(x.get("days_elapsed"), 1),
                count(x.get("hits_so_far")),
                count(x.get("early_hits_so_far")),
            ]
        )
    v = r.get("votes") or {}
    label = r.get("label", "so far")
    t.notes.append(
        f"Totals are {label}. Public votes after the earliest seal: "
        f"{count(v.get('after_first_seal'))};"
        f" caught {count(v.get('caught'))}, caught early {count(v.get('caught_early'))}, missed "
        f"{count(v.get('missed'))}, set aside {count(v.get('set_aside'))}. Revealed entries: "
        f"{len(r.get('frozen_hits') or [])}, each with its proof in trial/."
    )
    hits = sum(x.get("hits_so_far") or 0 for x in r["lists"])
    early = sum(x.get("early_hits_so_far") or 0 for x in r["lists"])
    n = len(r["lists"])
    t.headline.append(
        f"{n} {'list' if n == 1 else 'lists'} sealed; {hits} {'hit' if hits == 1 else 'hits'} and "
        f"{early} early {'hit' if early == 1 else 'hits'}, {label}."
    )
    return t


BUILDERS: tuple[Callable[[Sources], Table], ...] = (
    benchmark,
    waterfall,
    tune,
    four_checks,
    lead_times,
    honest_count,
    replay_counts,
    rq1,
    rq4_range,
    type_grid,
    cost_to_frame,
    red_flags,
    offramp,
    live_trial,
)

# The slides, in the order of the talk, each with the tables its numbers come from.
SLIDE_PLAN: tuple[tuple[str, tuple[int, ...]], ...] = (
    ("The benchmark, rebuilt", (1, 2)),
    ("What was fixed before the lock", (3,)),
    ("The verdict", (4,)),
    ("How early", (5, 7)),
    ("The honest count", (6,)),
    ("How the wallets differ", (8, 12)),
    ("How much is sanctions", (9, 10)),
    ("Can it be tricked?", (11,)),
    ("Where the money appears to go", (13,)),
    ("Sealed and live", (14,)),
)


def tables(s: Sources | None = None) -> list[Table]:
    s = s or Sources()
    out = []
    for number, build in enumerate(BUILDERS, start=1):
        t = build(s)
        t.number = number
        out.append(t)
    return out


def _read_list(s: Sources) -> list[str]:
    out = []
    for name in READ:
        folder, file = name.split("/", 1)
        path = (s.trial if folder == "trial" else s.reports) / file
        if path.is_file():
            out.append(
                f"- `{name}`: SHA-256 `{hashlib.sha256(path.read_bytes()).hexdigest()[:16]}`"
            )
        else:
            out.append(f"- `{name}`: not written yet")
    return out


def tables_text(ts: list[Table], s: Sources) -> str:
    head = [
        "# FrostLine: report tables",
        "",
        "Built by `uv run python -m frostline.qa.pack` from the reports below; every number is "
        "read from them, never typed in. A table whose report does not exist yet says so.",
        "",
        f"> {STANDARD}",
        "",
        "Reports read:",
        "",
        *_read_list(s),
        "",
    ]
    return "\n".join(head + [t.markdown() for t in ts])


def slides_text(ts: list[Table]) -> str:
    by_number = {t.number: t for t in ts}
    out = [
        "# FrostLine: inputs for the slides",
        "",
        "For NotebookLM (plan 13.1, row 10). Add this file and `reports/tables.md` as its "
        "sources, and no others. Each section below is one slide: its message and its numbers, "
        "each with the table it comes from. Use no number that is not in the tables, and keep the "
        "sentence at the end of each section on its slide.",
        "",
        "The question (plan 12.1): can later-frozen wallets be told apart before the freeze, "
        "and how early?",
        "",
        "Terms to use (plan 10.2):",
        "",
        *[f"- {term}" for term in SAY],
        "",
    ]
    for i, (title, numbers) in enumerate(SLIDE_PLAN, start=1):
        out += [f"## Slide {i}. {title}", ""]
        for n in numbers:
            t = by_number[n]
            if t.missing:
                out.append(f"- Table {n}, {t.title}: {t.missing}")
            else:
                out += [f"- {line} (Table {n})" for line in t.headline] or [f"- See Table {n}."]
                if t.figure:
                    out.append(f"- Figure for this slide: `{t.figure}` (Table {n})")
        out += ["", f"> {STANDARD}", ""]
    return "\n".join(out)


def check(text: str, what: str) -> None:
    """Stop before writing anything the wording or never-frozen checks would reject."""
    words = banned_words(text)
    if words:
        raise ValueError(f"{what}: banned words {words} (plan 10.2); nothing written")
    if ADDRESS.search(text):
        raise ValueError(f"{what}: a full address (plan 10.1, rule 4); nothing written")


def write(
    s: Sources | None = None,
    tables_path: Path = TABLES,
    slides_path: Path = SLIDES,
    figures_dir: Path = FIGURES,
) -> list[Table]:
    """Build the tables, draw the figures, check every text, then write; nothing is written if
    any check fails."""
    from frostline.qa import figures

    s = s or Sources()
    ts = tables(s)
    drawn = figures.draw(s.read)
    for name, (number, _) in drawn.items():
        ts[number - 1].figure = f"reports/figures/{name}.png"
    texts = {tables_path: tables_text(ts, s), slides_path: slides_text(ts)}
    for path, text in texts.items():
        check(text, path.name)
    if drawn:
        figures_dir.mkdir(parents=True, exist_ok=True)
    for name, (_, png) in drawn.items():
        (figures_dir / f"{name}.png").write_bytes(png)
    for path, text in texts.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    return ts


def main(argv: list[str] | None = None) -> int:
    _ = sys.argv[1:] if argv is None else argv
    ts = write()
    ready = sum(t.missing is None for t in ts)
    drawn = sum(t.figure is not None for t in ts)
    print(
        f"wrote {TABLES}, {SLIDES} and {drawn} figures in {FIGURES}: {ready} of {len(ts)} tables "
        "have their report"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
