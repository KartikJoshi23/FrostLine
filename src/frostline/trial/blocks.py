"""P12: a list's seal time, from its Bitcoin time stamp (plan 6.9).

    uv run python -m frostline.trial seal-time --date YYYY-MM-DD [--rehearsal]

The seal time is the time of the Bitcoin block that confirms the list's root. Only votes that
start after it count for the list. Once `frostline.trial upgrade` has fetched the Bitcoin part of
trial/YYYY-MM-DD/root.json.ots, the proof names that block by its height. Its header is read from
public Bitcoin explorers that serve the Esplora API (GET /block-height/:height, which gives the
block hash, then GET /block/:hash/header, which gives the header in hex), and it is checked three
ways before its time is used:

- the header's double SHA-256 is the block hash the explorer gave for that height;
- every explorer gives the same header;
- the header commits to the proof: OpenTimestamps' own check
  (BitcoinBlockHeaderAttestation.verify_against_blockheader) finds the proof's digest as the
  header's Merkle root.

The explorers are a setting, because the plan names none (Kartik's decision). The defaults are
mempool.space and blockstream.info. Their terms were read on 3 December 2026: both are provided
"as is", neither limits non-commercial use in its terms, and mempool.space's API page says it
enforces rate limits (HTTP 429). The job asks each for two small answers per list. Only a block
height and a block hash leave the laptop, never a wallet or a list.

The record goes to trial/YYYY-MM-DD/seal.json, written once.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx
from bitcoin.core import CBlockHeader
from opentimestamps.core.notary import BitcoinBlockHeaderAttestation, VerificationError

from frostline.trial import lists, stamp

SOURCES = ("https://mempool.space/api", "https://blockstream.info/api")
TIMEOUT = 20


class SealTimeError(RuntimeError):
    """The seal time could not be read or did not check out."""


def http_get(url: str) -> str:
    response = httpx.get(url, timeout=TIMEOUT, headers={"User-Agent": "frostline/0.1"})
    response.raise_for_status()
    return response.text.strip()


def header_hash(raw: bytes) -> str:
    """A block header's hash as explorers print it: double SHA-256, bytes reversed."""
    return hashlib.sha256(hashlib.sha256(raw).digest()).digest()[::-1].hex()


def fetch_header(base: str, height: int, get: Callable[[str], str]) -> tuple[str, bytes]:
    block_hash = get(f"{base}/block-height/{height}").lower()
    raw = bytes.fromhex(get(f"{base}/block/{block_hash}/header"))
    if len(raw) != 80:
        raise SealTimeError(f"{base}: a block header has 80 bytes, not {len(raw)}")
    if header_hash(raw) != block_hash:
        raise SealTimeError(f"{base}: the header for block {height} does not hash to its block")
    return block_hash, raw


def _utc(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, UTC).isoformat().replace("+00:00", "Z")


def seal_time(
    proof: Path,
    stamped: Path,
    *,
    sources: Sequence[str] = SOURCES,
    get: Callable[[str], str] = http_get,
) -> dict[str, Any]:
    """The Bitcoin block that confirms the stamped file, checked; raises if it does not check."""
    if not sources:
        raise SealTimeError("no block header source is set")
    dfile = stamp.read_proof(proof)
    if dfile.file_digest != hashlib.sha256(stamped.read_bytes()).digest():
        raise SealTimeError(f"{proof.name} is not a proof of {stamped.name}")
    found = [
        (msg, att)
        for msg, att in dfile.timestamp.all_attestations()
        if isinstance(att, BitcoinBlockHeaderAttestation)
    ]
    if not found:
        raise SealTimeError("not confirmed in Bitcoin yet: run `frostline.trial upgrade` later")
    msg, att = min(found, key=lambda pair: pair[1].height)
    got = [fetch_header(base, att.height, get) for base in sources]
    if len(set(got)) != 1:
        raise SealTimeError(f"the sources disagree about block {att.height}")
    block_hash, raw = got[0]
    try:
        seconds = att.verify_against_blockheader(msg, CBlockHeader.deserialize(raw))
    except VerificationError as exc:
        raise SealTimeError(f"block {att.height} does not commit to this proof: {exc}") from exc
    return {
        "bitcoin_height": att.height,
        "block_hash": block_hash,
        "seal_utc": _utc(seconds),
        "sources": list(sources),
        "checked": "header hash, agreement of every source, and the proof's digest as the "
        "header's Merkle root (OpenTimestamps)",
    }


def write_seal(
    list_date: date,
    *,
    rehearsal: bool = False,
    public: Path = lists.PUBLIC,
    sources: Sequence[str] = SOURCES,
    get: Callable[[str], str] = http_get,
) -> dict[str, Any]:
    """Write trial/YYYY-MM-DD/seal.json once and return it."""
    pub_dir, _ = lists.day_dirs(list_date, rehearsal=rehearsal, public=public)
    out = pub_dir / "seal.json"
    if out.exists():
        return json.loads(out.read_text(encoding="utf-8"))
    root_file = pub_dir / "root.json"
    record = {
        "list_date": list_date.isoformat(),
        **seal_time(stamp.ots_path(root_file), root_file, sources=sources, get=get),
    }
    with out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(record, f, indent=1)
        f.write("\n")
    return record
