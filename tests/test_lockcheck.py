"""The lock day's fingerprint check (frostline.qa.lockcheck) on a made-up lock and made-up files."""

from __future__ import annotations

import hashlib
import subprocess
from datetime import UTC, datetime

import pytest
from opentimestamps.core.notary import BitcoinBlockHeaderAttestation, PendingAttestation
from opentimestamps.core.timestamp import Timestamp

from frostline.features import build
from frostline.models import p5
from frostline.qa import lockcheck
from frostline.trial import stamp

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


# --- recording the lock (section 0, steps 2 to 4) -------------------------------------------------

READY = """# FrostLine: analysis lock
{banner}
## 2. Fingerprints

| What | SHA-256 or version |
|---|---|
| Code | Commit `{code}`, the commit of `main` the Test step runs on |
| `config/settings.toml` | `{settings}` |
| Seed list, fixed 26 November 2026 | `{seed}` |

**Model files** (`data/final/models/` on the master laptop):

| File | SHA-256 |
|---|---|
| `lightgbm-with_balance.joblib` (**the kept model**) | `{model}` |

## 3. The ten rules

## 14. Agreement

Agreed by: ________ (names) · Date: ________
"""
PROGRESS = """# Progress

## 8. Locks, seals and live lists

| Item | Target date | SHA-256 or Merkle root | Bitcoin block | Notes |
|---|---|---|---|---|
| Ten rules and analysis lock | 5 Dec 2026 | – | – | Written here when Kartik records the lock |
"""
NOW = datetime(2026, 12, 5, 13, 40, tzinfo=UTC)


class Calendar:
    """A calendar that answers at once with a pending attestation, and with a Bitcoin block when
    asked again."""

    def __init__(self, url: str):
        self.url = url

    def submit(self, digest, timeout=None):
        t = Timestamp(digest)
        t.attestations.add(PendingAttestation("https://alice.btc.calendar.opentimestamps.org"))
        return t

    def get_timestamp(self, commitment, timeout=None):
        t = Timestamp(commitment)
        t.attestations.add(BitcoinBlockHeaderAttestation(926_100))
        return t


def git(repo, *args) -> str:
    done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def shown(origin, path: str) -> bytes:
    """A file as GitHub (here, the bare origin) holds it on main."""
    done = subprocess.run(["git", "show", f"main:{path}"], cwd=origin, capture_output=True)
    return done.stdout


def a_clone(origin, to):
    subprocess.run(
        ["git", "clone", "--quiet", str(origin), str(to)], check=True, capture_output=True
    )
    for key, value in (
        ("user.name", "Test"),
        ("user.email", "test@example.invalid"),
        ("commit.gpgsign", "false"),
        ("core.autocrlf", "false"),
    ):
        git(to, "config", key, value)
    return to


def ready_to_lock(tmp_path, *, banner: bool = False):
    """A repository and its origin: the code committed, then a lock naming that commit, every
    fingerprint the same and section 14 blank."""
    origin = tmp_path / "origin.git"
    subprocess.run(
        ["git", "init", "--bare", "--quiet", "--initial-branch=main", str(origin)], check=True
    )
    repo = a_clone(origin, tmp_path / "repo")
    git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    files = {
        repo / ".gitattributes": b"* text=auto eol=lf\n",
        repo / "src" / "code.py": b"print('the Test step')\n",
        repo / "config" / "settings.toml": b"[trial]\n",
        repo / "progress.md": PROGRESS.encode("utf-8"),
        tmp_path / "seed_wallets.csv": b"wallet\n",
        tmp_path / "models" / "lightgbm-with_balance.joblib": b"the kept model",
    }
    for path, data in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    git(repo, "add", ".")
    git(repo, "commit", "--quiet", "-m", "the code")
    lock = repo / "docs" / "analysis-lock.md"
    lock.parent.mkdir()
    text = READY.format(
        banner="\n> **DRAFT, written 2 December 2026. This is not the lock yet.**\n"
        if banner
        else "",
        code=git(repo, "rev-parse", "HEAD"),
        settings=sha(b"[trial]\n"),
        seed=sha(b"wallet\n"),
        model=sha(b"the kept model"),
    )
    lock.write_bytes(text.encode("utf-8"))
    git(repo, "add", ".")
    git(repo, "commit", "--quiet", "-m", "the lock-day values")
    git(repo, "push", "--quiet", "-u", "origin", "main")
    kw = {
        "lock": lock,
        "progress": repo / "progress.md",
        "repo": repo,
        "stamp": lambda f: stamp.stamp_file(f, calendar=Calendar),
        "upgrade": lambda f: stamp.upgrade_file(f, calendar=Calendar),
        "clock": lambda: NOW,
        "where": {
            "root": repo,
            "tables": {"**Model files**": tmp_path / "models"},
            "seed": tmp_path / "seed_wallets.csv",
        },
    }
    return origin, kw


def lock_row(progress) -> str:
    rows = progress.read_text(encoding="utf-8").splitlines()
    return next(line for line in rows if line.startswith(lockcheck.ROW))


