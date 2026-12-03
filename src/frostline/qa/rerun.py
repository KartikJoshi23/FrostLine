"""The rerun from raw (plan 9.2, P13: "Clean rerun matches"). On the master laptop, every pipeline
step is run again from the raw files, and the outputs are compared with what was there before.

    uv run python -m frostline.qa.rerun            # the plan: which steps, in which order
    uv run python -m frostline.qa.rerun --run      # run them, then compare

- Steps that fetch anything are never run: trongrid_events (TronGrid) and main_pull (its quality
  checks ask TronGrid). The raw files they wrote are the inputs of the rerun.
- Steps that read Test months run only once the analysis lock is recorded (plan 6.6).
- Before the run, the SHA-256 of every data file (data/MANIFEST.csv's scan) and every report is
  taken; after it, they are taken again. The rerun matches when nothing changed, apart from files
  that hold the time of their own run (listed in VOLATILE).
- Blocking asset checks still stop the run (a failed check is reported, never skipped).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from frostline.config import DATA, ROOT
from frostline.features import build

FETCHING = frozenset({"trongrid_events", "main_pull"})
VOLATILE = ("queries.jsonl", "summary.json", "mlflow", "p5_tune.json", ".parquet.lock")
REPORT = ROOT / "reports" / "p13_rerun.json"


def after_lock(name: str) -> bool:
    return name.endswith("_test") or name in {"waterfall_steps"}


def plan(names: list[str], lock_recorded: bool) -> list[str]:
    return [n for n in names if n not in FETCHING and (lock_recorded or not after_lock(n))]


def fingerprints(roots: list[Path]) -> dict[str, str]:
    out = {}
    for root in roots:
        if not root.exists():
            continue
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            rel = path.relative_to(ROOT).as_posix()
            if any(v in rel for v in VOLATILE):
                continue
            out[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def compare(before: dict[str, str], after: dict[str, str]) -> dict[str, list[str]]:
    return {
        "changed": sorted(k for k in before.keys() & after.keys() if before[k] != after[k]),
        "missing": sorted(before.keys() - after.keys()),
        "new": sorted(after.keys() - before.keys()),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.qa.rerun")
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    import dagster as dg
    from pipelines.definitions import defs

    names = [a.key.to_user_string() for a in defs.assets]
    steps = plan(names, build.lock_recorded())
    print("rerun from raw, in dependency order: " + ", ".join(steps))
    if not args.run:
        return 0
    roots = [DATA / "interim", DATA / "final", ROOT / "reports"]
    before = fingerprints(roots)
    result = dg.materialize(
        list(defs.assets), selection=dg.AssetSelection.keys(*steps), raise_on_error=False
    )
    after = fingerprints(roots)
    diff = compare(before, after)
    report = {
        "steps": steps,
        "success": bool(result.success),
        "matches": bool(result.success) and not any(diff.values()),
        **diff,
    }
    REPORT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in report.items()}))
    return 0 if report["matches"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
