"""The lock day's fingerprint check (plan 6.6; lock draft, section 0, step 1): every SHA-256 in
section 2 of the analysis lock, taken again from the files on this laptop, and the commit the Test
step will run on.

    uv run python -m frostline.qa.lockcheck

One line per file: "same", "DIFFERENT" or "MISSING", and "to record" with the full SHA-256 for
the files the draft leaves to the lock day. Then the commit of `main` and the start of the lock
file's own SHA-256. It changes no file; the data and model files exist only on the master laptop,
so the check runs there. It exits 1 when any file differs or is missing. Once the lock is
recorded, the registry is read from data/interim/registry-lock (`uv run python -m
frostline.registry.locked` builds it), since each daily list refreshes data/interim/registry.

The lock file's full SHA-256 is printed only with --lock-sha: the Test step opens as soon as that
value appears anywhere in progress.md (frostline.features.build.lock_recorded), so a pasted
printout must never hold it.

Kartik records the lock with one command (section 0, steps 2 to 4):

    uv run python -m frostline.qa.lockcheck record --names "..." --approved

It refuses unless every fingerprint is "same", the draft banner is gone, section 2 names the
commit whose code this laptop has, and main here holds everything on GitHub. Then it fills in
section 14 (the names and today's date, UTC), commits and pushes the lock file, writes its SHA-256
in progress.md (section 8), stamps it with OpenTimestamps and pushes progress.md and the proof.
Run again later, the same command asks the calendars for the proof's Bitcoin block.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from frostline.config import FINAL, INTERIM, ROOT
from frostline.features import build
from frostline.trial.daily import publish, run_git
from frostline.trial.stamp import StampError, ots_path, proof_summary, stamp_file, upgrade_file

SECTION = re.compile(r"^## 2\. Fingerprints\n(.*?)^## 3\.", re.M | re.S)
SHA = re.compile(r"`([0-9a-f]{64})`")
FILE = re.compile(r"`([\w./-]+\.(?:toml|json|csv|parquet|joblib))`")
TABLES = {"**Data**": INTERIM, "**Model files**": FINAL / "models"}
SEED_LIST = FINAL / "seed_wallets.csv"

BANNER = re.compile(r"^> \*\*DRAFT\b", re.M)
CODE = re.compile(r"^\| Code \| Commit `([0-9a-f]{40})`", re.M)
BLANK = re.compile(r"^Agreed by: _+ \(names\) · Date: _+$", re.M)
AGREED = re.compile(r"^Agreed by: [^_\n]+ · Date: \d{1,2} [A-Z][a-z]+ \d{4}$", re.M)
CODE_PATHS = ("src", "config", "pipelines", "pyproject.toml", "uv.lock")  # what the Test step runs
ROW = "| Ten rules and analysis lock |"  # progress.md, section 8
Git = Callable[[list[str]], tuple[int, str]]


class Refused(RuntimeError):
    """The lock is not recorded: a condition of section 0 is not met, and nothing was changed."""


@dataclass(frozen=True)
class Found:
    state: str  # same, DIFFERENT, MISSING or to record
    path: Path
    expected: str | None
    now: str | None


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def entries(
    lock: Path, *, root: Path = ROOT, tables: dict[str, Path] | None = None, seed: Path = SEED_LIST
) -> list[tuple[Path, str | None]]:
    """Each file of section 2 with the SHA-256 the lock gives, or None for a file whose value is
    taken on the lock day. A table's file names are read from its folder (data/interim/ for
    "Data", data/final/models/ for "Model files"); a name without a folder takes the folder of
    the name before it in the same row."""
    found = SECTION.search(lock.read_text(encoding="utf-8"))
    if not found:
        raise ValueError(f"{lock.name}: no section 2, Fingerprints")
    tables = TABLES if tables is None else tables
    base, out = root, []
    for line in found.group(1).splitlines():
        base = next((folder for mark, folder in tables.items() if line.startswith(mark)), base)
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.startswith("|") or len(cells) < 2 or cells[0] in ("What", "File"):
            continue
        what, value = cells[0], cells[1]
        digest = SHA.search(value)
        names = FILE.findall(what)
        if not names and what.startswith("Seed list"):
            out.append((seed, digest.group(1) if digest else None))
            continue
        folder = Path()
        for name in names:
            folder = Path(name).parent if "/" in name else folder
            out.append((base / folder / Path(name).name, digest.group(1) if digest else None))
    return out


def check(
    lock: Path = build.LOCK,
    *,
    root: Path = ROOT,
    tables: dict[str, Path] | None = None,
    seed: Path = SEED_LIST,
    progress: Path = build.PROGRESS,
) -> list[Found]:
    """Once the lock is recorded, the registry is taken from its locked copy: each daily list
    refreshes data/interim/registry, as the live trial needs (frostline.registry.locked)."""
    from frostline.registry import locked

    recorded = build.lock_recorded(lock, progress)
    results = []
    for path, expected in entries(lock, root=root, tables=tables, seed=seed):
        if recorded and path == build.REGISTRY:
            path = locked.OUT / build.REGISTRY.name
        now = sha256(path) if path.is_file() else None
        if now is None:
            state = "MISSING"
        elif expected is None:
            state = "to record"
        else:
            state = "same" if now == expected else "DIFFERENT"
        results.append(Found(state, path, expected, now))
    return results


def _git(*args: str) -> str:
    done = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False
    )
    return done.stdout.strip() if done.returncode == 0 else ""


def lock_row(text: str, *, sha: str | None = None, block: str, notes: str | None = None) -> str:
    """progress.md with the lock's row of section 8 rewritten: its SHA-256, Bitcoin block and
    notes cells (None keeps a cell as it is)."""
    lines = text.split("\n")
    at = [i for i, line in enumerate(lines) if line.startswith(ROW)]
    if len(at) != 1:
        raise Refused(f"progress.md has {len(at)} rows starting {ROW!r}; section 8 needs one")
    cells = [c.strip() for c in lines[at[0]].strip().strip("|").split("|")]
    if len(cells) != 5:
        raise Refused("progress.md, section 8: the lock's row does not have its five cells")
    if sha is not None:
        cells[2] = f"SHA-256 `{sha}`"
    cells[3] = block
    if notes is not None:
        cells[4] = notes
    lines[at[0]] = "| " + " | ".join(cells) + " |"
    return "\n".join(lines)


def _rewrite(path: Path, change: Callable[[str], str]) -> None:
    """Rewrite a text file through `change`, byte for byte otherwise (its line endings kept)."""
    path.write_bytes(change(path.read_bytes().decode("utf-8")).encode("utf-8"))


def _when(now: datetime) -> str:
    return f"{now.day} {now:%B %Y}, {now:%H:%M} UTC"


def _ready(lock: Path, text: str, repo: Path, git: Git, where: dict[str, Any]) -> str:
    """Refuse unless the lock may be recorded now (section 0, step 1); returns its code commit."""
    if BANNER.search(text):
        raise Refused("the draft banner is still at the top of the lock file (section 0, step 1)")
    bad = [r for r in check(lock, **where) if r.state != "same"]
    if bad:
        raise Refused(
            "fingerprints of section 2 not the same: "
            + ", ".join(f"{r.path.name} {r.state}" for r in bad)
        )
    code = CODE.search(text)
    if not code:
        raise Refused("section 2 names no code commit (`Commit` and its 40 characters)")
    if git(["fetch", "--quiet", "origin"])[0]:
        raise Refused("GitHub could not be reached to compare main with this laptop")
    if git(["status", "--porcelain", "--untracked-files=no"])[1]:
        raise Refused("tracked files have changes here; commit or undo them first")
    status, behind = git(["rev-list", "--count", "HEAD..origin/main"])
    if status or behind.strip() != "0":
        raise Refused("main on GitHub has commits this laptop lacks; pull, then check again")
    if git(["diff", "--quiet", code.group(1), "HEAD", "--", *CODE_PATHS])[0]:
        raise Refused(
            f"the code here is not that of section 2's commit {code.group(1)[:12]}; "
            "write the commit of main in section 2 and check again"
        )
    return code.group(1)


def _commit_lock(
    names: str | None, lock: Path, repo: Path, git: Git, clock: Callable[[], datetime]
) -> None:
    """Fill in section 14 if it is blank, then commit and push the lock file on its own."""
    before = lock.read_bytes()
    text = before.decode("utf-8")
    if BLANK.search(text):
        names = " ".join((names or "").split())
        if not names or "_" in names:
            raise Refused('section 14 is blank: give the names, --names "..."')
        today = clock()
        agreed = f"Agreed by: {names} · Date: {today.day} {today:%B %Y}"
        lock.write_bytes(BLANK.sub(lambda _: agreed, text, count=1).encode("utf-8"))
    elif not AGREED.search(text):
        raise Refused("section 14 is neither blank nor filled in (Agreed by: names · Date: date)")
    said = publish([lock], "The analysis lock", git, repo)
    if said.startswith("not published"):
        lock.write_bytes(before)
        raise Refused(f"the lock file: {said}")
    if said.startswith("committed, not pushed"):
        raise Refused(f"the lock file is {said}, then run the same command again")
    rel = lock.relative_to(repo).as_posix()
    if git(["hash-object", "--no-filters", rel])[1] != git(["rev-parse", f"HEAD:{rel}"])[1]:
        raise Refused(f"{rel} here is not byte for byte the file committed in main")


def record(
    names: str | None,
    *,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
    repo: Path = ROOT,
    git: Git | None = None,
    stamp: Callable[[Path], Path] = stamp_file,
    upgrade: Callable[[Path], bool] = upgrade_file,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    say: Callable[[str], None] = print,
    where: dict[str, Any] | None = None,
) -> None:
    """Record the analysis lock (section 0, steps 2 to 4), or finish a recording left halfway:
    each step is skipped once done, so the same command can always be run again."""
    run = git or (lambda args: run_git(args, repo))
    proof = ots_path(lock)
    if build.lock_recorded(lock, progress):
        say("recorded before: progress.md holds the lock's SHA-256")
    else:
        code = _ready(lock, lock.read_bytes().decode("utf-8"), repo, run, where or {})
        _commit_lock(names, lock, repo, run, clock)
        digest, rel = sha256(lock), lock.relative_to(repo).as_posix()
        commit = run(["log", "-1", "--format=%H", "--", rel])[1]
        notes = (
            f"Recorded {_when(clock())}: `{rel}` as committed in `{commit[:12]}` (code commit "
            f"`{code[:12]}`). The Test step is open from here (plan 6.6)"
        )
        _rewrite(progress, lambda t: lock_row(t, sha=digest, block="Not stamped yet", notes=notes))
        say(f"recorded: progress.md, section 8 (the lock's SHA-256 begins {digest[:12]})")
    if not proof.exists():
        try:
            stamp(lock)
        except StampError as exc:
            say(f"not stamped yet: {exc}; run the same command again")
        else:
            block = f"Pending (stamped {_when(clock())})"
            _rewrite(progress, lambda t: lock_row(t, block=block))
            say(f"stamped: {proof.name}; Bitcoin confirms it within hours (run this again then)")
    else:
        if not proof_summary(proof)["bitcoin_heights"]:
            upgrade(proof)
        found = proof_summary(proof, lock)
        if not found["matches_file"]:
            raise Refused(f"{proof.name} is not the proof of the lock file as it is now")
        if found["bitcoin_heights"]:
            block = f"{min(found['bitcoin_heights']):,}"
            _rewrite(progress, lambda t: lock_row(t, block=block))
            say(f"Bitcoin block {block} holds the lock's stamp")
        else:
            say("the proof has no Bitcoin block yet; run this again in a few hours")
    said = publish([progress, proof], "The analysis lock, recorded", run, repo)
    say(f"progress.md and the proof: {said}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.qa.lockcheck")
    parser.add_argument("command", nargs="?", choices=["record"], help="record the lock (Kartik)")
    parser.add_argument("--lock", type=Path, default=build.LOCK)
    parser.add_argument("--lock-sha", action="store_true", help="print only the lock's SHA-256")
    parser.add_argument("--names", help="record: who agreed, as section 14 shows them")
    parser.add_argument("--approved", action="store_true", help="record: Kartik approves, now")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.lock_sha:
        print(sha256(args.lock))
        return 0
    if args.command == "record":
        if not args.approved:
            print("refused: the lock is recorded only with Kartik's approval: add --approved")
            return 1
        try:
            record(args.names, lock=args.lock)
        except Refused as exc:
            print(f"refused: {exc}")
            return 1
        return 0

    results = check(args.lock)
    for r in results:
        where = r.path.relative_to(ROOT).as_posix() if r.path.is_relative_to(ROOT) else r.path
        line = f"{r.state:10} {where}"
        if r.state == "DIFFERENT":
            line += f"  (lock {r.expected[:12]}..., now {r.now[:12]}...)"
        elif r.state == "to record":
            line += f"  {r.now}"
        print(line)
    head, upstream = _git("rev-parse", "HEAD"), _git("rev-parse", "origin/main")
    clean = not _git("status", "--porcelain", "--untracked-files=no")
    print(
        f"code       commit {head or 'unknown'}; tracked files unchanged: "
        f"{'yes' if clean else 'no'}; same as origin/main: {'yes' if head == upstream else 'no'}"
    )
    if build.lock_recorded(args.lock):
        state = "recorded in progress.md, section 8"
    else:
        state = 'Kartik records it with `lockcheck record --names "..." --approved`'
    print(f"lock file  {args.lock.name}: SHA-256 begins {sha256(args.lock)[:12]}; {state}")
    bad = [r for r in results if r.state in ("DIFFERENT", "MISSING")]
    print(f"{len(results) - len(bad)} of {len(results)} files found; {len(bad)} differ or missing")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