def test_the_lock_is_recorded_in_one_step_and_stamped(tmp_path):
    origin, kw = ready_to_lock(tmp_path)
    lock, progress, repo, said = kw["lock"], kw["progress"], kw["repo"], []
    lockcheck.record("A. One, B. Two", say=said.append, **kw)

    assert "\nAgreed by: A. One, B. Two · Date: 5 December 2026\n" in lock.read_text("utf-8")
    full = sha(lock.read_bytes())
    assert build.lock_recorded(lock, progress)  # the Test step opens
    assert f"| SHA-256 `{full}` | Pending (stamped 5 December 2026, 13:40 UTC) |" in lock_row(
        progress
    )
    assert shown(origin, "docs/analysis-lock.md") == lock.read_bytes()  # pushed as recorded
    assert full in shown(origin, "progress.md").decode("utf-8")
    assert shown(origin, "docs/analysis-lock.md.ots") == stamp.ots_path(lock).read_bytes()
    assert stamp.proof_summary(stamp.ots_path(lock), lock)["matches_file"]

    def commit(ref):
        return [x for x in git(repo, "show", "--name-only", "--format=%s", ref).splitlines() if x]

    assert commit("HEAD") == [
        "The analysis lock, recorded",
        "docs/analysis-lock.md.ots",
        "progress.md",
    ]
    assert commit("HEAD~1") == ["The analysis lock", "docs/analysis-lock.md"]  # on its own
    assert not any(full in line for line in said)  # a printout never holds it

    said.clear()
    lockcheck.record(None, say=said.append, **kw)  # hours later: Bitcoin's block
    assert said[0].startswith("recorded before") and said[1].startswith("Bitcoin block 926,100")
    assert f"| SHA-256 `{full}` | 926,100 |" in lock_row(progress)
    assert shown(origin, "docs/analysis-lock.md") == lock.read_bytes()  # never edited after
    assert stamp.proof_summary(stamp.ots_path(lock), lock)["bitcoin_heights"] == [926_100]


@pytest.mark.parametrize("spoil", ["banner", "fingerprint", "code", "behind", "names"])
def test_the_lock_is_not_recorded_while_anything_is_unsettled(tmp_path, spoil):
    origin, kw = ready_to_lock(tmp_path, banner=spoil == "banner")
    repo = kw["repo"]
    if spoil == "fingerprint":
        (tmp_path / "models" / "lightgbm-with_balance.joblib").write_bytes(b"fitted again")
    elif spoil == "code":  # code pushed after the commit the lock names
        (repo / "src" / "code.py").write_bytes(b"print('changed')\n")
        git(repo, "commit", "--quiet", "-am", "a later change")
        git(repo, "push", "--quiet")
    elif spoil == "behind":  # another laptop pushed
        other = a_clone(origin, tmp_path / "other")
        (other / "notes.md").write_bytes(b"a note\n")
        git(other, "add", ".")
        git(other, "commit", "--quiet", "-m", "a note")
        git(other, "push", "--quiet")
    before = {p: p.read_bytes() for p in (kw["lock"], kw["progress"])}
    head = git(repo, "rev-parse", "HEAD")

    with pytest.raises(lockcheck.Refused):
        lockcheck.record("" if spoil == "names" else "A. One", say=lambda _: None, **kw)
    assert {p: p.read_bytes() for p in before} == before  # nothing changed
    assert git(repo, "rev-parse", "HEAD") == head and not stamp.ots_path(kw["lock"]).exists()
    assert not build.lock_recorded(kw["lock"], kw["progress"])


def test_recording_needs_kartiks_approval_at_that_moment(tmp_path, capsys):
    lock, _ = made_up(tmp_path)
    assert lockcheck.main(["record", "--lock", str(lock), "--names", "A. One"]) == 1
    assert "approval" in capsys.readouterr().out


def test_the_real_lock_and_progress_have_what_the_record_step_fills_in():
    text = build.LOCK.read_text(encoding="utf-8")
    assert lockcheck.CODE.search(text)
    assert lockcheck.BLANK.search(text) or lockcheck.AGREED.search(text)
    progress = build.PROGRESS.read_text(encoding="utf-8")
    row = next(line for line in progress.splitlines() if line.startswith(lockcheck.ROW))
    block = [c.strip() for c in row.strip().strip("|").split("|")][3]  # "–", pending or a block
    assert lockcheck.lock_row(progress, block=block) == progress  # one row, five cells, kept as is


def test_once_recorded_the_registry_is_read_from_its_locked_copy(tmp_path, monkeypatch):
    from frostline.registry import locked

    interim = tmp_path / "interim"
    (interim / "registry").mkdir(parents=True)
    (interim / "registry" / "wallets.parquet").write_bytes(b"refreshed by a daily list")
    (tmp_path / "registry-lock").mkdir()
    (tmp_path / "registry-lock" / "wallets.parquet").write_bytes(b"as locked")
    lock = tmp_path / "analysis-lock.md"
    lock.write_text(
        "## 2. Fingerprints\n\n**Data** (`data/interim/`):\n\n| File | SHA-256 |\n|---|---|\n"
        f"| `registry/wallets.parquet` | `{sha(b'as locked')}` |\n\n## 3. The ten rules\n",
        encoding="utf-8",
    )
    progress = tmp_path / "progress.md"
    progress.write_text("not recorded\n", encoding="utf-8")
    monkeypatch.setattr(build, "REGISTRY", interim / "registry" / "wallets.parquet")
    monkeypatch.setattr(locked, "OUT", tmp_path / "registry-lock")
    where = {"tables": {"**Data**": interim}, "progress": progress}
    assert [r.state for r in lockcheck.check(lock, **where)] == ["DIFFERENT"]
    progress.write_text(f"| lock | SHA-256 `{sha(lock.read_bytes())}` |\n", encoding="utf-8")
    (found,) = lockcheck.check(lock, **where)
    assert (found.state, found.path) == ("same", tmp_path / "registry-lock" / "wallets.parquet")
