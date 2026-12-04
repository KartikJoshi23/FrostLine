"""The lock day's fingerprint check (frostline.qa.lockcheck) on a made-up lock and made-up files."""

from __future__ import annotations

import hashlib

from frostline.features import build
from frostline.models import p5
from frostline.qa import lockcheck

LOCK = """# Analysis lock (draft)

## 2. Fingerprints

| What | SHA-256 or version |
|---|---|
| Code | Commit `4f7fbf785f1b167cb710bc30f275944c0a18910a`, the Tune run |
| `config/settings.toml` | `{settings}`, after `lock_target` changed (before, `8e2cd722…`) |
| Reports, 3 December (`reports/a.json`, `b.json`) | Taken on the lock day |
| Seed list, fixed 26 November 2026 | `{seed}` |

**Data** (`data/interim/`, as in `data/MANIFEST.csv`; never committed):

| File | SHA-256 |
|---|---|
| `transfers/transfers.parquet` (cleaned transfers) | `{transfers}` |

**Model files** (`data/final/models/` on the master laptop):

| File | SHA-256 |
|---|---|
| `lightgbm-with_balance.joblib` (**the kept model**) | `{model}` |
| `checklist-with_balance.joblib` | `{missing}` |

## 3. The ten rules
"""


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def made_up(tmp_path):
    root, interim, models = tmp_path / "repo", tmp_path / "interim", tmp_path / "models"
    files = {
        root / "config" / "settings.toml": b"[trial]\n",
        root / "reports" / "a.json": b"{}\n",
        root / "reports" / "b.json": b"[]\n",
        tmp_path / "seed_wallets.csv": b"wallet\n",
        interim / "transfers" / "transfers.parquet": b"changed since the draft",
        models / "lightgbm-with_balance.joblib": b"the kept model",
    }
    for path, data in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    lock = tmp_path / "analysis-lock.md"
    lock.write_text(
        LOCK.format(
            settings=sha(b"[trial]\n"),
            seed=sha(b"wallet\n"),
            transfers=sha(b"as in the draft"),
            model=sha(b"the kept model"),
            missing=sha(b"never made"),
        ),
        encoding="utf-8",
    )
    where = {
        "root": root,
        "tables": {"**Data**": interim, "**Model files**": models},
        "seed": tmp_path / "seed_wallets.csv",
    }
    return lock, where


def test_every_fingerprint_is_taken_again_and_compared(tmp_path):
    lock, where = made_up(tmp_path)
    got = {r.path.relative_to(tmp_path).as_posix(): r for r in lockcheck.check(lock, **where)}
    assert {k: r.state for k, r in got.items()} == {
        "repo/config/settings.toml": "same",
        "repo/reports/a.json": "to record",
        "repo/reports/b.json": "to record",  # the folder of the name before it
        "seed_wallets.csv": "same",
        "interim/transfers/transfers.parquet": "DIFFERENT",
        "models/lightgbm-with_balance.joblib": "same",
        "models/checklist-with_balance.joblib": "MISSING",
    }
    assert got["repo/reports/b.json"].now == sha(b"[]\n")  # the value to write in
    assert got["repo/config/settings.toml"].expected == sha(b"[trial]\n")  # not the older one


def test_the_drafted_lock_lists_every_file_the_test_step_reads():
    names = {p.name for p, _ in lockcheck.entries(build.LOCK)}
    assert set(p5.locked_models(build.LOCK)) <= names  # the nine model files
    assert {"settings.toml", "p5_tune.json", "seed_wallets.csv", "transfers.parquet"} <= names
    assert {"wallets.parquet", "features-learn.parquet", "features-test.parquet"} <= names


def test_a_printout_never_holds_the_full_sha_of_the_lock(tmp_path, capsys):
    lock, _ = made_up(tmp_path)
    full = sha(lock.read_bytes())
    lockcheck.main(["--lock", str(lock)])
    out = capsys.readouterr().out
    assert full not in out and full[:12] in out  # pasted into progress.md, it opens nothing
    assert lockcheck.main(["--lock", str(lock), "--lock-sha"]) == 0
    assert capsys.readouterr().out.strip() == full
