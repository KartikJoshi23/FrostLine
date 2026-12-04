"""The encrypted backup of the trial store (frostline.trial.backup), on a made-up store."""

from __future__ import annotations

import io
import re
import tarfile
from datetime import UTC, date, datetime

import pytest

from frostline import safety
from frostline.trial import __main__ as trial_cli
from frostline.trial import backup, lists
from p4world import plain

PASSWORD = b"twelve chars or more"
NOW = datetime(2026, 12, 5, 1, 0, tzinfo=UTC)
ADDRESS = re.compile(rb"T[1-9A-HJ-NP-Za-km-z]{33}")


def made_up_store(tmp_path):
    store, public = tmp_path / "trial_store", tmp_path / "trial"
    wallets = plain(3, skip=900)
    lists.seal(
        [(w, "1-10") for w in wallets], date(2026, 12, 5), now=NOW, public=public, store=store
    )
    day = store / "2026-12-05"
    (day / "funnel.json").write_text('{"screened": 3000}\n', encoding="utf-8")
    (day / "history.parquet").write_bytes(b"chain data, read again if ever needed")
    (day / "screen.parquet").write_bytes(b"chain data too")
    return store, wallets


def test_a_backup_opens_only_with_its_password_and_gives_back_the_store(tmp_path):
    store, wallets = made_up_store(tmp_path)
    got = backup.make(tmp_path / "out", PASSWORD, store=store, now=NOW)
    assert got["file"] == "trial_store-20261205T010000Z.frostline-backup"
    assert got["files_inside"] == 2  # list.json and funnel.json, not the chain data
    raw = (tmp_path / "out" / got["file"]).read_bytes()
    assert not ADDRESS.search(raw) and b"list.json" not in raw  # nothing readable inside

    names = backup.restore(tmp_path / "out" / got["file"], PASSWORD, tmp_path / "back")
    assert sorted(names) == ["2026-12-05/funnel.json", "2026-12-05/list.json"]
    for name in names:
        assert (tmp_path / "back" / name).read_bytes() == (store / name).read_bytes()
    assert wallets[0] in (tmp_path / "back" / "2026-12-05" / "list.json").read_text("utf-8")

    with pytest.raises(backup.BackupError, match="password is wrong"):
        backup.restore(tmp_path / "out" / got["file"], b"another password!", tmp_path / "x")
    with pytest.raises(backup.BackupError, match="not empty"):
        backup.restore(tmp_path / "out" / got["file"], PASSWORD, tmp_path / "back")


def test_a_changed_backup_is_refused(tmp_path):
    store, _ = made_up_store(tmp_path)
    got = backup.make(tmp_path / "out", PASSWORD, store=store, now=NOW)
    path = tmp_path / "out" / got["file"]
    raw = bytearray(path.read_bytes())
    raw[-40] ^= 1
    path.write_bytes(bytes(raw))
    with pytest.raises(backup.BackupError, match="changed"):
        backup.read(path, PASSWORD)
    (tmp_path / "other").write_bytes(b"not a backup at all")
    with pytest.raises(backup.BackupError, match="not a FrostLine backup"):
        backup.read(tmp_path / "other", PASSWORD)


def test_a_short_password_or_an_empty_store_makes_no_backup(tmp_path):
    store, _ = made_up_store(tmp_path)
    with pytest.raises(backup.BackupError, match="at least 12"):
        backup.make(tmp_path / "out", b"short", store=store)
    with pytest.raises(backup.BackupError, match="no file"):
        backup.make(tmp_path / "out", PASSWORD, store=tmp_path / "empty")
    assert not (tmp_path / "out").exists() or not any((tmp_path / "out").iterdir())


def test_a_restore_never_writes_outside_its_folder(tmp_path, monkeypatch):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        info = tarfile.TarInfo("../escaped.txt")
        info.size = 3
        tar.addfile(info, io.BytesIO(b"bad"))
    monkeypatch.setattr(backup, "read", lambda path, password: buffer.getvalue())
    with pytest.raises(tarfile.OutsideDestinationError):
        backup.restore(tmp_path / "any", PASSWORD, tmp_path / "into")
    assert not (tmp_path / "escaped.txt").exists()


def test_backup_files_never_go_into_git():
    assert safety.is_forbidden("trial_store-20261205T010000Z.frostline-backup")
    assert safety.is_forbidden("somewhere/else/x.frostline-backup")


def test_the_commands_take_the_password_from_env_and_never_print_it(tmp_path, monkeypatch, capsys):
    store, _ = made_up_store(tmp_path)
    monkeypatch.setattr(lists, "STORE", store)
    monkeypatch.setattr(trial_cli, "load_env", lambda: None)  # not this laptop's .env
    monkeypatch.setenv("FROSTLINE_BACKUP_PASSWORD", PASSWORD.decode())
    assert trial_cli.main(["backup", "--out", str(tmp_path / "out")]) == 0
    out = capsys.readouterr().out
    assert PASSWORD.decode() not in out and "frostline-backup" in out
    made = next((tmp_path / "out").iterdir())
    assert trial_cli.main(["restore", str(made), "--into", str(tmp_path / "back")]) == 0
    assert "2 files restored" in capsys.readouterr().out
    monkeypatch.setenv("FROSTLINE_BACKUP_PASSWORD", "a wrong password")
    with pytest.raises(SystemExit, match="refused: the password is wrong"):
        trial_cli.main(["restore", str(made), "--into", str(tmp_path / "again")])
