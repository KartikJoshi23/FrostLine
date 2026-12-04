"""The P12 sealing commands (plan 6.9). Steps that send or publish anything need --approved.

    uv run python -m frostline.trial seal --input LIST.csv [--date YYYY-MM-DD] --approved
    uv run python -m frostline.trial seal --input LIST.csv --date YYYY-MM-DD --rehearsal
    uv run python -m frostline.trial stamp --date YYYY-MM-DD [--rehearsal] --approved
    uv run python -m frostline.trial upgrade --date YYYY-MM-DD [--rehearsal]
    uv run python -m frostline.trial reveal --date YYYY-MM-DD --wallet T... --approved
    uv run python -m frostline.trial verify trial/YYYY-MM-DD/reveals/T....json
    uv run python -m frostline.trial seal-time --date YYYY-MM-DD [--rehearsal]
    uv run python -m frostline.trial judge [--approved]
    uv run python -m frostline.trial status
    uv run python -m frostline.trial backup --out FOLDER
    uv run python -m frostline.trial restore FILE --into FOLDER

The day's list comes from the daily job (frostline.trial.daily), whose `run` command also seals,
stamps and publishes it; these commands do one step at a time. Printouts hold dates, sizes,
roots, block heights and counts only; a wallet appears only in a reveal, which is made only for
a wallet Tether has frozen, and in the judged summary's hits, which are frozen wallets too.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import polars as pl

from frostline.config import INTERIM, load_env
from frostline.trial import backup, blocks, judge, lists, stamp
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
        raise SystemExit(f"refused: {what} needs --approved, typed by the person at the laptop")


def _password(*, confirm: bool) -> bytes:
    """FROSTLINE_BACKUP_PASSWORD from .env, else typed (twice for a new backup); never shown."""
    load_env()
    given = os.environ.get("FROSTLINE_BACKUP_PASSWORD", "")
    if given:
        return given.encode()
    first = getpass.getpass("backup password: ")
    if confirm and getpass.getpass("the same password again: ") != first:
        raise SystemExit("refused: the two passwords differ")
    return first.encode()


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
    seal_time = sub.add_parser("seal-time")
    seal_time.add_argument("--date", type=date.fromisoformat, required=True)
    seal_time.add_argument("--rehearsal", action="store_true")
    sub.add_parser("judge").add_argument("--approved", action="store_true")
    sub.add_parser("status")
    sub.add_parser("backup").add_argument("--out", type=Path, required=True)
    restore = sub.add_parser("restore")
    restore.add_argument("backup_file", type=Path)
    restore.add_argument("--into", type=Path, required=True)
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    if args.cmd in ("backup", "restore"):
        try:
            if args.cmd == "backup":
                print(json.dumps(backup.make(args.out, _password(confirm=True))))
            else:
                names = backup.restore(args.backup_file, _password(confirm=False), args.into)
                print(f"{len(names)} files restored into {args.into}")
        except backup.BackupError as exc:
            raise SystemExit(f"refused: {exc}") from exc
        return 0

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

    if args.cmd == "seal-time":
        try:
            record = blocks.write_seal(args.date, rehearsal=args.rehearsal)
        except blocks.SealTimeError as exc:
            raise SystemExit(f"no seal time: {exc}") from exc
        print(json.dumps(record))
        return 0

    if args.cmd == "judge":
        summary = judge.run(write=args.approved)
        print(json.dumps(judge.counts_only(summary)))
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
        seal_file = root_file.parent / "seal.json"
        sealed = (
            json.loads(seal_file.read_text(encoding="utf-8"))["seal_utc"]
            if seal_file.is_file()
            else "not read yet"
        )
        print(
            f"{record['list_date']} {record['kind']:9} size {record['size']:>4} "
            f"root {record['root'][:16]}... stamped: {stamped} seal time: {sealed} "
            f"reveals: {reveals}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
