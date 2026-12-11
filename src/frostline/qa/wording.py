"""The wording check of plan 10.2 for outputs: "An automated check searches outputs, dashboard text
and AI notes for banned words." The dashboard's own text has its check in dashboard/src; this one
reads the aggregate reports (reports/), the public trial files (trial/) and the AI notes
(data/notes/, once P9's helpers write any).

    uv run python -m frostline.qa.wording [PATH ...]

It prints each file with the names of the banned words it holds, never the text around them, and
exits 1 when any is found. "innocent" is allowed only in "simulated innocent wallet" (D3).
"""

from __future__ import annotations

import re
import sys
from collections.abc import Iterable
from pathlib import Path

from frostline.config import DATA, ROOT

TARGETS = (ROOT / "reports", ROOT / "trial", DATA / "notes")
# .html and .svg: the slide pages and figures of the final deck (reports/deck, GS16)
SUFFIXES = {".json", ".md", ".txt", ".csv", ".html", ".svg"}

# Plan 10.2, "Do not say"; the same list as dashboard/src/lib/checks.ts.
BANNED: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\blaunderers?\b", re.I), "launderer"),
    (re.compile(r"\bcriminals?\b", re.I), "criminal"),
    (re.compile(r"\billicit\b", re.I), "illicit"),
    (re.compile(r"\bsuspicious\b", re.I), "suspicious"),
    (re.compile(r"\bis laundering\b", re.I), "is laundering"),
    (re.compile(r"\bprobability of crime\b", re.I), "probability of crime"),
    (re.compile(r"\bguilt(y)?\b", re.I), "guilt"),
    (re.compile(r"\brisk of crime\b", re.I), "risk of crime"),
    (re.compile(r"\bclean wallets?\b", re.I), "clean wallet"),
    (re.compile(r"(?<!simulated )\binnocent\b", re.I), "innocent"),
    (re.compile(r"\blegitimate\b", re.I), "legitimate"),
    (re.compile(r"\bcleared\b", re.I), "cleared"),
    (re.compile(r"\bfalse positives?\b", re.I), "false positive"),
    (re.compile(r"\bwrongly frozen\b", re.I), "wrongly frozen"),
    (re.compile(r"\bcashed out\b", re.I), "cashed out"),
    (re.compile(r"\bwe knew\b", re.I), "we knew"),
    (re.compile(r"\bwe predicted\b", re.I), "we predicted"),
    (re.compile(r"\baccused\b", re.I), "accused"),
    (re.compile(r"\bcharged\b", re.I), "charged"),
    (re.compile(r"\bthe (first|only|best)\b", re.I), "first, only, best"),
    (re.compile(r"\bsafe\b", re.I), "safe"),
]


def banned_words(text: str) -> list[str]:
    return [name for pattern, name in BANNED if pattern.search(text)]


def files(targets: Iterable[Path]) -> list[Path]:
    found = []
    for target in targets:
        if target.is_file():
            found.append(target)
        elif target.is_dir():
            found += sorted(p for p in target.rglob("*") if p.is_file() and p.suffix in SUFFIXES)
    return found


def scan(targets: Iterable[Path] = TARGETS) -> dict[str, list[str]]:
    """File -> the banned words it holds; files without any are left out."""
    out = {}
    for path in files(targets):
        hits = banned_words(path.read_text(encoding="utf-8", errors="replace"))
        if hits:
            out[str(path)] = hits
    return out


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    found = scan([Path(a) for a in args] if args else TARGETS)
    for path, hits in found.items():
        print(f"{path}: {', '.join(hits)}")
    print("wording check: " + ("no banned words" if not found else f"{len(found)} files to fix"))
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
