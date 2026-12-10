"""P13: the report tables and the slide inputs (plan 9.2, P13; 9.4, stage 3; 13.1, row 10).

    uv run python -m frostline.qa.pack     # reports/tables.md, reports/slide_inputs.md, figures

Every number is read from a report an earlier step wrote (reports/*.json, trial/summary.json), and
each table names its file and keys; nothing here is computed beyond rounding, shares and sorting.
A table whose report does not exist yet says so and what it waits for, so the pack can be rebuilt
at any time and fills in as the steps run. Results of the Test months come only from
p5_test.json, p5_screen_test.json, p5_waterfall.json and the "test" parts of the P6 to P8
reports, which exist only after the analysis lock (6.6); what the Tune months fixed before the
lock is shown apart, as what it is. The held-out days come only from p5_heldout.json, which the
held-out check writes once.

The live lists (Table 14) are the roots published in trial/YYYY-MM-DD/, one row a day from the day
the lock was agreed (docs/analysis-lock.md, section 14) to 14 December. A day with no root once it
is over, and the hour in which a root is pushed, is shown as "No list" (6.9): it is never filled
in later.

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
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from frostline.config import ROOT
from frostline.qa.never_frozen import ADDRESS
from frostline.qa.wording import banned_words
from frostline.trial.judge import TRIAL_VERDICT, kind_of_lists

REPORTS = ROOT / "reports"
TRIAL = ROOT / "trial"
LOCK_DOC = ROOT / "docs" / "analysis-lock.md"
TABLES = REPORTS / "tables.md"
SLIDES = REPORTS / "slide_inputs.md"
FIGURES = REPORTS / "figures"
STANDARD = (
    "A freeze is an issuer decision. This score measures resemblance to wallets frozen in the "
    "past. It is not evidence of wrongdoing."
)
LOCK = "Not run yet: the Test step writes it, after the analysis lock (plan 6.6)."
P8_TEST = "Not run yet: it waits for P8's Test step on the master laptop (K2)."
HELD_OUT = (
    "Not run yet: `uv run python -m frostline.evaluate.heldout check` scores the held-out days "
    "once, on the master laptop (K3)."
)
NO_LIST = "No list"
LAST_LIST = date(2026, 12, 14)  # plan 6.9: one list a day from the lock to 14 December
PUSH = timedelta(hours=1)  # plan 6.9: each root is pushed within an hour of sealing
AGREED = re.compile(r"^Agreed by: .+ · Date: (\d{1,2} [A-Z][a-z]+ \d{4})\s*$", re.M)
ROOT_SHOWN = 16  # hexadecimal characters of a root shown in Table 14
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
    "reports/p5_screen_test.json",
    "reports/p5_waterfall.json",
    "reports/p6_freeze_types.json",
    "reports/p7_cost_to_frame.json",
    "reports/p8_networks.json",
    "reports/p8_offramp.json",
    "reports/p5_heldout.json",
    "trial/summary.json",
)  # and the lock and the published lists' root.json and seal.json files (_read_list)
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


def points(x: Any) -> str:
    """A difference of two shares, in percentage points."""
    return f"{100 * abs(x):.1f} points" if _is_number(x) else "–"


def day(d: date) -> str:
    return f"{d.day} {d:%B}"


def days_text(ds: list[date]) -> str:
    """Days in words: "5 December", "5 and 6 December", "30 November and 1 December"."""
    if len({(d.year, d.month) for d in ds}) == 1:
        words = [str(d.day) for d in ds[:-1]] + [day(ds[-1])]
    else:
        words = [day(d) for d in ds]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def utc_minute(x: Any) -> str:
    """An ISO time as "YYYY-MM-DD HH:MM UTC"."""
    try:
        moment = datetime.fromisoformat(str(x).replace("Z", "+00:00")).astimezone(UTC)
    except ValueError:
        return "–"
    return f"{moment:%Y-%m-%d %H:%M} UTC"


# --- tables -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Published:
    """One published live list: its public record (root.json) and, once fetched, its seal time
    (seal.json, the Bitcoin block that confirms the root)."""

    folder: Path
    record: dict[str, Any]
    seal: dict[str, Any] | None


@dataclass(frozen=True)
class Sources:
    reports: Path = REPORTS
    trial: Path = TRIAL
    lock: Path = LOCK_DOC  # the live lists start on the day the lock was agreed (its section 14)
    now: datetime | None = None  # the time the days without a list are counted to; None: now

    def read(self, name: str) -> Any:
        folder, file = name.split("/", 1)
        path = (self.trial if folder == "trial" else self.reports) / file
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None

    def lock_day(self) -> date | None:
        """The day the analysis lock was agreed, or None while it is not."""
        found = (
            AGREED.search(self.lock.read_text(encoding="utf-8")) if self.lock.is_file() else None
        )
        return datetime.strptime(found.group(1), "%d %B %Y").date() if found else None

    def published(self) -> dict[date, Published]:
        """Every live list published in trial/YYYY-MM-DD/, by its date; never a rehearsal."""
        found = {}
        for root_file in sorted(self.trial.glob("????-??-??/root.json")):
            record = json.loads(root_file.read_text(encoding="utf-8"))
            if record.get("kind") != "live":
                continue
            seal_file = root_file.parent / "seal.json"
            seal = (
                json.loads(seal_file.read_text(encoding="utf-8")) if seal_file.is_file() else None
            )
            found[date.fromisoformat(record["list_date"])] = Published(
                root_file.parent, record, seal
            )
        return found

    def list_days(self) -> list[date]:
        """The days Table 14 shows: each day from the lock to 14 December that is over, with the
        hour in which its root would have been pushed, and each day with a published list."""
        shown = set(self.published())
        first = self.lock_day()
        if first is not None:
            now = self.now or datetime.now(UTC)
            d = first
            while (
                d <= LAST_LIST
                and datetime.combine(d + timedelta(days=1), time(), UTC) + PUSH <= now
            ):
                shown.add(d)
                d += timedelta(days=1)
        return sorted(shown)


def _grid(header: list[str], rows: list[list[str]]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(c.replace("|", "/") for c in row) + " |" for row in rows]
    return [*out, ""]


@dataclass
class Part:
    """A further grid of the same table, under its own caption, with its own notes."""

    caption: str
    header: list[str]
    rows: list[list[str]]
    notes: list[str] = field(default_factory=list)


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
    parts: list[Part] = field(default_factory=list)  # further grids, after the first

    def markdown(self) -> str:
        out = [
            f"## Table {self.number}. {self.title}",
            "",
            f"Plan {self.plan}. Source: {self.source}.",
            "",
        ]
        if self.missing:
            return "\n".join([*out, self.missing, ""])
        out += _grid(self.header, self.rows)
        for note in self.notes:  # the notes of the first grid come right under it
            out += [note, ""]
        for part in self.parts:
            out += [part.caption, "", *_grid(part.header, part.rows)]
            for note in part.notes:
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


def screen_kept(s: Sources, report: Any) -> tuple[str, dict] | None:
    """The screen number the Tune step chose, and a report's counts of the warnings that screen
    would keep (lock, section 6; 6.9); None without them."""
    choice = ((s.read("reports/p5_tune.json") or {}).get("screen") or {}).get("choice")
    kept_by = ((report or {}).get("screen") or {}).get(choice) if choice else None
    return (choice, kept_by) if isinstance(kept_by, dict) else None


def screen_row(choice: str, kept_by: dict) -> list[str]:
    return [
        f"Warnings the live screen ({choice}) would keep",
        f"{count(kept_by.get('warnings_kept'))} of {count(kept_by.get('warnings'))}; "
        f"right: {count(kept_by.get('right_kept'))} of {count(kept_by.get('right'))}",
    ]


def replay_counts(s: Sources) -> Table:
    t = Table(
        "The calendar replay of the Test months",
        "RQ2 (P5)",
        "reports/p5_test.json, test_replay; reports/p5_screen_test.json, screen",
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
    shown = s.read("reports/p5_screen_test.json")
    found = screen_kept(s, shown)
    if found is not None:
        choice, kept_by = found
        cap = count(shown.get("screen_cap_per_day"))
        t.rows.append(screen_row(choice, kept_by))
        t.notes.append(
            f"The live screen keeps, each day, the {cap} wallets that moved the most USDT in the "
            "last 7 days, network-wide (lock, section 6); only those are read and scored. Its row "
            "counts the replay's warnings, and the right ones, that it would have kept. A wallet "
            "is warned again only after 30 days, so each right warning is a different "
            "later-frozen wallet. A warning counts as right when the wallet's public vote came "
            "within the 30 days after it, even after the last Test day, as in the lock's Tune "
            "figure; so the right ones can outnumber the votes caught above."
        )
        t.headline.append(
            f"Of the {count(kept_by.get('right'))} later-frozen wallets the replay warned in the "
            f"30 days before their vote, the live screen ({choice}, {cap} wallets a day) would "
            f"have kept {count(kept_by.get('right_kept'))}."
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


ORIGINS = ("OFAC", "other list", "none of the four lists")
OUTCOMES = ("destroyed", "released", "still frozen")


def _quarter(d: date) -> str:
    return f"{d.year}Q{(d.month - 1) // 3 + 1}"


def _regimes(changes: list[dict]) -> dict[str, list[str]]:
    """Quarter -> the regime changes of 5.2, step 1, that fall in it; one that spans two quarters
    is named in both."""
    out: dict[str, list[str]] = {}
    for c in changes:
        start = date.fromisoformat(c["from"])
        end = date.fromisoformat(c["to"]) if c.get("to") else start
        for q in dict.fromkeys((_quarter(start), _quarter(end))):
            out.setdefault(q, []).append(str(c.get("what")))
    return out


def _composition(c: dict) -> tuple[list[Part], list[str]]:
    """5.2, step 1: every wallet ever frozen by origin and by outcome, the OFAC wallets' timing,
    and the freezes by quarter beside the regime changes. The grids and a headline."""
    total = c.get("frozen_wallets")
    origin, outcome = c.get("origin") or {}, c.get("outcome") or {}

    def share(x: Any) -> str:
        return pct(x / total) if _is_number(x) and _is_number(total) and total else "–"

    types = [[f"origin: {k}", count(origin.get(k)), share(origin.get(k))] for k in ORIGINS]
    types += [[f"outcome: {k}", count(outcome.get(k)), share(outcome.get(k))] for k in OUTCOMES]
    timing = sorted((c.get("ofac_timing") or {}).items(), key=lambda kv: -kv[1])
    regimes = _regimes(c.get("regime_changes") or [])
    by_quarter = c.get("by_quarter") or {}
    quarters = []
    # A quarter with a regime change and no freeze is shown too, with no freezes.
    for q in sorted(set(by_quarter) | set(regimes)):
        row = by_quarter.get(q, {"freezes": 0})
        o, u = row.get("origin") or {}, row.get("outcome") or {}
        quarters.append(
            [
                q,
                count(row.get("freezes")),
                *[count(o.get(k, 0)) for k in ORIGINS],
                *[count(u.get(k, 0)) for k in OUTCOMES],
                "; ".join(regimes.get(q, [])),
            ]
        )
    parts = [
        Part(
            f"Every wallet ever frozen ({count(total)}), by origin and by outcome:",
            ["Type", "Wallets", "Share"],
            types,
            [
                f"A wallet both released and destroyed counts as destroyed "
                f"({count(c.get('released_and_destroyed'))} wallets). "
                f"{count(c.get('mass_release_of_14_may_2026'))} wallets were released in the "
                "mass release of 14 May 2026."
            ],
        )
    ]
    if timing:
        parts.append(
            Part(
                "The OFAC wallets: the freeze against the listing date:",
                ["Freeze against the OFAC listing date", "Wallets"],
                [[k, count(v)] for k, v in timing],
            )
        )
    if quarters:
        parts.append(
            Part(
                "Freezes by quarter, each wallet in the quarter of its earliest freeze, beside the "
                "regime changes (5.2, step 1):",
                ["Quarter", "Freezes", *ORIGINS, *OUTCOMES, "Regime change"],
                quarters,
                ["The regime changes and their sources are in plan 5.2, step 1."],
            )
        )
    headline = (
        f"Of {count(total)} wallets ever frozen, {count(origin.get('OFAC'))} are on the OFAC list, "
        f"{count(origin.get('other list'))} on another list and "
        f"{count(origin.get('none of the four lists'))} on none of the four lists; "
        f"{count(outcome.get('still frozen'))} are still frozen."
    )
    return parts, [headline]


def rq4_range(s: Sources) -> Table:
    t = Table(
        "RQ4: freezes by type, and matched to dated public lists, as a range",
        "RQ4, 5.2, step 1 (P6)",
        "reports/p6_freeze_types.json, types.list_range and types.composition",
        ["Wallets", "Count", "Lower bound", "Upper bound"],
    )
    found = (s.read("reports/p6_freeze_types.json") or {}).get("types") or {}
    r = found.get("list_range")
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
    if found.get("composition"):
        parts, headline = _composition(found["composition"])
        t.parts += parts
        t.headline += headline
    return t


def _types(g: dict) -> list[str]:
    return sorted(k for k in g if k != "all") + (["all"] if "all" in g else [])


def _type_rows(g: dict) -> list[list[str]]:
    """One row a type learned on: its later-frozen wallets, then the AUROC on each type."""
    return [
        [
            f"{a} ({count(g[a].get('learn_wallets'))} wallets)",
            *[num((g[a].get("test") or {}).get(b)) for b in _types(g)],
        ]
        for a in _types(g)
    ]


def _before_vote(moment: Any) -> str:
    """' at 7 days before the vote' for the moment P6's report names; nothing if it names none."""
    return (
        f" at {LABEL[moment]} before the vote"
        if isinstance(moment, str) and moment in LABEL
        else ""
    )


