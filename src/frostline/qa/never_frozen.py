"""The never-frozen check on API answers (plan 7.3.6): "A never-frozen check scans API answers and
the page for any score next to an address that is not in the freeze registry." The page has its
check in the dashboard's screen tests; this one asks every route of the read-only API.

    uv run python -m frostline.qa.never_frozen

Every GET route without a parameter is asked once. The evidence route is asked for a few frozen
wallets, and for an address that was not frozen, which must get a 404. The report pack and the
public trial files (reports/, trial/) are read too (GS7). Any full address in any answer or file
that is not a frozen wallet is a problem; the check prints routes and files, never the addresses.
"""

from __future__ import annotations

import hashlib
import re
import sys
from collections.abc import Iterable
from pathlib import Path

from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from frostline.config import ROOT
from frostline.qa.wording import files
from frostline.tron import hex_to_base58

ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}")
FILES = (ROOT / "reports", ROOT / "trial")  # the report pack and the public trial files
SAMPLE_FROZEN = 5


def made_up_unfrozen(frozen: set[str]) -> str:
    """An address that is certainly not in the registry: made up here, valid in form only."""
    k = 0
    while True:
        a = hex_to_base58(hashlib.sha256(f"never frozen check {k}".encode()).hexdigest()[:40])
        if a not in frozen:
            return a
        k += 1


def check(app: FastAPI, frozen: Iterable[str]) -> list[str]:
    frozen = set(frozen)
    client = TestClient(app)
    problems = []
    for route in app.routes:
        if not isinstance(route, APIRoute) or "GET" not in route.methods:
            continue
        if not route.path.startswith("/api/") or "{" in route.path:
            continue
        r = client.get(route.path)
        if r.status_code != 200:
            problems.append(f"{route.path}: status {r.status_code}")
        elif set(ADDRESS.findall(r.text)) - frozen:
            problems.append(f"{route.path}: an address of a wallet that was not frozen")
    for wallet in sorted(frozen)[:SAMPLE_FROZEN]:
        r = client.get(f"/api/evidence/{wallet}")
        if r.status_code == 200 and set(ADDRESS.findall(r.text)) - frozen:
            problems.append("/api/evidence: an address of a wallet that was not frozen")
    r = client.get(f"/api/evidence/{made_up_unfrozen(frozen)}")
    if r.status_code != 404:
        problems.append(f"/api/evidence answers for a wallet that was not frozen ({r.status_code})")
    return problems


def check_files(targets: Iterable[Path], frozen: Iterable[str]) -> list[str]:
    """Each file (.json, .md, .txt, .csv, .html or .svg, as the wording check reads) that holds the
    full address of a wallet that was not frozen."""
    frozen = set(frozen)
    return [
        f"{path}: an address of a wallet that was not frozen"
        for path in files(targets)
        if set(ADDRESS.findall(path.read_text(encoding="utf-8", errors="replace"))) - frozen
    ]


def main(argv: list[str] | None = None) -> int:
    import polars as pl

    from frostline.serve.api import create_api
    from frostline.serve.results import Paths

    paths = Paths()
    frozen: set[str] = set()
    if paths.registry.is_file():
        reg = pl.read_parquet(paths.registry, columns=["wallet", "first_freeze_at"])
        frozen = set(reg.filter(pl.col("first_freeze_at").is_not_null())["wallet"].to_list())
    problems = check(create_api(paths), frozen) + check_files(FILES, frozen)
    for p in problems:
        print(p)
    print("never-frozen check: " + ("no problems" if not problems else f"{len(problems)} problems"))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
