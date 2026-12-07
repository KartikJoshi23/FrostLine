"""P9: the AI helpers of plan 3.8, short notes in plain words about one frozen wallet.

    uv run python -m frostline.ai.notes --latest       # one note, then a person's yes or no
    uv run python -m frostline.ai.notes --sample 20    # the model test of 3.8: 20 notes, no review

Three helpers run on the laptop's own model (Ollama; default Qwen3 4B), in a LangGraph graph:

1. Fact finder: picks the facts that matter, by their ids only, from the case's dated facts
   (kg.facts_as_of at t). It reads no internet and sees no address: wallets carry internal ids.
   It cannot change a number, since the note's numbers are checked against the facts.
2. Doubter: argues against reading much into the case: planted junk, thin history, a very busy
   wallet, a batch effect.
3. Writer: 80 to 150 words with both sides, under the wording rules of 10.2.

Then normal code checks the note: every number and date in it must appear in the facts, and it
holds no banned word (10.2), no address, no internal id, and 80 to 150 words. A failed note goes
back to the writer once; after two failed tries a fixed template is used. Last, a person reads
the note and says yes or no (LangGraph's interrupt). Only a yes is kept for the dashboard.

Notes here cover wallets Tether has frozen, from public facts only (3.8, a). Notes on trial
warnings stay with the sealed list on the laptop that seals it (3.8, b) and are not made here.
Notes go to data/notes/ (never committed); the model test writes reports/p9_helpers.json, which
holds aggregates only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TypedDict

import polars as pl

from frostline import kg
from frostline.clean import transfers as clean
from frostline.config import DATA, ROOT
from frostline.qa.wording import banned_words

NOTES = DATA / "notes"
REPORT = ROOT / "reports" / "p9_helpers.json"
DEFAULT_MODEL = "qwen3:4b"
MAX_TRIES = 2
WORDS = (80, 150)
TOP_COUNTERPARTIES = 8
UNDER_A_MINUTE = 60.0

ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}|0x[0-9a-fA-F]{40}")
INTERNAL_ID = re.compile(r"\b[FNBV]\d+\b")
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
NUMBER = re.compile(
    r"(?<![\w.])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w])|(?<![\w.,])\d+(?:\.\d+)?(?![\w])"
)
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’,.-]*")
THINKING = re.compile(r"<think>.*?</think>", re.S)

# Plain words for the nodes a fact can name; ids stay inside the helpers.
LIST_NAME = {"OFAC": "OFAC's sanctions list", "EU": "the EU's sanctions list"}
LIST_NAME |= {"UK": "the UK's sanctions list", "NBCTF": "Israel's NBCTF list"}

Model = Callable[[str, str, bool], str]


# --- the case -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Fact:
    """One public fact about the case: its id, its date, and two wordings of it, one with the
    internal ids the helpers use and one in plain words for the template."""

    id: str
    when: str
    text: str
    plain: str


def _day(ts: datetime | None) -> str:
    return ts.strftime("%Y-%m-%d") if ts is not None else ""


def _usdt(micro: int | float) -> str:
    return f"{round(micro / clean.MICRO):,}"


def case_facts(edges: pl.DataFrame, wallet: str, t: datetime) -> list[Fact]:
    """The case's facts as of t (plan 3.7: undated facts and facts known after t never count),
    in date order, with internal ids for every other wallet, vote and batch."""
    node = f"wallet:{wallet}"
    mine = kg.facts_as_of(edges, node, t).sort("known_from", "relation", "src", "dst")
    known = edges.filter(kg.known_at(pl.col("known_from"), t))
    out: list[tuple[datetime, str, str]] = []
    batches: dict[str, str] = {}
    for r in mine.iter_rows(named=True):
        rel, when, other = (
            r["relation"],
            r["known_from"],
            r["dst"] if r["src"] == node else r["src"],
        )
        if rel == "vote_to_freeze":
            words = "a public vote to freeze this wallet started"
            out.append((when, words, words))
        elif rel == "froze":
            words = "Tether froze this wallet"
            out.append((when, words, words))
        elif rel == "released":
            words = "the issuer released this wallet"
            out.append((when, words, words))
        elif rel == "destroyed_funds":
            words = "the issuer destroyed the frozen funds of this wallet"
            out.append((when, words, words))
        elif rel == "listed_on":
            name = LIST_NAME.get(other.split(":", 1)[1], "a sanctions list")
            words = f"this wallet appeared on {name}"
            out.append((when, words, words))
        elif rel == "in_batch":
            bid = batches.setdefault(other, f"B{len(batches) + 1}")
            size = known.filter((pl.col("relation") == "in_batch") & (pl.col("dst") == other))
            n = size.height
            if n == 1:
                text = f"this wallet was frozen on its own, in batch {bid}"
                plain = "this wallet was frozen on its own, with no other wallet"
            else:
                text = f"this wallet was frozen in batch {bid}, of {n:,} wallets frozen together"
                plain = f"this wallet was frozen in a batch of {n:,} wallets frozen together"
            out.append((when, text, plain))
    out += _transfer_facts(known, node)
    out.sort(key=lambda x: (x[0], x[1]))
    return [
        Fact(
            id=f"F{i}",
            when=_day(when),
            text=f"On {_day(when)}, {text}.",
            plain=f"On {_day(when)}, {plain}.",
        )
        for i, (when, text, plain) in enumerate(out, start=1)
    ]


def _transfer_facts(known: pl.DataFrame, node: str) -> list[tuple[datetime, str, str]]:
    """The transfer facts (P4, on the laptop with the main pull): per counterparty and direction,
    the USDT and transfers known by t, the largest TOP_COUNTERPARTIES; and whether a counterparty
    had been frozen by then. No counterparty is named."""
    if "amount_micro" not in known.columns:
        return []
    paid = known.filter(
        pl.col("relation").is_in(["paid", "paid_by_stranger"])
        & ((pl.col("src") == node) | (pl.col("dst") == node))
    )
    if paid.is_empty():
        return []
    sides = (
        paid.with_columns(
            pl.when(pl.col("dst") == node).then(pl.col("src")).otherwise(pl.col("dst")).alias("cp"),
            (pl.col("dst") == node).alias("inbound"),
        )
        .group_by("cp", "inbound", "relation")
        .agg(
            pl.col("amount_micro").sum(),
            pl.col("transfers").sum(),
            pl.col("known_from").max(),
        )
        .sort(["amount_micro", "cp"], descending=[True, False])
        .head(TOP_COUNTERPARTIES)
    )
    frozen = kg.frozen_from(known).select(
        (pl.lit("wallet:") + pl.col("wallet")).alias("cp"), "frozen_from"
    )
    sides = sides.join(frozen, on="cp", how="left")
    ids: dict[str, str] = {}
    out = []
    for r in sides.iter_rows(named=True):
        nid = ids.setdefault(r["cp"], f"N{len(ids) + 1}")
        usdt, k = _usdt(r["amount_micro"]), f"{r['transfers']:,}"
        planted = " in small transfers that count as planted by a stranger (plan 2.4)"
        how = planted if r["relation"] == "paid_by_stranger" else ""
        if r["inbound"]:
            got = f"this wallet had received {usdt} USDT from"
            text = f"{got} counterparty {nid} in {k} transfers{how}"
            plain = f"{got} one counterparty in {k} transfers{how}"
        else:
            text = f"this wallet had sent {usdt} USDT to counterparty {nid} in {k} transfers"
            plain = f"this wallet had sent {usdt} USDT to one counterparty in {k} transfers"
        out.append((r["known_from"], text, plain))
        if r["frozen_from"] is not None:
            words = "a counterparty of this wallet was frozen by Tether"
            out.append((r["frozen_from"], f"counterparty {nid} was frozen by Tether", words))
    return out


# --- the checks ---------------------------------------------------------------------------------


MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
_MONTH = "|".join(MONTHS)
LONG_DATES = (  # "20 October 2026" and "October 20, 2026", read as 2026-10-20
    (re.compile(rf"\b(\d{{1,2}}) ({_MONTH}),? (\d{{4}})\b"), (3, 2, 1)),
    (re.compile(rf"\b({_MONTH}) (\d{{1,2}}),? (\d{{4}})\b"), (3, 1, 2)),
)


def _numbers(text: str) -> set[str]:
    """Every date (as YYYY-MM-DD, however it is written) and every other number in the text."""
    dates = set(DATE.findall(text))
    rest = DATE.sub(" ", text)
    for pattern, (y, m, d) in LONG_DATES:
        for match in pattern.finditer(rest):
            month = MONTHS.index(match.group(m)) + 1
            dates.add(f"{match.group(y)}-{month:02d}-{int(match.group(d)):02d}")
        rest = pattern.sub(" ", rest)
    return dates | set(NUMBER.findall(rest))


def allowed(facts: list[Fact]) -> set[str]:
    """Every number and date the facts hold, and the years of their dates."""
    out: set[str] = set()
    for f in facts:
        out |= _numbers(f.text)
        if f.when:
            out.add(f.when[:4])
    return out


def check_note(note: str, facts: list[Fact]) -> list[str]:
    """The number check of 3.8 and the rules every note keeps. Empty when the note passes."""
    problems = []
    stray = sorted(_numbers(note) - allowed(facts))
    if stray:
        problems.append(f"numbers or dates not in the facts: {', '.join(stray)}")
    banned = banned_words(note)
    if banned:
        problems.append(f"banned words (plan 10.2): {', '.join(banned)}")
    if ADDRESS.search(note):
        problems.append("an address")
    if INTERNAL_ID.search(note):
        problems.append("an internal id (F1, N1, B1 or V1)")
    words = len(WORD.findall(note))
    if not WORDS[0] <= words <= WORDS[1]:
        problems.append(f"{words} words, not {WORDS[0]} to {WORDS[1]}")
    return problems


def template(facts: list[Fact]) -> str:
    """The fixed note used after two failed tries: the facts in plain words, in date order."""
    body = " ".join(f.plain for f in facts) if facts else "No dated public fact was found."
    return (
        f"Public facts about this wallet, in date order. {body} A freeze is an issuer decision, "
        "and these facts alone do not show why it was made."
    )


# --- the helpers --------------------------------------------------------------------------------

# The wording rules of 10.2, said without the words they ban (a model tends to echo words it is
# shown); normal code checks the note against the banned list itself.
RULES = (
    "Wording: describe what the facts say and never judge the wallet or its owner, in either "
    "direction. A freeze is an issuer decision, not a finding about anyone. Use phrases such as "
    "'wallet Tether froze on [date]', 'a public vote to freeze started', 'released by the "
    "issuer', 'resembles wallets that were later frozen' and 'not enough history'. Make no claim "
    "that anything is a record or unique."
)

FINDER = (
    "You are the fact finder. You read a numbered list of public facts about one wallet. Pick "
    "the facts a reader needs to understand the case. Answer only with JSON: "
    '{"facts": ["F1", "F3"]}. Use only ids from the list. Never change or add a fact.'
)
DOUBTER = (
    "You are the doubter. Argue against reading much into these facts. Consider: planted junk "
    "(small transfers a stranger can send), thin history, a very busy wallet, and a batch effect "
    "(many wallets frozen together for one reason). Answer only with JSON: "
    '{"doubts": ["one short sentence", "..."]}, at most three. Use no number that is not in '
    "the facts. " + RULES
)
WRITER = (
    "You are the writer. Write one plain paragraph of six or seven full sentences, about 110 "
    "words, about this wallet for a dashboard: first what the facts show, then the doubts, then "
    "what a reader should keep in mind. Call it 'this wallet'. "
    "Never write an address or an id such as F1, N1, B1 or V1. Copy every number and date exactly "
    "as the facts write it, and use no other number or date. " + RULES
)


class State(TypedDict, total=False):
    facts: list[dict]
    chosen: list[str]
    doubts: list[str]
    note: str
    tries: int
    problems: list[str]
    history: list[list[str]]
    source: str
    decision: str


def _facts(state: State) -> list[Fact]:
    return [Fact(**f) for f in state["facts"]]


def _table(facts: list[Fact]) -> str:
    return "\n".join(f"{f.id}: {f.text}" for f in facts)


def _json(text: str, key: str) -> list[str]:
    text = THINKING.sub("", text)
    match = re.search(r"\{.*\}", text, re.S)
    try:
        value = json.loads(match.group(0))[key] if match else []
    except (json.JSONDecodeError, KeyError, TypeError):
        return []
    return [str(v).strip() for v in value if str(v).strip()] if isinstance(value, list) else []


def build(model: Model, review: bool = True):
    """The helpers' graph. With review, it stops before saving and waits for a person's answer
    (resume with Command(resume="yes") or "no")."""
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import interrupt

    def fact_finder(state: State) -> State:
        facts = _facts(state)
        ids = {f.id for f in facts}
        picked = [i for i in _json(model(FINDER, _table(facts), True), "facts") if i in ids]
        return {"chosen": picked or [f.id for f in facts]}

    def doubter(state: State) -> State:
        facts = [f for f in _facts(state) if f.id in state["chosen"]]
        doubts = _json(model(DOUBTER, _table(facts), True), "doubts")
        # A doubt that breaks the wording rules never reaches the writer.
        return {"doubts": [d for d in doubts if not banned_words(d)][:3]}

    def writer(state: State) -> State:
        facts = [f for f in _facts(state) if f.id in state["chosen"]]
        prompt = f"Facts:\n{_table(facts)}\n\nDoubts:\n" + "\n".join(state.get("doubts", []))
        if state.get("problems"):
            prompt += "\n\nYour last draft failed these checks: " + "; ".join(state["problems"])
            prompt += ". Write it again"
            short = len(WORD.findall(state.get("note", ""))) < WORDS[0]
            prompt += ", with more sentences." if short else "."
        note = THINKING.sub("", model(WRITER, prompt, False)).strip()
        return {"note": note, "tries": state.get("tries", 0) + 1, "source": "model"}

    def number_check(state: State) -> State:
        problems = check_note(state["note"], _facts(state))
        return {"problems": problems, "history": [*state.get("history", []), problems]}

    def fixed(state: State) -> State:
        return {"note": template(_facts(state)), "source": "template", "problems": []}

    def person(state: State) -> State:
        answer = interrupt({"note": state["note"], "source": state["source"]})
        return {"decision": "yes" if str(answer).strip().lower() in ("y", "yes") else "no"}

    done = "person" if review else END

    def route(state: State) -> str:
        if not state["problems"]:
            return done
        return "writer" if state["tries"] < MAX_TRIES else "template"

    g = StateGraph(State)
    for name, step in [
        ("fact_finder", fact_finder),
        ("doubter", doubter),
        ("writer", writer),
        ("number_check", number_check),
        ("template", fixed),
    ]:
        g.add_node(name, step)
    g.add_edge(START, "fact_finder")
    g.add_edge("fact_finder", "doubter")
    g.add_edge("doubter", "writer")
    g.add_edge("writer", "number_check")
    g.add_conditional_edges(
        "number_check", route, {done: done, "writer": "writer", "template": "template"}
    )
    if review:
        g.add_node("person", person)
        g.add_edge("person", END)
    g.add_edge("template", done)
    return g.compile(checkpointer=InMemorySaver())


def ollama(name: str = DEFAULT_MODEL) -> Model:
    """The laptop's own model through Ollama: no data leaves the laptop (3.8)."""
    from langchain_ollama import ChatOllama

    plain = ChatOllama(model=name, temperature=0, seed=42, reasoning=False, num_ctx=4096)
    as_json = ChatOllama(
        model=name, temperature=0, seed=42, reasoning=False, num_ctx=4096, format="json"
    )

    def call(system: str, prompt: str, json_out: bool) -> str:
        reply = (as_json if json_out else plain).invoke([("system", system), ("human", prompt)])
        return str(reply.content)

    return call