def _range_on_all(section: dict, kind: str) -> str | None:
    """The AUROC on each type when learned on every type, as P6 scores it: against Set A."""
    g = section.get("grid") or {}
    every = (g.get("all") or {}).get("test") or {}
    values = [every[b] for b in _types(g) if b != "all" and _is_number(every.get(b))]
    if not values:
        return None
    return (
        f"Learned on every {kind} and tested on each, AUROC against Set A (the population "
        f"sample){_before_vote(section.get('moment'))} ranges from {num(min(values))} to "
        f"{num(max(values))} across the {len(values)} {kind}s in the Test months."
    )


LEAVE_ONE_OUT = [
    "Type left out",
    "Later-frozen wallets learned on without it",
    "AUROC on it: learned without it",
    "AUROC on it: learned on all",
    "AUROC on all: learned without it",
    "AUROC on all: learned on all",
]


def _court(c: dict) -> Part:
    """The court-label test (5.2, step 4): the recount, then its AUROC only when the plan allows
    a claim; with fewer survivors it is a description with no claim."""
    from frostline.evaluate.freeze_types import MIN_COURT

    band = c.get("auroc_95") or [None, None]
    claim = bool(c.get("claim"))
    rows = [
        ["Wallets named in the Taiwanese court labels", count(c.get("court_wallets"))],
        ["With a real transfer in the main pull", count(c.get("with_real_transfers"))],
        ["Active on or after 1 July 2024", count(c.get("active_on_or_after_1_july_2024"))],
        ["First seen on or after 1 July 2024", count(c.get("first_seen_on_or_after_1_july_2024"))],
        ["Surviving cleaning and matching in the Test months", count(c.get("survivors"))],
        ["Wallet-months scored", count(c.get("months_scored"))],
        ["Matched comparison rows", count(c.get("comparison_rows"))],
        [
            "AUROC",
            iv({"value": c.get("auroc"), "low": band[0], "high": band[1]})
            if claim
            else "not reported: no claim",
        ],
    ]
    note = (
        "The 95% band comes from resampling court wallets."
        if claim
        else f"{count(c.get('survivors'))} surviving wallets are fewer than the {MIN_COURT} the "
        "plan asks, so the test is a description with no claim, and its AUROC is not reported."
    )
    return Part(
        "The court-label test (plan 5.2, step 4), Test months:",
        ["Court-label test", "Value"],
        rows,
        [note],
    )


