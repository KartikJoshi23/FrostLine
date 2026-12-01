"""TRON wallets on the Israeli NBCTF seizure orders, from the OpenSanctions file.

Input: `entities.ftm.json` of the OpenSanctions dataset `il_mod_crypto`
(https://data.opensanctions.org/datasets/latest/il_mod_crypto/entities.ftm.json).
Keep that file outside data/: it holds names, and names are never loaded here.

Output: data/raw/opensanctions_il_mod_crypto/nbctf_tron_addresses.csv with
address, order_date (earliest date of the order) and active_target.

    uv run python -m frostline.nbctf path/to/entities.ftm.json
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from frostline.config import RAW
from frostline.lists import CANDIDATE, CYRILLIC
from frostline.tron import is_address

OUT = RAW / "opensanctions_il_mod_crypto" / "nbctf_tron_addresses.csv"
DATE_KEYS = ("listingDate", "startDate", "date")


def order_date(props: dict) -> str | None:
    for key in DATE_KEYS:
        if props.get(key):
            return min(props[key])
    return None


def extract(entities: Path) -> dict[str, tuple[str, bool]]:
    """Address -> (earliest order date or "", still an active target)."""
    wallets, dates = [], defaultdict(list)
    with entities.open(encoding="utf-8") as f:
        for line in f:
            e = json.loads(line)
            if e["schema"] == "CryptoWallet":
                wallets.append(e)
            elif e["schema"] == "Sanction":
                day = order_date(e["properties"])
                for wallet_id in e["properties"].get("entity", []):
                    if day:
                        dates[wallet_id].append(day)
    rows = {}
    for e in wallets:
        for key in e["properties"].get("publicKey", []):
            for address in CANDIDATE.findall(key.translate(CYRILLIC)):
                if is_address(address):
                    rows[address] = (min(dates[e["id"]], default=""), bool(e.get("target")))
    return rows


def write(rows: dict[str, tuple[str, bool]], out: Path = OUT) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["address", "order_date", "active_target"])
        for address in sorted(rows):
            w.writerow([address, *rows[address]])


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) not in (1, 2):
        print("usage: python -m frostline.nbctf ENTITIES_FTM_JSON [OUT_CSV]")
        return 2
    rows = extract(Path(args[0]))
    out = Path(args[1]) if len(args) == 2 else OUT
    write(rows, out)
    print(f"wrote {out}: {len(rows)} TRON addresses")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
