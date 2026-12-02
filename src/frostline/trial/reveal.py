"""P12: reveal one sealed entry once Tether has frozen that wallet, and check a reveal (plan 6.9).

    uv run python -m frostline.trial reveal --date YYYY-MM-DD --wallet T... --approved
    uv run python -m frostline.trial verify trial/YYYY-MM-DD/reveals/T....json

A reveal holds the entry (wallet, list date, rank band and salt), its leaf index, the list size
and the audit path to the published root, so anyone can check it with RFC 6962 alone. Only a
wallet that Tether has frozen is ever revealed; the entries of all other wallets stay sealed for
good (plan 10.1: a full address is shown only for a frozen wallet). Whether a hit counts, which
needs the vote to start after the list's Bitcoin seal time, is judged separately (plan 6.9).
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from frostline.trial import merkle
from frostline.trial.lists import (
    PUBLIC,
    STORE,
    day_dirs,
    entry_leaf,
    load_private,
    load_public,
)


class RevealRefused(RuntimeError):
    """An entry was not revealed: the wallet is not frozen, not on the list, or the files differ."""


def _utc(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def reveal(
    list_date: date,
    wallet: str,
    *,
    frozen_at: datetime | None,
    rehearsal: bool = False,
    now: datetime | None = None,
    public: Path = PUBLIC,
    store: Path = STORE,
) -> Path:
    """Write trial/YYYY-MM-DD/reveals/WALLET.json for a frozen wallet and return its path."""
    if frozen_at is None:
        raise RevealRefused("only a wallet that Tether has frozen is ever revealed")
    private = load_private(list_date, rehearsal=rehearsal, store=store)
    record = load_public(list_date, rehearsal=rehearsal, public=public)
    entries = sorted(private["entries"], key=lambda e: e["index"])
    hashes = [entry_leaf(e, list_date) for e in entries]
    root = merkle.root_from_leaf_hashes(hashes).hex()
    if not root == private["root"] == record["root"] or len(entries) != record["size"]:
        raise RevealRefused(f"{list_date}: the stored list does not match the published root")
    matches = [e for e in entries if e["wallet"] == wallet]
    if not matches:
        raise RevealRefused(f"the wallet is not on the list of {list_date}")
    entry = matches[0]
    out = {
        "list_date": list_date.isoformat(),
        "kind": record["kind"],
        "wallet": wallet,
        "rank_band": entry["rank_band"],
        "salt": entry["salt"],
        "leaf_index": entry["index"],
        "tree_size": len(entries),
        "audit_path": [h.hex() for h in merkle.audit_path(entry["index"], hashes)],
        "root": root,
        "frozen_utc": _utc(frozen_at),
        "revealed_utc": _utc(now or datetime.now(UTC)),
    }
    pub_dir, _ = day_dirs(list_date, rehearsal=rehearsal, public=public)
    path = pub_dir / "reveals" / f"{wallet}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    return path


def verify_reveal(revealed: dict[str, Any], root_record: dict[str, Any]) -> bool:
    """Whether a reveal proves its entry was on the list with this published root."""
    if (
        revealed["list_date"] != root_record["list_date"]
        or revealed["tree_size"] != root_record["size"]
        or revealed["root"] != root_record["root"]
    ):
        return False
    leaf = entry_leaf(revealed, date.fromisoformat(revealed["list_date"]))
    path = [bytes.fromhex(h) for h in revealed["audit_path"]]
    return merkle.verify_inclusion(
        leaf,
        revealed["leaf_index"],
        revealed["tree_size"],
        path,
        bytes.fromhex(root_record["root"]),
    )
