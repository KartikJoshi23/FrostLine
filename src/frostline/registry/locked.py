"""The registry and the evidence graph as the analysis lock fixed them (plan 6.6).

From the lock day on, each daily list refreshes the registry and the evidence graph in place
(data/interim/registry and data/interim/kg), because the live trial needs the latest votes. A step
that reads the Test months must see them as they were locked instead, or its result would depend on
the day it ran. The raw event files are append-only and pulls.jsonl logs how many lines each pull
added, so the registry of any earlier pull can be built again. This module builds the registry
after each logged pull, newest first, keeps the one whose wallets file has the SHA-256 the lock
lists (section 2), and refuses if none has. The evidence graph is then built from it. P13's rerun
from raw reads the raw files as they stood at that pull (raw_as_locked).

    uv run python -m frostline.registry.locked   # build or check data/interim/registry-lock
"""

from __future__ import annotations

import hashlib
import re
import shutil
import sys
import tempfile
from pathlib import Path

import polars as pl

from frostline import kg
from frostline.config import INTERIM
from frostline.features import build
from frostline.jsonl import read_jsonl
from frostline.registry import build as registry_build
from frostline.registry.pull import TRONGRID_RAW

OUT = INTERIM / "registry-lock"
KG_OUT = INTERIM / "kg-lock"
FILES = {  # the names pulls.jsonl logs, and the raw files in data/raw/trongrid
    "AddedBlackList": "AddedBlackList.jsonl",
    "RemovedBlackList": "RemovedBlackList.jsonl",
    "DestroyedBlackFunds": "DestroyedBlackFunds.jsonl",
    "Submission": "Submission.jsonl",
    "Execution": "Execution.jsonl",
    "proposal_transactions": "proposal-transactions.jsonl",
}
ROW = re.compile(r"^\| `registry/wallets\.parquet` \| `([0-9a-f]{64})` \|", re.M)


class Refused(RuntimeError):
    """The registry as locked cannot be had."""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def locked_sha(lock: Path = build.LOCK) -> str:
    """The SHA-256 the lock lists for the registry's wallets file."""
    found = ROW.search(lock.read_text(encoding="utf-8"))
    if not found:
        raise Refused(f"{lock.name} lists no SHA-256 for registry/wallets.parquet (section 2)")
    return found.group(1)


def cuts(raw: Path = TRONGRID_RAW) -> list[dict[str, int]]:
    """The lines of each raw file after each logged pull, the newest pull first."""
    total = dict.fromkeys(FILES, 0)
    out = []
    for pull in read_jsonl(raw / "pulls.jsonl"):
        total = {k: total[k] + int(pull["added"].get(k, 0)) for k in FILES}
        out.append(total)
    return out[::-1]


def _cut(raw: Path, into: Path, lines: dict[str, int]) -> None:
    into.mkdir(parents=True)
    for name, n in lines.items():
        rows = (raw / FILES[name]).read_bytes().splitlines(keepends=True)
        if len(rows) < n:
            raise Refused(f"{FILES[name]} has {len(rows)} lines, fewer than its pulls added ({n})")
        (into / FILES[name]).write_bytes(b"".join(rows[:n]))


def _find(raw: Path, work: Path, want: str) -> tuple[Path, Path]:
    """Under `work`: the raw files cut after the newest logged pull whose registry's wallets file
    has the SHA-256 `want`, and that registry."""
    for i, lines in enumerate(cuts(raw)):
        cut, built = work / f"raw-{i}", work / f"registry-{i}"
        _cut(raw, cut, lines)
        registry_build.build(cut, built)
        if sha256(built / "wallets.parquet") == want:
            return cut, built
    raise Refused(
        "no logged pull rebuilds the registry the lock lists (data/raw/trongrid/pulls.jsonl); "
        "the raw event files may have been changed"
    )


def _rebuild(raw: Path, out: Path, kg_out: Path, want: str) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=".registry-lock-", dir=out.parent))
    try:
        _, built = _find(raw, work, want)
        shutil.rmtree(out, ignore_errors=True)
        shutil.move(built, out)
        kg.build(out, kg_out)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def raw_as_locked(
    into: Path, raw: Path = TRONGRID_RAW, lock: Path = build.LOCK, progress: Path = build.PROGRESS
) -> Path:
    """The raw event files as they stood after the pull whose registry the lock lists, written to
    `into` (a new folder): what P1's build reads when P13's rerun from raw runs on the registry as
    locked (section 5, item 13). Refused as ensure() is."""
    if not build.lock_recorded(lock, progress):
        raise Refused("the analysis lock is not recorded: until then steps read P1's own registry")
    into.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=".raw-lock-", dir=into.parent))
    try:
        cut, _ = _find(raw, work, locked_sha(lock))
        shutil.move(cut, into)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return into


def ensure(
    raw: Path = TRONGRID_RAW,
    out: Path = OUT,
    kg_out: Path = KG_OUT,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
) -> Path:
    """The wallets file of the registry as locked: checked against the lock's SHA-256 each time,
    and built again (with its evidence graph) when it is missing or differs."""
    if not build.lock_recorded(lock, progress):
        raise Refused("the analysis lock is not recorded: until then steps read P1's own registry")
    want = locked_sha(lock)
    wallets = out / "wallets.parquet"
    if not (wallets.is_file() and sha256(wallets) == want):
        _rebuild(raw, out, kg_out, want)
    elif not (kg_out / "edges.parquet").is_file():
        kg.build(out, kg_out)
    return wallets


def edges(kg_out: Path = KG_OUT, transfer: Path = kg.TRANSFER_EDGES, **where: Path) -> pl.DataFrame:
    """The evidence graph as locked: the base facts from the locked registry, and the P4 transfer
    facts (built from the main pull, which the daily list does not touch)."""
    ensure(kg_out=kg_out, **where)
    return kg.load_edges(kg_out / "edges.parquet", transfer)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args:
        print("usage: python -m frostline.registry.locked")
        return 2
    try:
        wallets = ensure()
    except Refused as e:
        print(f"refused: {e}")
        return 1
    n = pl.read_parquet(wallets, columns=["wallet"]).height
    print(f"registry as locked: {wallets} ({n} wallets), SHA-256 begins {sha256(wallets)[:12]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