# --- running it ---------------------------------------------------------------------------------


def case_id(wallet: str, t: datetime) -> str:
    return hashlib.sha256(f"{wallet}|{t.isoformat()}".encode()).hexdigest()[:16]


def write(model: Model, wallet: str, t: datetime, edges: pl.DataFrame, review: bool = True):
    """Runs the helpers on one case. With review, returns (graph, config) stopped at the person;
    without, the final state."""
    facts = case_facts(edges, wallet, t)
    graph = build(model, review)
    config = {"configurable": {"thread_id": case_id(wallet, t)}}
    state = graph.invoke({"facts": [asdict(f) for f in facts]}, config)
    return (graph, config, state) if review else state


def save(
    wallet: str, t: datetime, state: dict, model_name: str, folder: Path | None = None
) -> Path:
    """A note for a wallet Tether froze, kept with the data (never in git). The folder is NOTES
    as it is when the note is saved, so a test that points NOTES elsewhere never writes into the
    real data/notes."""
    folder = NOTES if folder is None else folder
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{case_id(wallet, t)}.json"
    record = {
        "wallet": wallet,
        "as_of": t.isoformat(),
        "note": state["note"],
        "source": state["source"],
        "tries": state.get("tries", 0),
        "decision": state.get("decision", "not reviewed"),
        "model": model_name,
        "written": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")
    return path


def frozen_wallets(edges: pl.DataFrame) -> pl.DataFrame:
    """wallet, frozen_from: every wallet Tether froze, latest first."""
    return kg.frozen_from(edges).sort(["frozen_from", "wallet"], descending=[True, False])


def model_test(
    model: Model, model_name: str, edges: pl.DataFrame, n: int = 20, seed: int = 42
) -> dict[str, Any]:
    """The test of 3.8: the model writes the same n notes (frozen wallets drawn with a fixed
    seed, as of now). Counts only: notes that passed the number check at once, after a second
    try, or not at all (the template), and seconds per note."""
    now = datetime.now(UTC)
    pool = frozen_wallets(edges)
    picked = pool.sample(min(n, pool.height), seed=seed)["wallet"].to_list() if pool.height else []
    seconds, outcome = [], {"first_try": 0, "second_try": 0, "template": 0}
    for wallet in picked:
        start = time.perf_counter()
        state = write(model, wallet, now, edges, review=False)
        seconds.append(time.perf_counter() - start)
        if state["source"] == "template":
            outcome["template"] += 1
        else:
            outcome["first_try" if state["tries"] == 1 else "second_try"] += 1
        save(wallet, now, state, model_name)
    return {
        "model": model_name,
        "notes": len(picked),
        "number_check": outcome,
        "seconds": {
            "mean": round(sum(seconds) / len(seconds), 1) if seconds else None,
            "max": round(max(seconds), 1) if seconds else None,
            "under_a_minute": sum(s < UNDER_A_MINUTE for s in seconds),
        },
        "rule": (
            "Plan 3.8: each candidate writes the same 20 notes; the one with the fewest "
            "number-check failures that writes a note in under a minute on the master laptop is "
            "kept. Seconds measured on the laptop that ran this."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    from langgraph.types import Command

    parser = argparse.ArgumentParser(prog="python -m frostline.ai.notes")
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--latest", action="store_true", help="the latest wallet Tether froze")
    what.add_argument("--sample", type=int, help="the model test of 3.8 on this many notes")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    edges = kg.load_edges()
    model = ollama(args.model)
    if args.sample:
        report = model_test(model, args.model, edges, args.sample)
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(report, indent=1))
        return 0
    latest = frozen_wallets(edges).head(1)
    if latest.is_empty():
        print("no wallet Tether froze is known on this laptop")
        return 1
    wallet, now = latest["wallet"][0], datetime.now(UTC)
    graph, config, state = write(model, wallet, now, edges, review=True)
    pending = state["__interrupt__"][0].value
    print(f"\n{pending['note']}\n\n({pending['source']}; {state.get('tries', 0)} tries)")
    answer = input("Keep this note for the dashboard? yes or no: ")
    final = graph.invoke(Command(resume=answer), config)
    print(f"saved to {save(wallet, now, final, args.model)} with decision {final['decision']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
