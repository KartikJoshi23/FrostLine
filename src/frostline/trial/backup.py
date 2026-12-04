"""The encrypted backup of the trial store (plan 6.9; 8.6, "Secrets"; risk 24).

    uv run python -m frostline.trial backup --out FOLDER      # asks for the password twice
    uv run python -m frostline.trial restore FILE --into FOLDER

The lists, their salts and so their trees exist only on the master laptop. If it is lost, no
hit can be revealed and the trial cannot be judged. The backup holds every file of trial_store/
except each day's screen.parquet and history.parquet: chain data that BigQuery and TronGrid can
give again, and nearly all of the size. The files are packed as a tar archive and encrypted with
AES-256-GCM, under a key made from a password with scrypt; nothing in the file is readable
without the password, not even a file name. The daily run makes one after each list when
FROSTLINE_BACKUP_DIR and FROSTLINE_BACKUP_PASSWORD are set in .env.

Another member keeps the file, and the password is kept apart from it (plan 8.6). Who keeps it is
Kartik's decision (progress.md, section 9). A backup file is never committed: the pre-commit
safety hook blocks *.frostline-backup.
"""

from __future__ import annotations

import hashlib
import io
import os
import tarfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from frostline.trial import lists

MAGIC = b"FROSTLINE-BACKUP-1\n"
SUFFIX = ".frostline-backup"
SKIP = frozenset({"screen.parquet", "history.parquet"})
SALT_BYTES, NONCE_BYTES = 16, 12
MIN_PASSWORD = 12


class BackupError(RuntimeError):
    """A backup was not made or not opened: a short password, a wrong one, or a changed file."""


def _key(password: bytes, salt: bytes) -> bytes:
    """scrypt with n = 2**15, r = 8, p = 1 (32 MiB of memory): a 32-byte AES key."""
    return hashlib.scrypt(password, salt=salt, n=2**15, r=8, p=1, maxmem=64 * 2**20, dklen=32)


def pack(store: Path | None = None) -> tuple[bytes, list[str]]:
    """The store's files, without the chain data, as an uncompressed tar archive in memory."""
    store = lists.STORE if store is None else store
    buffer, names = io.BytesIO(), []
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for path in sorted(p for p in store.rglob("*") if p.is_file() and p.name not in SKIP):
            name = path.relative_to(store).as_posix()
            tar.add(path, arcname=name, recursive=False)
            names.append(name)
    return buffer.getvalue(), names


def read(path: Path, password: bytes) -> bytes:
    """The archive inside a backup file; refuses a wrong password or a changed file."""
    raw = path.read_bytes()
    if not raw.startswith(MAGIC):
        raise BackupError(f"{path.name} is not a FrostLine backup")
    body = raw[len(MAGIC) :]
    salt, nonce = body[:SALT_BYTES], body[SALT_BYTES : SALT_BYTES + NONCE_BYTES]
    sealed = body[SALT_BYTES + NONCE_BYTES :]
    try:
        return AESGCM(_key(password, salt)).decrypt(nonce, sealed, MAGIC)
    except InvalidTag as exc:
        raise BackupError("the password is wrong, or the file was changed") from exc


def make(
    folder: Path,
    password: bytes,
    *,
    store: Path | None = None,
    now: datetime | None = None,
    token: Callable[[int], bytes] = os.urandom,
) -> dict[str, Any]:
    """Write folder/trial_store-YYYYMMDDTHHMMSSZ.frostline-backup, check that it opens again, and
    return its name, size, file count and SHA-256 (no wallet, no file name of the store)."""
    if len(password) < MIN_PASSWORD:
        raise BackupError(f"use a password of at least {MIN_PASSWORD} characters")
    archive, names = pack(store)
    if not names:
        raise BackupError("the trial store holds no file to back up")
    salt, nonce = token(SALT_BYTES), token(NONCE_BYTES)
    sealed = AESGCM(_key(password, salt)).encrypt(nonce, archive, MAGIC)
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    out = folder / f"trial_store-{stamp}{SUFFIX}"
    folder.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    part.write_bytes(MAGIC + salt + nonce + sealed)
    if read(part, password) != archive:
        part.unlink()
        raise BackupError("the backup did not open again; nothing was kept")
    part.replace(out)
    return {
        "file": out.name,
        "bytes": out.stat().st_size,
        "files_inside": len(names),
        "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
    }


def restore(path: Path, password: bytes, into: Path) -> list[str]:
    """Unpack a backup into an empty folder. Tar's "data" filter refuses any file or link that
    would land or point outside it, and any device file."""
    if into.exists() and any(into.iterdir()):
        raise BackupError(f"{into} is not empty; restore into an empty folder, then compare")
    archive = read(path, password)
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r") as tar:
        names = tar.getnames()
        tar.extractall(into, filter="data")
    return names
