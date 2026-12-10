"""The registry as locked (frostline.registry.locked): rebuilt from the raw files of a logged pull
and kept only if its wallets file has the SHA-256 the lock lists."""

import hashlib
import json

import polars as pl
import pytest

from frostline.registry import locked


def fake_registry(raw_dir, out_dir):
    """Stands in for P1's build: a wallets file that depends on every raw line."""
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = {k: (raw_dir / f).read_text(encoding="utf-8") for k, f in locked.FILES.items()}
    pl.DataFrame([lines]).write_parquet(out_dir / "wallets.parquet")
    return {"audit_differences": []}


def fake_graph(registry, out):
    out.mkdir(parents=True, exist_ok=True)
    pl.DataFrame({"src": ["issuer:tether"], "dst": [registry.name]}).write_parquet(
        out / "edges.parquet"
    )
    return {}


@pytest.fixture
def calls(monkeypatch):
    seen = {"registry": 0, "graph": 0}

    def registry(raw_dir, out_dir):
        seen["registry"] += 1
        return fake_registry(raw_dir, out_dir)

    def graph(registry_dir, out):
        seen["graph"] += 1
        return fake_graph(registry_dir, out)

    monkeypatch.setattr(locked.registry_build, "build", registry)
    monkeypatch.setattr(locked.kg, "build", graph)
    return seen


def raw_files(tmp_path, pulls):
    """Append-only raw files after the given pulls, and their log."""
    raw = tmp_path / "raw"
    raw.mkdir()
    total = dict.fromkeys(locked.FILES, 0)
    for added in pulls:
        for k, n in added.items():
            total[k] += n
    for k, f in locked.FILES.items():
        rows = "".join(json.dumps({"kind": k, "n": i}) + "\n" for i in range(total[k]))
        (raw / f).write_text(rows, encoding="utf-8", newline="\n")
    log = "".join(json.dumps({"added": added}) + "\n" for added in pulls)
    (raw / "pulls.jsonl").write_text(log, encoding="utf-8", newline="\n")
    return raw


def sha_after(tmp_path, raw, lines):
    """The wallets file's SHA-256 after a pull that left these lines."""
    cut, out = tmp_path / "expected-raw", tmp_path / "expected"
    locked._cut(raw, cut, lines)
    fake_registry(cut, out)
    return hashlib.sha256((out / "wallets.parquet").read_bytes()).hexdigest()


def lock_files(tmp_path, wallets_sha, recorded=True):
    lock = tmp_path / "analysis-lock.md"
    lock.write_text(
        f"| File | SHA-256 |\n|---|---|\n| `registry/wallets.parquet` | `{wallets_sha}` |\n",
        encoding="utf-8",
        newline="\n",
    )
    sha = hashlib.sha256(lock.read_bytes()).hexdigest()
    progress = tmp_path / "progress.md"
    progress.write_text(f"| lock | SHA-256 `{sha if recorded else ''}` |\n", encoding="utf-8")
    return {"lock": lock, "progress": progress}


FIRST = {"AddedBlackList": 3, "RemovedBlackList": 1, "Submission": 2, "Execution": 2}
SECOND = {"AddedBlackList": 2, "Submission": 1, "Execution": 1, "proposal_transactions": 1}


def test_each_pull_adds_its_lines_and_the_newest_comes_first(tmp_path):
    raw = raw_files(tmp_path, [FIRST, SECOND])
    newest, first = locked.cuts(raw)
    assert first == {**dict.fromkeys(locked.FILES, 0), **FIRST}
    assert newest["AddedBlackList"] == 5 and newest["proposal_transactions"] == 1


def test_the_registry_as_locked_is_the_pull_whose_file_the_lock_lists(tmp_path, calls):
    raw = raw_files(tmp_path, [FIRST, SECOND])
    want = sha_after(tmp_path, raw, locked.cuts(raw)[1])
    where = {"raw": raw, "out": tmp_path / "registry-lock", **lock_files(tmp_path, want)}
    wallets = locked.ensure(kg_out=tmp_path / "kg-lock", **where)
    assert hashlib.sha256(wallets.read_bytes()).hexdigest() == want
    assert calls == {"registry": 2, "graph": 1}  # the newest pull first, then the locked one
    edges = locked.edges(kg_out=tmp_path / "kg-lock", transfer=tmp_path / "none", **where)
    assert edges["dst"].to_list() == ["registry-lock"]
    assert calls == {"registry": 2, "graph": 1}  # checked again, not built again
    assert not list(tmp_path.glob(".registry-lock-*"))  # the work folder is gone


def test_a_registry_no_pull_rebuilds_is_refused(tmp_path, calls):
    raw = raw_files(tmp_path, [FIRST, SECOND])
    where = {"raw": raw, "out": tmp_path / "registry-lock", **lock_files(tmp_path, "0" * 64)}
    with pytest.raises(locked.Refused, match="no logged pull"):
        locked.ensure(kg_out=tmp_path / "kg-lock", **where)
    assert not (tmp_path / "registry-lock").exists()


def test_before_the_lock_the_registry_as_locked_is_refused(tmp_path, calls):
    raw = raw_files(tmp_path, [FIRST])
    want = sha_after(tmp_path, raw, locked.cuts(raw)[0])
    where = {"raw": raw, "out": tmp_path / "out", **lock_files(tmp_path, want, recorded=False)}
    with pytest.raises(locked.Refused, match="not recorded"):
        locked.ensure(kg_out=tmp_path / "kg", **where)


def test_a_raw_file_shorter_than_its_pulls_is_refused(tmp_path, calls):
    raw = raw_files(tmp_path, [FIRST])
    (raw / "Submission.jsonl").write_text('{"n": 0}\n', encoding="utf-8")
    where = {"raw": raw, "out": tmp_path / "out", **lock_files(tmp_path, "0" * 64)}
    with pytest.raises(locked.Refused, match="fewer than its pulls added"):
        locked.ensure(kg_out=tmp_path / "kg", **where)


def test_the_rerun_reads_the_raw_files_as_they_stood_at_the_locked_pull(tmp_path, calls):
    raw = raw_files(tmp_path, [FIRST, SECOND])
    want = sha_after(tmp_path, raw, locked.cuts(raw)[1])
    into = locked.raw_as_locked(tmp_path / "rerun" / "raw", raw=raw, **lock_files(tmp_path, want))
    for k, f in locked.FILES.items():
        assert len((into / f).read_text(encoding="utf-8").splitlines()) == FIRST.get(k, 0)
    assert calls == {"registry": 2, "graph": 0}  # the newest pull first, then the locked one
    assert not list((tmp_path / "rerun").glob(".raw-lock-*"))  # the work folder is gone
    unrecorded = lock_files(tmp_path, want, recorded=False)
    with pytest.raises(locked.Refused, match="not recorded"):
        locked.raw_as_locked(tmp_path / "again", raw=raw, **unrecorded)


def test_the_test_step_stops_when_the_registry_as_locked_is_refused(monkeypatch, capsys):
    from frostline.models import p5

    def refuse(**_):
        raise locked.Refused("no logged pull rebuilds the registry the lock lists")

    monkeypatch.setattr(locked, "ensure", refuse)
    assert p5.main(["test"]) == 1
    assert "refused: no logged pull" in capsys.readouterr().out