def type_grid(s: Sources) -> Table:
    t = Table(
        "D2: learn on one freeze type, test on another; the court-label test (Test months)",
        "5.2, steps 2 to 4 (P6)",
        "reports/p6_freeze_types.json, grid_test and court_test",
        ["Learn on"],
    )
    report = s.read("reports/p6_freeze_types.json") or {}
    grids = report.get("grid_test") or {}
    g = (grids.get("origin") or {}).get("grid")
    if not g:
        t.missing = LOCK
        return t
    t.header = ["Learn on an origin, then test on", *_types(g)]
    t.rows = _type_rows(g)
    outcome = (grids.get("outcome") or {}).get("grid")
    if outcome:
        t.parts.append(
            Part(
                "Learn on one outcome, then test on another:",
                ["Learn on an outcome, then test on", *_types(outcome)],
                _type_rows(outcome),
            )
        )
    keys = (
        "auroc_on_type_without_it",
        "auroc_on_type_with_all",
        "auroc_on_all_without_it",
        "auroc_on_all_with_all",
    )
    loo = [
        [f"{column}: {a}", count(r.get("learn_wallets_without")), *[num(r.get(k)) for k in keys]]
        for column in ("origin", "outcome")
        for a, r in ((grids.get(column) or {}).get("leave_one_out") or {}).items()
    ]
    if loo:
        t.parts.append(
            Part(
                "Leave one out: each type is left out of learning, and the model is tested on it "
                "and on all types:",
                LEAVE_ONE_OUT,
                loo,
            )
        )
    # The moment as P6's report names it, when both grids name the same one.
    moments = {(grids.get(c) or {}).get("moment") for c in ("origin", "outcome") if grids.get(c)}
    at = _before_vote(moments.pop()) if len(moments) == 1 else ""
    t.notes.append(
        (f"Each AUROC is{at}: " if at else "Each AUROC: ")
        + "the later-frozen wallets of a type against Set A, the population sample, weighted to "
        "the network's real mix. Set B is not used here."
    )
    court = report.get("court_test") or {}
    if court:
        t.parts.append(_court(court))
    else:
        (t.parts[-1].notes if t.parts else t.notes).append(
            "The court-label test (plan 5.2, step 4) has not run on the Test months yet."
        )
    for line in (
        _range_on_all(grids.get("origin") or {}, "origin"),
        _range_on_all(grids.get("outcome") or {}, "outcome"),
    ):
        if line:
            t.headline.append(line)
    if court and not court.get("claim"):
        t.headline.append(
            f"The court-label test makes no claim: {count(court.get('survivors'))} court-named "
            "wallets survive cleaning in the Test months, fewer than the plan asks."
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
    at_100 = {v: ((shares.get(v) or {}).get("any family") or {}).get("100 USDT") for v in VERSIONS}
    recall = {v: (versions.get(v) or {}).get("recall_at_line") for v in VERSIONS}
    for v in ("Clean", "Owner-only"):
        x = success.get(v) or {}
        t.notes.append(
            f"{v}: {_cut_at_100(x.get('cut_at_100_usdt'), at_100[v], at_100['Full'])} "
            f"{_recall_against_full(x.get('recall_loss'), recall[v], recall['Full'])}"
        )
    said = [x for x in (_success(success, at_100["Full"]), _meter(r)) if x]
    if said:
        t.notes.append(" ".join(said))
    t.notes.append(
        "Simulated offline on a copy of the data, by any family of planted payments: nothing is "
        "sent on-chain, no method is published, and simulated records never enter learning."
    )
    drawn = r.get("targets_drawn")
    wallets = f"the {count(drawn)} comparison wallets drawn" if _is_number(drawn) else "them"
    every = [
        ((shares.get(v) or {}).get("any family") or {}).get(b) for v in VERSIONS for b in BUDGETS
    ]
    if every and all(_is_number(x) and x == 0 for x in every):
        t.headline.append(
            f"In the simulation, planted payments of up to {BUDGETS[-1]} pushed none of {wallets} "
            "over the line, in any of the three versions."
        )
    else:
        t.headline.append(
            f"In the simulation, at 100 USDT planted payments pushed {pct(at_100['Full'])} of the "
            f"comparison wallets over the Full version's line, {pct(at_100['Clean'])} over the "
            f"Clean version's and {pct(at_100['Owner-only'])} over the Owner-only version's."
        )
    t.headline += said
    t.headline.append(
        "Recall at each version's line: "
        + ", ".join(f"{v} {pct(recall[v])}" for v in VERSIONS)
        + "."
    )
    return t


def _cut_at_100(cut: Any, share: Any, full: Any) -> str:
    """How much a version cuts the share pushed over its line at 100 USDT, against Full, in words
    (plan 5.3). The report's cut is 1 minus the version's share over Full's, and has no value when
    Full pushes none over."""
    if not (_is_number(share) and _is_number(full)):
        return "the shares pushed over at 100 USDT are not in the report."
    if full == 0:
        if share == 0:
            return (
                "at 100 USDT no comparison wallet is pushed over its line or over Full's, so "
                "there is nothing to cut."
            )
        return f"at 100 USDT it pushes {pct(share)} of comparison wallets over its line, Full none."
    said = f"at 100 USDT it pushes {pct(share)} of comparison wallets over its line, against "
    said += f"{pct(full)} for Full"
    if not _is_number(cut) or cut == 0:
        return said + "."
    if cut > 0:
        return said + f": a cut of {pct(cut)} of Full's share."
    return said + f": {pct(-cut)} more than Full's share."


def _recall_against_full(loss: Any, recall: Any, full: Any) -> str:
    """A version's recall at its line beside Full's; the report's loss is Full's minus its own."""
    if not (_is_number(recall) and _is_number(full)):
        return "Its recall at its line is not in the report."
    said = f"Its recall at its line is {pct(recall)}"
    if not _is_number(loss) or round(100 * loss, 1) == 0:
        return said + f", the same as Full's {pct(full)} to one decimal."
    side = "below" if loss > 0 else "above"
    return said + f", {points(loss)} {side} Full's {pct(full)}."


def _success(success: dict, full_at_100: Any) -> str | None:
    """Plan 5.3's test of success: Clean or Owner-only cuts the share pushed over at 100 USDT by
    at least half. When Full pushes none over, it is not reached (lock, section 13)."""
    test = "Plan 5.3's test of success, a cut of at least half at 100 USDT,"
    halved = [v for v in ("Clean", "Owner-only") if (success.get(v) or {}).get("halved") is True]
    tried = [v for v in ("Clean", "Owner-only") if (success.get(v) or {}).get("halved") is not None]
    if halved:
        return f"{test} is met by {' and '.join(halved)}."
    if tried:
        return f"{test} is not met."
    if _is_number(full_at_100) and full_at_100 == 0:
        return (
            f"{test} is not reached: Full pushes no comparison wallet over at 100 USDT, so there "
            "is no share to cut, and the versions are compared by how far planted payments move "
            "their scores (lock, section 13)."
        )
    return None


def _meter(r: dict) -> str | None:
    """Scene 7's meter in words: each version's median score of the drawn comparison wallets with
    no planted payment and with the most, beside its line."""
    meter = r.get("meter") or {}
    median = meter.get("median_score") or {}
    versions = r.get("versions") or {}
    parts, paid = [], None
    for v in VERSIONS:
        seq = median.get(v) or []
        if len(seq) < 2 or not (_is_number(seq[0]) and _is_number(seq[-1])):
            continue
        paid = len(seq) - 1
        a, b = num(seq[0], 4), num(seq[-1], 4)
        moved = f"stays at {a}" if a == b else f"goes from {a} to {b}"
        parts.append(f"{moved} in {v} (its line {num((versions.get(v) or {}).get('line'), 4)})")
    if not parts:
        return None
    joined = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    each = meter.get("payment_usdt")
    size = f" of {count(each)} USDT each" if _is_number(each) else ""
    return (
        f"Scene 7's meter: with {paid} planted payments{size}, the median score of the comparison "
        f"wallets drawn {joined}."
    )


def red_flags(s: Sources) -> Table:
    t = Table(
        "RQ3: red flags in later-frozen wallets and in Set B (Test months)",
        "RQ3, 3.4 (P8)",
        "reports/p8_networks.json, test.red_flags and test.network.campaign_test",
        ["Red flag", "FATF Annex A", "Later-frozen", "Set B", "Odds ratio"],
    )
    r = (s.read("reports/p8_networks.json") or {}).get("test")
    if not r:
        t.missing = P8_TEST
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
        t.missing = P8_TEST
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
        "trial/YYYY-MM-DD/root.json and seal.json, and trial/summary.json, lists and votes",
        [
            "Day",
            "List",
            "Root",
            "Bitcoin block",
            "Wallets",
            "Days of 30",
            "Hits so far",
            "Early hits so far",
        ],
    )
    published, shown = s.published(), s.list_days()
    if not shown:
        t.missing = (
            "No live list yet: lists begin at the analysis lock, one a day to 14 December (6.9)."
        )
        return t
    r = s.read("trial/summary.json") or {}
    judged = {x.get("list_date"): x for x in r.get("lists") or []}
    for d in shown:
        p = published.get(d)
        if p is None:
            t.rows.append([d.isoformat(), NO_LIST, *["–"] * (len(t.header) - 2)])
            continue
        x = judged.get(d.isoformat()) or {}
        height = (p.seal or {}).get("bitcoin_height")
        t.rows.append(
            [
                d.isoformat(),
                "Published",
                f"`{str(p.record.get('root', ''))[:ROOT_SHOWN]}…`",
                str(height) if _is_number(height) else "pending",
                count(p.record.get("size")),
                num(x.get("days_elapsed"), 1),
                count(x.get("hits_so_far")),
                count(x.get("early_hits_so_far")),
            ]
        )
    missed = [d for d in shown if d not in published]
    if missed:
        t.notes.append(
            "A day without a published root is a day without a list, never filled in later "
            "(6.9). A day is shown once it is over and the hour in which its root would be pushed "
            "has passed."
        )
    if published:
        t.notes.append(
            f"Root: its leading {ROOT_SHOWN} hexadecimal characters; the full root is in "
            "trial/YYYY-MM-DD/root.json, and the Bitcoin block that sets the list's seal time in "
            "seal.json, pending until it is fetched."
        )
    if published and not r.get("lists"):
        t.notes.append(
            "Not judged yet: `uv run python -m frostline.trial judge --approved` writes the hits "
            "to trial/summary.json."
        )
    final = r.get("label") == "final"  # every window closed; until then every total is "so far"
    if r.get("lists"):
        v = r.get("votes") or {}
        t.notes.append(
            f"{'Final totals' if final else 'Totals so far'}: "
            f"{count(v.get('after_first_seal'))} public votes after the earliest seal; caught "
            f"{count(v.get('caught'))}, caught early {count(v.get('caught_early'))}, missed "
            f"{count(v.get('missed'))}, set aside {count(v.get('set_aside'))}. Revealed entries: "
            f"{len(r.get('frozen_hits') or [])}, each with its proof in trial/."
        )
    waiting = r.get("lists_waiting_for_seal_time") or []
    if waiting:
        t.notes.append(
            "Judged once the Bitcoin block that sets the seal time is known: "
            f"{', '.join(map(str, waiting))}."
        )
    kind = _kind_of_lists(s)
    t.notes.append(kind)

    if not published:
        t.headline.append("No live list published yet.")
    elif len(published) == 1:
        t.headline.append(f"1 list published, on {day(min(published))}.")
    else:
        t.headline.append(
            f"{len(published)} lists published, from {day(min(published))} to "
            f"{day(max(published))}."
        )
    if missed:
        t.headline.append(
            f"No list on {days_text(missed)}: a day without a published root is a day without a "
            "list, never filled in later."
        )
    if r.get("lists"):
        hits = sum(x.get("hits_so_far") or 0 for x in r["lists"])
        early = sum(x.get("early_hits_so_far") or 0 for x in r["lists"])
        t.headline.append(
            f"{hits} {'hit' if hits == 1 else 'hits'} and {early} early "
            f"{'hit' if early == 1 else 'hits'}, {'in total' if final else 'so far'}."
        )
    t.headline.append(kind)
    return t


