"""P9's AI helpers (plan 3.8) with a stand-in model: the facts are cut at their date and carry no
address, the number check catches what it must, a failed note goes back once and then becomes the
fixed template, and only a person's yes keeps a note. Every wallet here is made up."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import UTC, datetime, timedelta

import polars as pl
import pytest

from frostline.ai import notes
from frostline.clean import transfers as clean

T = datetime(2026, 3, 10, 12, tzinfo=UTC)
DAY = timedelta(days=1)
X, Y, Z, Q = (f"TFrostLineTestWa11et{c * 14}" for c in "XYZQ")


def edge(src, dst, relation, when, usdt=None, transfers=None):
    return {
        "src": src,
        "dst": dst,
        "relation": relation,
        "known_from": when,
        "source": "made up",
        "amount_micro": None if usdt is None else round(usdt * clean.MICRO),
        "transfers": transfers,
    }


EDGES = pl.DataFrame(
    [
        edge("vote:1", f"wallet:{X}", "vote_to_freeze", T - timedelta(hours=2)),
        edge("issuer:tether", f"wallet:{X}", "froze", T - timedelta(hours=1)),
        edge(f"wallet:{X}", "batch:7", "in_batch", T - timedelta(hours=1)),
        edge(f"wallet:{Y}", "batch:7", "in_batch", T - timedelta(hours=1)),
        edge(f"wallet:{X}", "list:OFAC", "listed_on", T - 30 * DAY),
        edge("issuer:tether", f"wallet:{X}", "released", T + DAY),  # after t: never seen
        edge(f"wallet:{X}", "court:fraud platform", "labelled_as", None),  # undated: never seen
        edge(f"wallet:{Z}", f"wallet:{X}", "paid", T - 10 * DAY, 1_250, 3),
        edge(f"wallet:{Q}", f"wallet:{X}", "paid_by_stranger", T - 5 * DAY, 10, 1),
        edge("issuer:tether", f"wallet:{Z}", "froze", T - 3 * DAY),
    ],
    schema={
        "src": pl.String,
        "dst": pl.String,
        "relation": pl.String,
        "known_from": pl.Datetime("us", "UTC"),
        "source": pl.String,
        "amount_micro": pl.Int64,
        "transfers": pl.Int64,
    },
    orient="row",
)

RECEIVED = "On 2026-02-28, this wallet had received 1,250 USDT from"
FACTS = [
    notes.Fact("F1", "2026-02-08", "On 2026-02-08, this wallet appeared on OFAC's sanctions list.",
               "On 2026-02-08, this wallet appeared on OFAC's sanctions list."),
    notes.Fact("F2", "2026-02-28", f"{RECEIVED} counterparty N1 in 3 transfers.",
               f"{RECEIVED} one counterparty in 3 transfers."),
    notes.Fact("F3", "2026-03-10", "On 2026-03-10, a public vote to freeze this wallet started.",
               "On 2026-03-10, a public vote to freeze this wallet started."),
    notes.Fact("F4", "2026-03-10", "On 2026-03-10, Tether froze this wallet.",
               "On 2026-03-10, Tether froze this wallet."),
]  # fmt: skip

GOOD = (
    "This wallet is one Tether froze on 2026-03-10, after a public vote to freeze started on "
    "2026-03-10. Earlier, on 2026-02-08, it appeared on OFAC's sanctions list, and it had received "
    "1,250 USDT from one counterparty in 3 transfers. These public facts show why a reader might "
    "look closer. There are reasons for caution too. The history here is thin, a few transfers can "
    "be sent by anyone, and many wallets are often frozen together for one reason, so a single "
    "case says little on its own. A freeze is an issuer decision, and these facts do not show why "
    "it was made."
)


def test_the_facts_are_cut_at_their_date_and_name_no_wallet():
    facts = notes.case_facts(EDGES, X, T)
    texts = [f.text for f in facts]
    assert [f.when for f in facts] == sorted(f.when for f in facts)
    assert "On 2026-02-08, this wallet appeared on OFAC's sanctions list." in texts
    assert any("frozen in batch B1, of 2 wallets frozen together" in t for t in texts)
    assert any("received 1,250 USDT from counterparty N1 in 3 transfers" in t for t in texts)
    assert any("planted by a stranger" in t for t in texts)
    assert any("counterparty N1 was frozen by Tether" in t for t in texts)
    assert not any("released" in t or "court" in t for t in texts)  # after t, and undated
    for f in facts:
        assert not notes.ADDRESS.search(f.text + f.plain)
        assert not notes.INTERNAL_ID.search(f.plain)


def test_the_number_check_and_the_rules():
    assert notes.check_note(GOOD, FACTS) == []
    assert "1,300" in notes.check_note(GOOD.replace("1,250", "1,300"), FACTS)[0]
    assert (
        "2026-03-11" in notes.check_note(GOOD.replace("on 2026-02-08", "on 2026-03-11"), FACTS)[0]
    )
    banned = notes.check_note(GOOD.replace("look closer", "find it suspicious"), FACTS)
    assert any("banned" in p for p in banned)
    assert any("address" in p for p in notes.check_note(GOOD + f" See {X}.", FACTS))
    assert any(
        "internal id" in p for p in notes.check_note(GOOD.replace("one counterparty", "N1"), FACTS)
    )
    assert any("words" in p for p in notes.check_note("Tether froze this wallet.", FACTS))
    assert notes.check_note("In 2026, " + GOOD, FACTS) == []  # a year of a fact's date is allowed
    # A date written out is read as the date it names, so its day is not a stray number.
    long = GOOD.replace("on 2026-02-08", "on 8 February 2026")
    assert (
        notes.check_note(long.replace("froze on 2026-03-10", "froze on March 10, 2026"), FACTS)
        == []
    )
    assert (
        "2026-02-09"
        in notes.check_note(GOOD.replace("on 2026-02-08", "on 9 February 2026"), FACTS)[0]
    )


class Stand:
    """A stand-in for the laptop's model: the writer's drafts are given in order."""

    DOUBTS = '{"doubts": ["The history is thin.", "Many wallets were frozen together."]}'

    def __init__(self, drafts, finder='{"facts": ["F1", "F2", "F3", "F4"]}', doubts=DOUBTS):
        self.drafts, self.finder, self.doubts, self.prompts = list(drafts), finder, doubts, []

    def __call__(self, system: str, prompt: str, json_out: bool) -> str:
        self.prompts.append((system, prompt))
        if system == notes.FINDER:
            return self.finder
        if system == notes.DOUBTER:
            return self.doubts
        return self.drafts.pop(0)


def run(model, review=False):
    graph = notes.build(model, review)
    config = {"configurable": {"thread_id": "test"}}
    return graph, config, graph.invoke({"facts": [asdict(f) for f in FACTS]}, config)


def test_a_note_that_passes_waits_for_a_persons_yes():
    from langgraph.types import Command

    graph, config, state = run(Stand([GOOD]), review=True)
    waiting = state["__interrupt__"][0].value
    assert waiting == {"note": GOOD, "source": "model"}
    final = graph.invoke(Command(resume="yes"), config)
    assert (final["decision"], final["tries"], final["source"]) == ("yes", 1, "model")
    graph, config, _ = run(Stand([GOOD]), review=True)
    assert graph.invoke(Command(resume="no"), config)["decision"] == "no"


def test_two_failed_tries_give_the_fixed_template():
    bad = GOOD.replace("1,250", "1,300")
    model = Stand([bad, bad])
    _, _, state = run(model)
    assert state["source"] == "template" and state["tries"] == 2
    assert "failed these checks" in model.prompts[-1][1]  # the second try was told why
    assert state["note"].startswith("Public facts about this wallet")
    assert not notes.INTERNAL_ID.search(state["note"]) and not notes.ADDRESS.search(state["note"])
    _, _, state = run(Stand([bad, GOOD]))  # a second try that passes is kept
    assert (state["source"], state["tries"], state["problems"]) == ("model", 2, [])


def test_a_finder_that_answers_nonsense_falls_back_to_every_fact():
    _, _, state = run(Stand([GOOD], finder="not json"))
    assert state["chosen"] == ["F1", "F2", "F3", "F4"] and state["source"] == "model"


def test_a_doubt_that_breaks_the_wording_rules_never_reaches_the_writer():
    doubts = '{"doubts": ["The activity looks suspicious.", "The history is thin."]}'
    model = Stand([GOOD], doubts=doubts)
    _, _, state = run(model)
    assert state["doubts"] == ["The history is thin."]
    assert "suspicious" not in model.prompts[-1][1]  # the writer's prompt
    assert not any(notes.banned_words(p) for s, p in model.prompts if s == notes.WRITER)


def test_notes_are_saved_with_the_data_and_the_model_test_counts_only(tmp_path, monkeypatch):
    monkeypatch.setattr(notes, "NOTES", tmp_path / "notes")
    _, _, state = run(Stand([GOOD]))
    path = notes.save(X, T, {**state, "decision": "yes"}, "stand-in", tmp_path / "notes")
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["decision"] == "yes" and record["note"] == GOOD
    assert b"\r\n" not in path.read_bytes()

    def any_note(system, prompt, json_out):
        if system == notes.FINDER:
            return "{}"
        if system == notes.DOUBTER:
            return '{"doubts": []}'
        return "Too short."

    real = sorted(notes.DATA.joinpath("notes").glob("*.json"))
    report = notes.model_test(any_note, "stand-in", EDGES, n=5)
    assert report["notes"] == 2  # the two wallets Tether froze in the made-up facts
    assert sum(report["number_check"].values()) == 2
    assert report["number_check"]["template"] == 2
    assert not notes.ADDRESS.search(json.dumps(report))
    # the model test's notes go to NOTES as the test set it, never into the real data/notes
    assert len(list((tmp_path / "notes").glob("*.json"))) == 3
    assert sorted(notes.DATA.joinpath("notes").glob("*.json")) == real


@pytest.mark.parametrize("words", [79, 151])
def test_a_note_outside_80_to_150_words_fails(words):
    note = " ".join(["word"] * words)
    assert any("words" in p for p in notes.check_note(note, FACTS))
