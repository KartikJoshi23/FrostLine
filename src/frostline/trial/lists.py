"""P12: seal one warning list a day (plan 6.9).

    uv run python -m frostline.trial seal --input LIST.csv --approved   # the day's live list
    uv run python -m frostline.trial seal --input LIST.csv --rehearsal  # a rehearsal, never judged

The input is the day's list from the daily run: a CSV with the columns wallet and rank_band. Each
entry (wallet, list date, rank band) gets its own 32-byte random salt, and the salted entries are
the leaves of a Merkle tree hashed as in RFC 6962 (frostline.trial.merkle), in the order of their
leaf hashes, so the order says nothing about rank. Because of the salts nobody can test whether a
given wallet is on a list.

- Private, on the master laptop only: trial_store/YYYY-MM-DD/list.json, every entry with its salt
  and leaf index. It is git-ignored, and the pre-commit safety hook blocks it (plan 9.5).
- Public: trial/YYYY-MM-DD/root.json, the list date, the data cut-off, the seal time on this
  laptop, the size and the root. It names no wallet; it is committed and pushed within an hour.

One list a day: a date that already has a list is refused, and a live list is sealed only on its
own date (UTC), after the data cut-off, so a list can never be added later. Rehearsals go to
trial/rehearsals/ and trial_store/rehearsals/ and are never judged.
"""

from __future__ import annotations

import csv
import json
import re
import secrets
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime, time
from pathlib import Path
from typing import Any

from frostline.config import ROOT, settings
from frostline.trial import merkle
from frostline.tron import is_address

PUBLIC = ROOT / "trial"
STORE = ROOT / "trial_store"
SALT_BYTES = 32
LEAF_FORMAT = "frostline-entry-v1"
BAND = re.compile(r"^[A-Za-z0-9-]{1,16}$")
TREE = "RFC 6962: SHA-256, leaves prefixed 0x00, nodes 0x01; leaves in the order of their hashes"
LEAF = (
    f"{LEAF_FORMAT}: compact JSON with sorted keys of format, list_date, rank_band, "
    "salt (64 hex characters) and wallet"
)


class SealRefused(RuntimeError):
    """A list was not sealed: wrong date, already sealed, or a bad entry."""


def entry_bytes(wallet: str, list_date: date, rank_band: str, salt: bytes) -> bytes:
    """The leaf data of one entry: compact JSON with sorted keys, ASCII only."""
    record = {
        "format": LEAF_FORMAT,
        "list_date": list_date.isoformat(),
        "rank_band": rank_band,
        "salt": salt.hex(),
        "wallet": wallet,
    }
    return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def entry_leaf(entry: dict[str, Any], list_date: date) -> bytes:
    """The leaf hash of a stored or revealed entry."""
    data = entry_bytes(entry["wallet"], list_date, entry["rank_band"], bytes.fromhex(entry["salt"]))
    return merkle.leaf_hash(data)


def cutoff(list_date: date) -> datetime:
    """The data cut-off of a list: its date at the configured hour, UTC (plan 6.9)."""
    return datetime.combine(list_date, time(hour=int(settings()["trial"]["cutoff_hour_utc"])), UTC)


def day_dirs(
    list_date: date, *, rehearsal: bool, public: Path = PUBLIC, store: Path = STORE
) -> tuple[Path, Path]:
    sub = Path("rehearsals", list_date.isoformat()) if rehearsal else Path(list_date.isoformat())
    return public / sub, store / sub


def read_list_csv(path: Path) -> list[tuple[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if set(reader.fieldnames or ()) != {"wallet", "rank_band"}:
            raise SealRefused(f"{path.name}: the columns must be exactly wallet and rank_band")
        return [(row["wallet"].strip(), row["rank_band"].strip()) for row in reader]


def _check(entries: list[tuple[str, str]]) -> None:
    wallets = [w for w, _ in entries]
    bad = sum(not is_address(w) for w in wallets)
    if bad:
        raise SealRefused(f"{bad} entries are not valid TRON addresses")
    if len(set(wallets)) != len(wallets):
        raise SealRefused("a wallet appears twice on the list")
    bands = sum(not BAND.match(b) for _, b in entries)
    if bands:
        raise SealRefused(f"{bands} rank bands are not 1 to 16 letters, digits or hyphens")


def _write_new(path: Path, record: dict[str, Any]) -> None:
    """Write a JSON file that must not exist yet."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(record, f, indent=1)
        f.write("\n")


def seal(
    entries: Iterable[tuple[str, str]],
    list_date: date,
    *,
    rehearsal: bool = False,
    now: datetime | None = None,
    public: Path = PUBLIC,
    store: Path = STORE,
    token: Callable[[int], bytes] = secrets.token_bytes,
) -> dict[str, Any]:
    """Seal the day's list and return its public record (which names no wallet)."""
    entries = list(entries)
    now = now or datetime.now(UTC)
    if not rehearsal and list_date != now.date():
        raise SealRefused(
            f"a live list is sealed on its own date: {list_date} is not today ({now.date()}, "
            "UTC); a missed day stays without a list"
        )
    if now < cutoff(list_date):
        raise SealRefused(f"{list_date}: the data cut-off {cutoff(list_date):%H:%M} UTC is ahead")
    pub_dir, store_dir = day_dirs(list_date, rehearsal=rehearsal, public=public, store=store)
    if (pub_dir / "root.json").exists() or (store_dir / "list.json").exists():
        raise SealRefused(f"{list_date} already has a sealed list; one list a day, never resealed")
    _check(entries)

    salts = [token(SALT_BYTES) for _ in entries]
    if any(len(s) != SALT_BYTES for s in salts) or len(set(salts)) != len(salts):
        raise SealRefused("every entry needs its own 32-byte salt")
    hashes = [
        merkle.leaf_hash(entry_bytes(w, list_date, b, s))
        for (w, b), s in zip(entries, salts, strict=True)
    ]
    order = sorted(range(len(entries)), key=hashes.__getitem__)
    root = merkle.root_from_leaf_hashes([hashes[i] for i in order])
    kind = "rehearsal" if rehearsal else "live"

    private = {
        "list_date": list_date.isoformat(),
        "kind": kind,
        "root": root.hex(),
        "size": len(entries),
        "entries": [
            {
                "index": j,
                "wallet": entries[i][0],
                "rank_band": entries[i][1],
                "salt": salts[i].hex(),
            }
            for j, i in enumerate(order)
        ],
    }
    record = {
        "list_date": list_date.isoformat(),
        "kind": kind,
        "data_cutoff_utc": cutoff(list_date).isoformat().replace("+00:00", "Z"),
        "sealed_utc": now.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "size": len(entries),
        "root": root.hex(),
        "tree": TREE,
        "leaf": LEAF,
    }
    _write_new(store_dir / "list.json", private)
    _write_new(pub_dir / "root.json", record)
    return record


def load_private(
    list_date: date, *, rehearsal: bool = False, store: Path = STORE
) -> dict[str, Any]:
    _, store_dir = day_dirs(list_date, rehearsal=rehearsal, store=store)
    return json.loads((store_dir / "list.json").read_text(encoding="utf-8"))


def load_public(
    list_date: date, *, rehearsal: bool = False, public: Path = PUBLIC
) -> dict[str, Any]:
    pub_dir, _ = day_dirs(list_date, rehearsal=rehearsal, public=public)
    return json.loads((pub_dir / "root.json").read_text(encoding="utf-8"))