def _kind_of_lists(s: Sources) -> str:
    """Whether the lists are the live trial or a demonstration of the method (6.9), with the
    verdict that decides it."""
    kind = kind_of_lists(s.reports / "p5_test.json")
    if kind == "trial":
        return f'With the Test verdict "{TRIAL_VERDICT}", the lists are the live trial (6.9).'
    if kind == "demonstration":
        verdict = ((s.read("reports/p5_test.json") or {}).get("verdict") or {}).get("verdict")
        return (
            f'With the Test verdict "{verdict}", the lists are shown as a demonstration of the '
            "method, not a trial (6.9)."
        )
    return (
        "The Test verdict is pending: the lists are the live trial only if it is "
        f'"{TRIAL_VERDICT}" (6.9).'
    )


def heldout(s: Sources) -> Table:
    t = Table(
        "The held-out check: the days nobody had looked at",
        "6.9; lock, section 11 (P5)",
        "reports/p5_heldout.json, days, census, kept_model, replay, honest_count, open_warnings, "
        "at_or_above_line_7d_before_vote and screen",
        ["What", "Value"],
    )
    r = s.read("reports/p5_heldout.json")
    if r is None:
        t.missing = HELD_OUT
        return t
    span, census = r.get("days") or {}, r.get("census") or {}
    kept, rep = r.get("kept_model") or {}, r.get("replay") or {}
    honest, still = r.get("honest_count") or {}, r.get("open_warnings") or {}
    before = r.get("at_or_above_line_7d_before_vote") or {}
    first, last = span.get("first", "–"), span.get("last", "–")
    t.rows += [
        ["Held-out days", f"{first} to {last} ({count(span.get('count'))} days)"],
        [
            "Kept model and line",
            f"{kept.get('name') or '–'} on {kept.get('feature_set') or '–'}, line "
            f"{num(kept.get('line'), 4)}",
        ],
        [
            "Census date (the registry copy the check judges with)",
            utc_minute(census.get("built_utc")),
        ],
        ["Registry wallets at the census (voted on or frozen)", count(census.get("wallets"))],
        [
            "Of them outside the seed list fixed before the main pull",
            count(census.get("wallets_outside_the_fixed_seed_list")),
        ],
        ["Warnings per 30 days at the line, network-wide", count(rep.get("per_30_days"))],
        [
            "Warnings judged: their 30 days ended inside the held-out days",
            count(honest.get("warnings_judged")),
        ],
        ["Right per 1,000 judged warnings", iv(honest.get("right"), 1)],
        ["Early per 1,000 judged warnings", iv(honest.get("early"), 1)],
        ["Wrong per 1,000 judged warnings", iv(honest.get("wrong"), 1)],
        ["Public votes judged", count(rep.get("votes"))],
        ["Caught: warned in the 30 days before the vote", count(rep.get("caught"))],
        ["Caught early: warned at least 7 days before", count(rep.get("caught_early"))],
        ["Missed, though scored", count(rep.get("missed_scored"))],
        ["Missed, set aside (not enough history to score)", count(rep.get("missed_set_aside"))],
        ["Missed, not active", count(rep.get("missed_not_active"))],
        ["Median lead time, days", num(rep.get("median_lead_days"), 1)],
        ["Warnings still open at the census date, network-wide", count(still.get("weight"))],
        ["Of them right so far", count(still.get("right_so_far"))],
        ["Of them pending", count(still.get("pending"))],
        [
            "Votes whose daily run 7 days before fell on a held-out day",
            count(before.get("votes")),
        ],
        ["Of them scored on that run", count(before.get("scored"))],
        ["Of them at or above the line on that run", count(before.get("at_or_above_line"))],
    ]
    found = screen_kept(s, r)
    if found is not None:
        t.rows.append(screen_row(*found))
    t.notes.append(
        "Right: a public vote within 30 days after the warning; early: right, with the vote at "
        "least 7 days after. Per 1,000 judged warnings by weight, with 95% intervals from "
        "resampling freeze batches. Network-wide counts weigh each wallet of the hash sample by "
        "the wallets it stands for. Warnings whose 30 days had not ended by the census date are "
        "right so far or pending, never wrong (6.9)."
    )
    if r.get("statement"):
        t.notes.append(str(r["statement"]))
    right = honest.get("right")
    found = (
        f"{iv(right, 1)} right per 1,000 judged warnings"
        if isinstance(right, dict) and _is_number(right.get("value"))
        else "no warning had its 30 days end inside them"
    )
    t.headline.append(
        f"The held-out days, {first} to {last}, scored once after the lock: {found}; "
        f"{count(rep.get('caught_early'))} of {count(rep.get('votes'))} public votes caught early."
    )
    t.headline.append(
        f"Warnings still open at the census date, network-wide: {count(still.get('right_so_far'))} "
        f"right so far and {count(still.get('pending'))} pending; none is counted wrong."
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
    heldout,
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
    ("The days nobody had looked at", (15,)),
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
    files = []
    for name in READ:
        folder, file = name.split("/", 1)
        files.append((name, (s.trial if folder == "trial" else s.reports) / file))
    files.append(("docs/analysis-lock.md", s.lock))
    for d, p in sorted(s.published().items()):
        files += [(f"trial/{d}/{f}", p.folder / f) for f in ("root.json", "seal.json")]
    out = []
    for name, path in files:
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
