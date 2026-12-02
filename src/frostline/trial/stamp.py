"""Bitcoin time stamps through OpenTimestamps (plan 6.6, 6.9).

    uv run python -m frostline.trial stamp --date YYYY-MM-DD --approved  # sends one digest out
    uv run python -m frostline.trial upgrade --date YYYY-MM-DD           # fetches Bitcoin's proof

The `ots` command fails on Windows (P0 finding 2: python-bitcoinlib looks for an old OpenSSL), so
this module drives the library's calendar client the way the client does: the file's SHA-256, a
random 16-byte nonce appended, SHA-256 again, sent to the client's four default calendars, of
which at least two must answer (the client's default). Only that digest leaves the laptop, never
the file. The calendars answer with pending attestations; some hours later `upgrade` asks the
calendars on the library's default whitelist for the path to a Bitcoin block.

The same functions stamp the analysis lock file (plan 6.6). The seal time of a list is the time
of the Bitcoin block in its proof (plan 6.9). Reading that time, and checking the block header
against the proof, needs a source of Bitcoin block headers; `ots verify` does both on Linux or
macOS. Here the proof's block heights are read and the proof is matched to its file.
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import Any

from opentimestamps.calendar import DEFAULT_CALENDAR_WHITELIST, RemoteCalendar
from opentimestamps.core.notary import BitcoinBlockHeaderAttestation, PendingAttestation
from opentimestamps.core.op import OpAppend, OpSHA256
from opentimestamps.core.serialize import (
    StreamDeserializationContext,
    StreamSerializationContext,
)
from opentimestamps.core.timestamp import DetachedTimestampFile, Timestamp

CALENDARS = (
    "https://a.pool.opentimestamps.org",
    "https://b.pool.opentimestamps.org",
    "https://a.pool.eternitywall.com",
    "https://ots.btc.catallaxy.com",
)
NEED = 2
TIMEOUT = 10


class StampError(RuntimeError):
    """A time stamp could not be made or read."""


def ots_path(path: Path) -> Path:
    return path.with_name(path.name + ".ots")


def _write(dfile: DetachedTimestampFile, path: Path) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("wb") as fd:
        dfile.serialize(StreamSerializationContext(fd))
    os.replace(tmp, path)


def read_proof(path: Path) -> DetachedTimestampFile:
    with path.open("rb") as fd:
        return DetachedTimestampFile.deserialize(StreamDeserializationContext(fd))


def stamp_file(
    path: Path,
    *,
    calendars: Sequence[str] = CALENDARS,
    need: int = NEED,
    timeout: float = TIMEOUT,
    calendar: Callable[[str], Any] = RemoteCalendar,
    nonce: Callable[[int], bytes] = os.urandom,
) -> Path:
    """Stamp a file; writes FILE.ots next to it and returns that path. Never stamps twice."""
    out = ots_path(path)
    if out.exists():
        raise StampError(f"{out.name} exists; a file is stamped once")
    digest = hashlib.sha256(path.read_bytes()).digest()
    dfile = DetachedTimestampFile(OpSHA256(), Timestamp(digest))
    tip = dfile.timestamp.ops.add(OpAppend(nonce(16))).ops.add(OpSHA256())
    answered, failed = 0, []
    for url in calendars:
        try:
            tip.merge(calendar(url).submit(tip.msg, timeout=timeout))
            answered += 1
        except Exception as exc:  # noqa: BLE001 - one calendar down is normal; the count decides
            failed.append(f"{url} ({type(exc).__name__})")
    if answered < need:
        raise StampError(
            f"only {answered} of {len(calendars)} calendars answered, {need} are needed: "
            + ", ".join(failed)
        )
    _write(dfile, out)
    return out


def _stamps(timestamp: Timestamp) -> Iterator[Timestamp]:
    yield timestamp
    for sub in timestamp.ops.values():
        yield from _stamps(sub)


def upgrade_file(
    proof: Path,
    *,
    calendar: Callable[[str], Any] = RemoteCalendar,
    whitelist: Any = DEFAULT_CALENDAR_WHITELIST,
    timeout: float = TIMEOUT,
) -> bool:
    """Ask the calendars for the Bitcoin part of a pending proof; True if the proof grew."""
    dfile = read_proof(proof)
    before = {a for _, a in dfile.timestamp.all_attestations()}
    pending = [
        (stamp, att.uri)
        for stamp in _stamps(dfile.timestamp)
        for att in stamp.attestations
        if isinstance(att, PendingAttestation)
    ]
    for stamp, uri in pending:
        if uri not in whitelist:
            continue
        try:
            stamp.merge(calendar(uri).get_timestamp(stamp.msg, timeout=timeout))
        except Exception:  # noqa: BLE001, S112 - not ready yet (404) or unreachable: try later
            continue
    if {a for _, a in dfile.timestamp.all_attestations()} == before:
        return False
    _write(dfile, proof)
    return True


def proof_summary(proof: Path, stamped: Path | None = None) -> dict[str, Any]:
    """The proof's file digest, its Bitcoin block heights and pending calendars."""
    dfile = read_proof(proof)
    found = [a for _, a in dfile.timestamp.all_attestations()]
    summary: dict[str, Any] = {
        "file_sha256": dfile.file_digest.hex(),
        "bitcoin_heights": sorted(
            {a.height for a in found if isinstance(a, BitcoinBlockHeaderAttestation)}
        ),
        "pending": sorted({a.uri for a in found if isinstance(a, PendingAttestation)}),
    }
    if stamped is not None:
        summary["matches_file"] = hashlib.sha256(stamped.read_bytes()).digest() == dfile.file_digest
    return summary
