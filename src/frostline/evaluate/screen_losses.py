"""The live screen's losses on the Test months (analysis lock, section 6; plan 6.9, step 1).

    uv run --all-extras python -m frostline.evaluate.screen_losses   # reports/p5_screen_test.json

Each day the live list reads only the wallets that moved the most USDT in the last 7 days: the
top 3,000 network-wide, counted with the hash-sample weights (lock, section 6). On the Tune
months this screen would have kept 6 of the kept model's 52 replay warnings and 3 of its 15
right ones; the lock reports the same count on the Test months after the lock. This step makes
that count.

It replays the Test days as the Test step did (frostline.models.p5, test): the kept model on its
main features, its line, and the registry and evidence graph as locked. Only the kept model is
scored, since the warnings, the screen numbers and the judging do not depend on the other
models. Before it counts anything, it checks that its warnings are judged exactly as the Test
step's were (reports/p5_test.json, test_replay), and stops if they are not. Then replay.screen
keeps each day's highest wallets up to the cap, for each screen number, and counts the
warnings, and the right ones, that would have been kept. Nothing about the screen changes: its
number and cap are the locked ones. The report holds counts only, no address (plan 10.1).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import polars as pl

from frostline import kg
from frostline.clean import transfers as clean
from frostline.config import ROOT
from frostline.evaluate import replay
from frostline.features import build
from frostline.models import p5

REPORT = ROOT / "reports" / "p5_screen_test.json"
FEATURE_SET = "with_balance"  # the Test step's main column (p5.test)


def same_as_test_step(mine: dict, theirs: dict) -> None:
    """Stop unless this replay's warnings are judged exactly as the Test step's were: the same
    workload, the same right and wrong warnings, the same caught and missed votes."""
    keys = sorted(set(mine) | set(theirs))
    differ = {k: (mine.get(k), theirs.get(k)) for k in keys if mine.get(k) != theirs.get(k)}
    if differ:
        raise ValueError(
            "this replay of the Test months differs from the Test step's (reports/p5_test.json, "
            f"test_replay): {differ}; nothing written"
        )


def losses(
    out_dir: Path = build.OUT,
    transfers_dir: Path | None = None,
    registry_path: Path = build.REGISTRY,
    edges: pl.DataFrame | None = None,
    models_dir: Path = p5.MODELS,
    tune_report: Path | None = None,
    test_report: Path | None = None,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
) -> dict:
    """The Test replay's warnings that the locked screen would keep, by screen number."""
    if not build.lock_recorded(lock, progress):
        raise PermissionError(
            "the Test months stay shut until the analysis lock is recorded (plan 6.6)"
        )
    tuned = json.loads((tune_report or p5.REPORT).read_text(encoding="utf-8"))
    tested = json.loads((test_report or p5.TEST_REPORT).read_text(encoding="utf-8"))
    kept, line = tuned["kept_model"]["name"], tuned["kept_model"]["line"]
    name = f"{kept}-{FEATURE_SET}.joblib"
    p5.check_model_files(models_dir, [name], lock)
    model = joblib.load(models_dir / name)
    folder = transfers_dir or clean.OUT
    registry = pl.read_parquet(registry_path)
    facts = build.local_facts(kg.load_edges() if edges is None else edges)
    days = replay.split_days("test")
    main = f"{kept}|{FEATURE_SET}"
    rows = replay.score(
        days,
        pl.read_parquet(folder / "transfers.parquet"),
        registry,
        pl.read_parquet(folder / "guarded.parquet"),
        facts,
        "test",
        {main: (model, FEATURE_SET)},
    )
    warnings = replay.warn(rows, main, line)
    mine = {"per_month": replay.per_month(warnings, days)} | replay.judge(
        warnings, rows, registry, days
    )
    same_as_test_step(mine, tested.get("test_replay") or {})
    return {
        "kept_model": {"name": kept, "feature_set": FEATURE_SET, "line": line},
        "days": {"first": str(days[0].date()), "last": str(days[-1].date()), "count": len(days)},
        "screen_cap_per_day": replay.rules()["screen_max_per_day"],
        "screen_number": tuned["screen"]["choice"],
        "screen": replay.screen(rows, warnings, registry),
        "test_replay": mine,
        "statement": p5.STATEMENT,
    }


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args:
        print("usage: python -m frostline.evaluate.screen_losses")
        return 2
    from frostline.registry import locked

    # The registry and evidence graph as locked, as the Test step read them (plan 6.6).
    try:
        report = losses(registry_path=locked.ensure(), edges=locked.edges())
    except locked.Refused as e:
        print(f"refused: {e}")
        return 1
    p5.write_report(report, REPORT)
    number = report["screen_number"]
    got = report["screen"][number]
    print(
        f"the live screen ({number}, {report['screen_cap_per_day']:,} a day) would keep "
        f"{got['warnings_kept']} of {got['warnings']} Test warnings and {got['right_kept']} of "
        f"{got['right']} right ones; wrote {REPORT}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
