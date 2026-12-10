"""The rerun from raw (plan 9.2, P13: "Clean rerun matches"). On the master laptop, every pipeline
step is run again from the raw files, and the outputs are compared with what was there before.

    uv run python -m frostline.qa.rerun            # the plan: which steps, in which order
    uv run python -m frostline.qa.rerun --run      # run them, then compare

- Steps that fetch anything are never run: trongrid_events (TronGrid) and main_pull (its quality
  checks ask TronGrid). The raw files they wrote are the inputs of the rerun.
- Steps that read Test months run only once the analysis lock is recorded (plan 6.6). GraphSAGE
  is tried before the lock only (plan 3.3, 6.6): once it is recorded the step refuses, so the
  rerun leaves it out, and its report stays as the lock fixed it.
- Once the lock is recorded, the rerun runs on the registry as locked (section 5, item 13). Each
  daily list refreshes P1's registry and evidence graph in place, so for the run they are the
  locked ones (frostline.registry.locked), and P1's build reads the raw event files as they stood
  at the pull the lock fixed. The refreshed files are put back afterwards, even after a failure.
- Before the run, the SHA-256 of every data file (data/MANIFEST.csv's scan) and every report is
  taken; after it, they are taken again. The rerun matches when nothing changed, apart from files
  that hold the time of their own run (listed in VOLATILE). A file that holds that time inside it
  (a run_id or run_at column, or such a key at the top of a JSON file) is compared on everything
  else in it.
- The steps run with their asset checks: a failed blocking check stops the run (it is reported,
  never skipped).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import Any

import polars as pl

from frostline import kg
from frostline.config import DATA, ROOT
from frostline.features import build
from frostline.registry import build as registry_build
from frostline.registry import locked

FETCHING = frozenset({"trongrid_events", "main_pull"})
BEFORE_LOCK = frozenset({"p5_graphsage"})  # refused once the lock is recorded
VOLATILE = ("queries.jsonl", "summary.json", "mlflow", "p5_tune.json", ".parquet.lock")
RUN_TIME = ("run_id", "run_at")  # a column, or a key at the top of a JSON file
WITHOUT_RUN_TIME = "without run time "  # begins a fingerprint taken without that time
SWAPPED = ((registry_build.OUT, locked.OUT), (kg.OUT, locked.KG_OUT))  # P1's folder, the locked one
REPORT = ROOT / "reports" / "p13_rerun.json"


def after_lock(name: str) -> bool:
    return name.endswith("_test") or name in {"waterfall_steps"}


def plan(names: list[str], lock_recorded: bool) -> list[str]:
    def runs(name: str) -> bool:
        if name in FETCHING:
            return False
        return name not in BEFORE_LOCK if lock_recorded else not after_lock(name)

    return [n for n in names if runs(n)]


def digest(path: Path) -> str:
    """The SHA-256 of a file; for a file that holds the time of its own run inside it, of the rest
    of it: a parquet file's schema and rows (as CSV) without its run_id or run_at column, a JSON
    file without such a top-level key."""
    if path.suffix == ".parquet":
        drop = [c for c in RUN_TIME if c in pl.scan_parquet(path).collect_schema().names()]
        if drop:
            frame = pl.read_parquet(path).drop(drop)
            h = hashlib.sha256(str(dict(frame.schema)).encode())
            for part in frame.iter_slices(200_000):
                h.update(part.write_csv(include_header=False).encode())
            return WITHOUT_RUN_TIME + h.hexdigest()
    elif path.suffix == ".json":
        try:
            content = json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            content = None
        if isinstance(content, dict) and any(k in content for k in RUN_TIME):
            rest = json.dumps({k: v for k, v in content.items() if k not in RUN_TIME})
            return WITHOUT_RUN_TIME + hashlib.sha256(rest.encode()).hexdigest()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprints(roots: list[Path]) -> dict[str, str]:
    out = {}
    for root in roots:
        if not root.exists():
            continue
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            rel = path.relative_to(ROOT).as_posix()
            if any(v in rel for v in VOLATILE):
                continue
            out[rel] = digest(path)
    return out


def compare(before: dict[str, str], after: dict[str, str]) -> dict[str, list[str]]:
    return {
        "changed": sorted(k for k in before.keys() & after.keys() if before[k] != after[k]),
        "missing": sorted(before.keys() - after.keys()),
        "new": sorted(after.keys() - before.keys()),
    }


@contextmanager
def on_the_registry_as_locked(
    work: Path, folders: tuple[tuple[Path, Path], ...] = SWAPPED
) -> Iterator[dict[str, Any]]:
    """For the run, each locked file in place of the daily list's refreshed one in P1's folders,
    and the run config that has P1's build read the raw event files as they stood at the locked
    pull. The refreshed files are put back afterwards, even when the run fails."""
    locked.ensure()
    raw = locked.raw_as_locked(work / "raw")
    aside: list[tuple[Path, Path | None]] = []
    try:
        for i, (p1, lock_dir) in enumerate(folders):
            for src in sorted(p for p in lock_dir.iterdir() if p.is_file()):
                here, keep = p1 / src.name, None
                if here.exists():
                    keep = work / "refreshed" / str(i) / src.name
                    keep.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(here, keep)
                aside.append((here, keep))
                p1.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, here)
        yield {"ops": {"freeze_registry": {"config": {"raw_dir": str(raw)}}}}
    finally:
        for here, keep in aside:
            if keep is None:
                here.unlink(missing_ok=True)
            else:
                shutil.copy2(keep, here)


def run(steps: list[str], run_config: dict[str, Any], defs: Any = None) -> Any:
    """Materialize the steps with their asset checks, so a failed blocking check stops the run."""
    import dagster as dg

    if defs is None:
        from pipelines.definitions import defs
    return dg.materialize(
        [*defs.assets, *defs.asset_checks],
        selection=dg.AssetSelection.assets(*steps),
        run_config=run_config,
        raise_on_error=False,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.qa.rerun")
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    from pipelines.definitions import defs

    names = [a.key.to_user_string() for a in defs.assets]
    lock_recorded = build.lock_recorded()
    steps = plan(names, lock_recorded)
    print("rerun from raw, in dependency order: " + ", ".join(steps))
    if not args.run:
        return 0
    roots = [DATA / "interim", DATA / "final", ROOT / "reports"]
    with tempfile.TemporaryDirectory(prefix="frostline-rerun-") as work:
        try:
            with (
                on_the_registry_as_locked(Path(work)) if lock_recorded else nullcontext({})
            ) as run_config:
                before = fingerprints(roots)
                result = run(steps, run_config, defs)
                after = fingerprints(roots)
        except locked.Refused as e:
            print(f"refused: {e}")
            return 1
    diff = compare(before, after)
    report = {
        "steps": steps,
        "registry": "as locked" if lock_recorded else "P1's own",
        "success": bool(result.success),
        "matches": bool(result.success) and not any(diff.values()),
        **diff,
        "without_run_time": sorted(k for k, v in after.items() if v.startswith(WITHOUT_RUN_TIME)),
    }
    REPORT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in report.items()}))
    return 0 if report["matches"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
