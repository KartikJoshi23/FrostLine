"""NBCTF extraction from the OpenSanctions entities file (synthetic addresses only)."""

from __future__ import annotations

import csv
import json

from frostline.nbctf import extract, write
from frostline.tron import hex_to_base58

A = hex_to_base58("11" * 20)
B = hex_to_base58("22" * 20)


def test_extract_dates_flags_and_lookalikes(tmp_path):
    entities = [
        {"id": "w1", "schema": "CryptoWallet", "target": True, "properties": {"publicKey": [A]}},
        # Cyrillic "Т" in place of the Latin "T" must still be read
        {"id": "w2", "schema": "CryptoWallet", "properties": {"publicKey": ["Т" + B[1:]]}},
        {"id": "w3", "schema": "CryptoWallet", "properties": {"publicKey": ["0xnot-tron"]}},
        {
            "id": "s1",
            "schema": "Sanction",
            "properties": {"entity": ["w1"], "listingDate": ["2025-09-01"]},
        },
        {
            "id": "s2",
            "schema": "Sanction",
            "properties": {"entity": ["w1"], "startDate": ["2025-07-15"]},
        },
        {"id": "p1", "schema": "Person", "properties": {"name": ["never read"]}},
    ]
    src = tmp_path / "entities.ftm.json"
    src.write_text("\n".join(json.dumps(e) for e in entities), encoding="utf-8")

    rows = extract(src)
    assert rows == {A: ("2025-07-15", True), B: ("", False)}

    out = tmp_path / "nbctf.csv"
    write(rows, out)
    with out.open(encoding="utf-8") as f:
        written = list(csv.reader(f))
    assert written[0] == ["address", "order_date", "active_target"]
    assert sorted(r[0] for r in written[1:]) == sorted([A, B])
