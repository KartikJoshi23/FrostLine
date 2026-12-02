"""The P12 sealing commands (plan 6.9). Steps that send or publish anything need --approved.

    uv run python -m frostline.trial seal --input LIST.csv [--date YYYY-MM-DD] --approved
    uv run python -m frostline.trial seal --input LIST.csv --date YYYY-MM-DD --rehearsal
    uv run python -m frostline.trial stamp --date YYYY-MM-DD [--rehearsal] --approved
    uv run python -m frostline.trial upgrade --date YYYY-MM-DD [--rehearsal]
    uv run python -m frostline.trial reveal --date YYYY-MM-DD --wallet T... --approved
    uv run python -m frostline.trial verify trial/YYYY-MM-DD/reveals/T....json
    uv run python -m frostline.trial status

Printouts hold dates, sizes, roots and block heights only; a wallet appears only in a reveal,
which is made only for a wallet Tether has frozen.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import polars as pl

from frostline.config import INTERIM
from frostline.trial import lists, stamp
from frostline.trial.reveal import RevealRefused, reveal, verify_reveal

REGISTRY = INTERIM / "registry" / "wallets.parquet"


def frozen_at(wallet: str, registry: Path = REGISTRY) -> datetime | None:
    """The wallet's first freeze in the registry, or None (refresh the registry with P1 first)."""
    rows = (
        pl.read_parquet(registry, columns=["wallet", "first_freeze_at"])
        .filter(pl.col("wallet") == wallet)
        .get_column("first_freeze_at")
        .drop_nulls()
    )
    return rows[0] if len(rows) else None


def _need_approval(args: argparse.Namespace, what: str) -> None:
    if not args.approved:
        raise SystemExit(f"refused: {what} needs Kartik's approval at that moment; add --approved")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.trial")
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("seal")
    s.add_argument("--input", type=Path, required=True)
    s.add_argument("--date", type=date.fromisoformat)
    for name in ("stamp", "upgrade", "reveal"):
        p = sub.add_parser(name)
        p.add_argument("--date", type=date.fromisoformat, required=True)
    sub.choices["reveal"].add_argument("--wallet", required=True)
    for name in ("seal", "stamp", "upgrade", "reveal"):
        sub.choices[name].add_argument("--rehearsal", action="store_true")
    for name in ("seal", "stamp", "reveal"):
        sub.choices[name].add_argument("--approved", action="store_true")
    sub.add_parser("verify").add_argument("reveal_file", type=Path)
    sub.add_parser("status")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    if args.cmd == "seal":
        if not args.rehearsal:
            _need_approval(args, "sealing a live list")
        list_date = args.date or datetime.now(UTC).date()
        record = lists.seal(lists.read_list_csv(args.input), list_date, rehearsal=args.rehearsal)
        print(json.dumps({k: record[k] for k in ("list_date", "kind", "size", "root")}))
        return 0

    if args.cmd in ("stamp", "upgrade"):
        pub_dir, _ = lists.day_dirs(args.date, rehearsal=args.rehearsal)
        root_file = pub_dir / "root.json"
        if args.cmd == "stamp":
            _need_approval(args, "sending the root's digest to the OpenTimestamps calendars")
            print(stamp.stamp_file(root_file))
        else:
            print("upgraded" if stamp.upgrade_file(stamp.ots_path(root_file)) else "no change yet")
        print(json.dumps(stamp.proof_summary(stamp.ots_path(root_file), root_file)))
        return 0

    if args.cmd == "reveal":
        _need_approval(args, "publishing a revealed entry")
        try:
            path = reveal(
                args.date, args.wallet, frozen_at=frozen_at(args.wallet), rehearsal=args.rehearsal
            )
        except RevealRefused as exc:
            raise SystemExit(f"refused: {exc}") from exc
        print(path)
        return 0

    if args.cmd == "verify":
        revealed = json.loads(args.reveal_file.read_text(encoding="utf-8"))
        root_record = json.loads(
            (args.reveal_file.parent.parent / "root.json").read_text(encoding="utf-8")
        )
        ok = verify_reveal(revealed, root_record)
        print("the entry is on the list with the published root" if ok else "proof FAILS")
        return 0 if ok else 1

    for root_file in sorted(lists.PUBLIC.glob("**/root.json")):
        record = json.loads(root_file.read_text(encoding="utf-8"))
        proof = stamp.ots_path(root_file)
        heights = stamp.proof_summary(proof)["bitcoin_heights"] if proof.exists() else None
        reveals = len(list((root_file.parent / "reveals").glob("*.json")))
        stamped = "no" if heights is None else (heights or "pending")
        print(
            f"{record['list_date']} {record['kind']:9} size {record['size']:>4} "
            f"root {record['root'][:16]}... stamped: {stamped} reveals: {reveals}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
