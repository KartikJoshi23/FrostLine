"""The lock day's fingerprint check (plan 6.6; lock draft, section 0, step 1): every SHA-256 in
section 2 of the analysis lock, taken again from the files on this laptop, and the commit the Test
step will run on.

    uv run python -m frostline.qa.lockcheck

One line per file: "same", "DIFFERENT" or "MISSING", and "to record" with the full SHA-256 for
the files the draft leaves to the lock day. Then the commit of `main` and the start of the lock
file's own SHA-256. It changes no file; the data and model files exist only on the master laptop,
so the check runs there. It exits 1 when any file differs or is missing.

The lock file's full SHA-256 is printed only with --lock-sha, for the moment Kartik records the
lock: the Test step opens as soon as that value appears anywhere in progress.md
(frostline.features.build.lock_recorded), so a pasted printout must never hold it.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from frostline.config import FINAL, INTERIM, ROOT
from frostline.features import build

SECTION = re.compile(r"^## 2\. Fingerprints\n(.*?)^## 3\.", re.M | re.S)
SHA = re.compile(r"`([0-9a-f]{64})`")
FILE = re.compile(r"`([\w./-]+\.(?:toml|json|csv|parquet|joblib))`")
TABLES = {"**Data**": INTERIM, "**Model files**": FINAL / "models"}
SEED_LIST = FINAL / "seed_wallets.csv"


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
) -> list[Found]:
    results = []
    for path, expected in entries(lock, root=root, tables=tables, seed=seed):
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.qa.lockcheck")
    parser.add_argument("--lock", type=Path, default=build.LOCK)
    parser.add_argument("--lock-sha", action="store_true", help="print only the lock's SHA-256")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.lock_sha:
        print(sha256(args.lock))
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
    print(
        f"lock file  {args.lock.name}: SHA-256 begins {sha256(args.lock)[:12]}; Kartik records "
        "the full value (--lock-sha) in progress.md, section 8"
    )
    bad = [r for r in results if r.state in ("DIFFERENT", "MISSING")]
    print(f"{len(results) - len(bad)} of {len(results)} files found; {len(bad)} differ or missing")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
