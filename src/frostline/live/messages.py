"""The messages the live service sends to the dashboard (plan 7.2, 7.3.4), and what they may show
(10.1, rules 4 and 12):

- no message carries a score, and nothing is ever sent on-chain;
- a full address appears only for a wallet whose freeze has executed: in freeze, release and
  destroy messages. A vote shows the short form, the first character and the last four
  ("T…9xQ2");
- transfers appear only as counts and amount bands per second, never with an address.

Kinds: block, transfers, vote, freeze, release, destroy, trial_reveal and health. Every message has
its kind and "at", the block time in milliseconds (for health, the time it was made).
"""

from __future__ import annotations

import re

KINDS = ("block", "transfers", "vote", "freeze", "release", "destroy", "trial_reveal", "health")
FULL_ADDRESS_KINDS = ("freeze", "release", "destroy", "trial_reveal")
BANDS = (
    (0.0, "under 10"),
    (10.0, "10 to 1,000"),
    (1_000.0, "1,000 to 100,000"),
    (100_000.0, "100,000 and over"),
)
VOTE_STAGES = {"Submission": "proposed", "Confirmation": "signed", "Execution": "executed"}
ACTIONS = {"addBlackList": "freeze", "removeBlackList": "release", "destroyBlackFunds": "destroy"}
T_ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}")


def short(address: str) -> str:
    """The short form of an address that is not frozen (plan 7.2)."""
    return f"{address[0]}…{address[-4:]}"


def band(usdt: float) -> str:
    name = BANDS[0][1]
    for floor, label in BANDS:
        if usdt >= floor:
            name = label
    return name


def make(kind: str, at: int, **fields) -> dict:
    if kind not in KINDS:
        raise ValueError(f"unknown message kind {kind!r}")
    return {"kind": kind, "at": int(at), **fields}


def full_addresses(message: dict) -> set[str]:
    """Every full address a message shows, wherever it sits."""
    found: set[str] = set()

    def walk(value) -> None:
        if isinstance(value, str):
            found.update(T_ADDRESS.findall(value))
        elif isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, list | tuple):
            for v in value:
                walk(v)

    walk(message)
    return found


def check(messages: list[dict]) -> list[str]:
    """The problems in a run of messages under the rules above: a full address outside a message
    about a wallet whose freeze has executed, or a score anywhere."""
    frozen: set[str] = set()
    problems = []
    for m in messages:
        if m["kind"] in ("freeze", "destroy"):
            frozen.add(m.get("wallet", ""))
        if m["kind"] == "trial_reveal" and m.get("frozenUtc"):
            frozen.add(m.get("wallet", ""))  # a reveal is made only after the freeze (P12)
        shown = full_addresses(m)
        if m["kind"] not in FULL_ADDRESS_KINDS and shown:
            problems.append(f"{m['kind']} message shows a full address")
        elif shown - frozen - ({m.get("wallet")} if m["kind"] == "release" else set()):
            problems.append(f"{m['kind']} message shows a wallet not frozen")
        if any("score" in k for k in m):
            problems.append(f"{m['kind']} message carries a score")
    return problems
