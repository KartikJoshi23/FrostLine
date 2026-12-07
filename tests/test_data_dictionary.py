"""docs/data-dictionary.md against the code (GS2). Every data file the code names is in it, and the
columns and types it gives match: the tables P1's steps build from made-up raw files, the tables
P4's steps build in the made-up world of tests/p4world.py, the columns the code fixes, and the
files on the laptop that runs the tests (CI has none, so that test skips there). The dictionary
also keeps to the wording rules of plan 10.2 and names no address. Every wallet here is made up."""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import polars as pl
import pytest

from frostline import kg, lists, nbctf, ofac_history, seeds
from frostline.config import DATA, RAW, ROOT
from frostline.evaluate import offramp
from frostline.features.columns import FEATURES
from frostline.pull import transfers as main_pull
from frostline.qa import wording
from frostline.registry import build as registry_build
from frostline.registry import pull as registry_pull
from frostline.tron import base58_to_hex, hex_to_base58

DICTIONARY = ROOT / "docs" / "data-dictionary.md"
TABLES = (".parquet", ".csv", ".jsonl")
HEADING = re.compile(r"^### `([^`]+)`[^\n]*\n", re.M)
TABLE_HEAD = re.compile(r"^\| (Column|Column read) \| Type \| Meaning \|$", re.M)
ROW = re.compile(r"^\| `([^`]+)` \| ([^|]+?) \|")
SAME_AS = re.compile(r"Columns as `([^`]+)`")
CODE_NAME = re.compile(r"""["']([^"'\s]*\.(?:parquet|csv|jsonl|duckdb))["']""")
PLACEHOLDER = re.compile(r"\{[^{}]*\}|YYYY-MM(?:-DD)?")
JSON_TYPES = {
    bool: "boolean",
    int: "integer",
    float: "number",
    str: "string",
    list: "array",
    dict: "object",
}
BIGQUERY_TYPES = {
    "STRING": "String",
    "DATE": "Date",
    "TIMESTAMP": "Datetime(us, UTC)",
    "INT64": "Int64",
}


@dataclass
class Section:
    path: str  # as in the heading: braces and YYYY-MM kept
    body: str
    columns: dict[str, str]  # name -> type, braces expanded
    every_column: bool  # "Column": the file has exactly these; "Column read": at least these


def expand(pattern: str) -> list[str]:
    """`a_{x,y}` -> `a_x`, `a_y`; several brace groups multiply."""
    found = re.search(r"\{([^{}]*)\}", pattern)
    if not found:
        return [pattern]
    head, tail = pattern[: found.start()], pattern[found.end() :]
    return [name for part in found.group(1).split(",") for name in expand(head + part + tail)]


def sections(text: str | None = None) -> dict[str, Section]:
    text = DICTIONARY.read_text(encoding="utf-8") if text is None else text
    heads = list(HEADING.finditer(text))
    out: dict[str, Section] = {}
    for i, head in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        body = text[head.end() : end]
        columns: dict[str, str] = {}
        table = TABLE_HEAD.search(body)
        every = True
        if table:
            every = table.group(1) == "Column"
            for line in body[table.end() :].strip().splitlines()[1:]:
                row = ROW.match(line)
                if not row:
                    break
                for name in expand(row.group(1)):
                    assert name not in columns, f"{head.group(1)}: {name} twice"
                    columns[name] = " ".join(row.group(2).split())
        out[head.group(1)] = Section(head.group(1), body, columns, every)
    for s in out.values():  # "Columns as `path`" takes that section's columns
        same = SAME_AS.search(s.body)
        if same and not s.columns:
            s.columns, s.every_column = out[same.group(1)].columns, out[same.group(1)].every_column
    return out


def section_for(relative: str) -> Section:
    """The section whose heading covers this path under data/."""
    for s in sections().values():
        for name in expand(s.path):
            pattern = r"\d{4}-\d{2}".join(re.escape(part) for part in name.split("YYYY-MM"))
            if re.fullmatch(pattern, relative):
                return s
    raise AssertionError(f"{relative} has no section in {DICTIONARY.name}")


def type_name(dtype: pl.DataType) -> str:
    if isinstance(dtype, pl.Datetime):
        return f"Datetime({dtype.time_unit}, {dtype.time_zone})"
    return str(dtype)


def parquet_columns(path: Path) -> dict[str, str]:
    return {k: type_name(v) for k, v in pl.read_parquet_schema(path).items()}


def csv_columns(path: Path, wanted: dict[str, str]) -> dict[str, str]:
    """The header, which may follow a title line; semicolons or commas."""
    first = next(iter(wanted))
    with path.open(encoding="utf-8-sig", errors="replace") as f:
        lines = [f.readline() for _ in range(5)]
    for line in lines:
        sep = ";" if line.count(";") > line.count(",") else ","
        fields = next(csv.reader([line], delimiter=sep), [])
        if first in fields:
            return dict.fromkeys(fields, "text")
    raise AssertionError(f"{path.name}: no header line with {first!r}")


def jsonl_columns(path: Path) -> dict[str, str | None]:
    """The keys of the file's opening line, with their JSON types (None for null)."""
    with path.open(encoding="utf-8") as f:
        row = json.loads(f.readline())
    return {k: (None if v is None else JSON_TYPES[type(v)]) for k, v in row.items()}


def check(section: Section, path: Path) -> None:
    """The file at path has the columns and types its section gives."""
    doc = section.columns
    assert doc, f"{section.path}: no columns"
    if path.suffix == ".jsonl":  # keys may vary by row: each key found must be documented
        found = jsonl_columns(path)
        assert set(found) <= set(doc), f"{path.name}: not documented: {set(found) - set(doc)}"
        wrong = {k: (t, doc[k]) for k, t in found.items() if t is not None and t != doc[k]}
        assert not wrong, f"{path.name}: types differ (file, dictionary): {wrong}"
        return
    found = parquet_columns(path) if path.suffix == ".parquet" else csv_columns(path, doc)
    if section.every_column:
        assert found == doc, f"{section.path}: file {found}, dictionary {doc}"
    else:
        missing = set(doc) - set(found)
        assert not missing, f"{section.path}: the file lacks {missing}"
        wrong = {k: (found[k], t) for k, t in doc.items() if found[k] != t}
        assert not wrong, f"{section.path}: types differ (file, dictionary): {wrong}"


# --- the dictionary itself ---------------------------------------------------------------------


def test_every_table_section_has_its_columns_and_its_steps():
    for s in sections().values():
        if s.path.endswith(TABLES):
            assert s.columns, f"{s.path}: no column table and no 'Columns as'"
        assert re.search(r"\*\*(Written|Read)", s.body), f"{s.path}: no writer or reader"


def test_the_dictionary_keeps_the_wording_rules_and_names_no_address():
    text = DICTIONARY.read_text(encoding="utf-8")
    assert wording.banned_words(text) == []
    assert not lists.find_addresses(text)
    assert not re.search(r"\b(0x|41)?[0-9a-fA-F]{40}\b", text)


def test_every_data_file_the_code_names_is_in_the_dictionary():
    text = DICTIONARY.read_text(encoding="utf-8")
    known: set[str] = set()
    for span in re.findall(r"`([^`]+)`", text):
        known.add(PLACEHOLDER.sub("{}", span).rsplit("/", 1)[-1])
        known.update(name.rsplit("/", 1)[-1] for name in expand(span))
    named: dict[str, str] = {}
    for folder in (ROOT / "src" / "frostline", ROOT / "pipelines"):
        for path in sorted(folder.rglob("*.py")):
            for name in CODE_NAME.findall(path.read_text(encoding="utf-8")):
                base = name.rsplit("/", 1)[-1]
                # f"{month}.parquet" or "*.parquet" names a folder's files, not one table
                if not base.startswith(("{", "*", ".")):
                    named[base] = path.relative_to(ROOT).as_posix()
    missing = {
        n: where
        for n, where in named.items()
        if n not in known and PLACEHOLDER.sub("{}", n) not in known
    }
    assert not missing, f"data files the code names and the dictionary lacks: {missing}"


# --- columns the code fixes ---------------------------------------------------------------------


def test_the_main_pull_has_the_columns_of_its_query():
    want = {name: BIGQUERY_TYPES[kind] for name, kind in main_pull.COLUMNS}
    assert section_for("raw/bigquery/pull/2024-01.parquet").columns == want
    assert section_for("raw/bigquery/heldout/A-2026-11.parquet").columns == want
    assert section_for("raw/bigquery/heldout/B-2026-05.parquet").columns == want


def test_list_f_and_the_features_have_the_columns_the_code_fixes():
    assert list(section_for("raw/list_f.csv").columns) == list(offramp.LIST_F_COLUMNS)
    for split in ("learn", "tune", "test"):
        doc = section_for(f"interim/features/features-{split}.parquet").columns
        assert set(doc) == {"obs_id", "version", *FEATURES}


# --- P1's tables, built from made-up raw files ----------------------------------------------------

T0 = datetime(2025, 3, 1, 12, tzinfo=UTC)  # a Learn month (config [splits])
DAY = timedelta(days=1)


def wallet(i: int) -> str:
    return hex_to_base58(f"{0xF0057 + i:040x}")


def ms(t: datetime) -> int:
    return int(t.timestamp() * 1000)


def event(name: str, t: datetime, tx: str, result: dict) -> dict:
    return {
        "block_number": ms(t) // 3000,
        "block_timestamp": ms(t),
        "event_index": 0,
        "event_name": name,
        "result": result,
        "transaction_id": tx,
    }


def submit_data(selector: str, target: str) -> str:
    """Call data of submitTransaction(destination, 0, selector + address)."""
    inner = selector + base58_to_hex(target).rjust(64, "0")
    words = ["00" * 32, "00" * 32, f"{96:064x}", f"{len(inner) // 2:064x}"]
    return "c6427474" + "".join(words) + inner.ljust(128, "0")


def user(w: str) -> dict:
    return {"_user": "41" + base58_to_hex(w)}


def vote_call(target: str) -> dict:
    """raw_data of a submitting transaction whose vote would freeze the target."""
    data = submit_data("0ecb93c0", target)
    return {"contract": [{"parameter": {"value": {"data": data}}}]}


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r) + "\n" for r in rows)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


class NoNewEvents:
    """A TronGrid client with nothing new: the pull only logs itself."""

    has_key, calls = False, 0

    def events(self, contract, event_name, min_ts=0):
        self.calls += 1
        return []


@pytest.fixture
def p1(tmp_path_factory, monkeypatch) -> Path:
    """Every P1 step on made-up raw files: wallet A frozen after an earlier vote never executed,
    then released and its USDT destroyed; B frozen; C only voted on; D a comparison wallet of
    the Early Detection study; A and E on OFAC, E on the UK list, F on the EU list, G on an
    NBCTF order, H with a court label. Returns the folder that stands for data/."""
    a, b, c, d, e, f, g, h = (wallet(i) for i in range(8))
    # A short root, not tmp_path: the court file's own path under data/raw is long, and with
    # tmp_path's folder (named after the test) it came to 267 characters on the master laptop,
    # past the 260 that Windows can open.
    tmp_path = tmp_path_factory.mktemp("p1")
    data = tmp_path / "data"
    raw, interim = data / "raw", data / "interim"
    tron = raw / "trongrid"
    write_jsonl(
        tron / "Submission.jsonl",
        [
            event("Submission", T0 - 5 * DAY, "sub-3", {"transactionId": "3"}),
            event("Submission", T0, "sub-1", {"transactionId": "1"}),
            event("Submission", T0 + timedelta(minutes=30), "sub-2", {"transactionId": "2"}),
            event("Submission", T0 + DAY, "sub-4", {"transactionId": "4"}),
        ],
    )
    write_jsonl(
        tron / "Execution.jsonl",
        [
            event("Execution", T0 + timedelta(minutes=5), "exec-1", {"transactionId": "1"}),
            event("Execution", T0 + timedelta(minutes=35), "exec-2", {"transactionId": "2"}),
        ],
    )
    write_jsonl(
        tron / "AddedBlackList.jsonl",
        [
            event("AddedBlackList", T0 + timedelta(minutes=5), "exec-1", user(a)),
            event("AddedBlackList", T0 + timedelta(minutes=35), "exec-2", user(b)),
        ],
    )
    write_jsonl(
        tron / "RemovedBlackList.jsonl",
        [event("RemovedBlackList", T0 + 30 * DAY, "release-1", user(a))],
    )
    destroyed = {"_blackListedUser": "41" + base58_to_hex(a), "_balance": "2500000"}
    write_jsonl(
        tron / "DestroyedBlackFunds.jsonl",
        [event("DestroyedBlackFunds", T0 + 40 * DAY, "destroy-1", destroyed)],
    )
    write_jsonl(
        tron / registry_pull.PROPOSAL_TXS,
        [{"txID": "sub-3", "raw_data": vote_call(a)}, {"txID": "sub-4", "raw_data": vote_call(c)}],
    )
    registry_pull.pull_all(NoNewEvents(), tron)  # logs the pull in pulls.jsonl

    history = tmp_path / "ofac-history.jsonl"
    trx, usdt = ofac_history.FILES
    write_jsonl(
        history,
        [
            {"file": trx, "sha": "c1", "date": "2024-01-02T00:00:00Z", "addresses": []},
            {"file": trx, "sha": "c2", "date": "2025-01-10T00:00:00Z", "addresses": [a]},
            {"file": usdt, "sha": "c3", "date": "2024-01-02T00:00:00Z", "addresses": [e]},
        ],
    )
    write_text(raw / "ofac_mirror" / trx, f"{a}\n")
    write_text(raw / "ofac_mirror" / usdt, f"{e}\n")
    write_text(
        raw / "uk_sanctions" / "UK-Sanctions-List.csv",
        f"Report Date: 01-Dec-2026\nOther Information,Date Designated\nWallet: {e},01/02/2025\n",
    )
    eu_head = (
        "Entity_DesignationDate;Entity_Regulation_PublicationDate;NameAlias_Remark;"
        "Address_ContactInfo;Address_Remark"
    )
    write_text(
        raw / "eu_sanctions" / "csvFullSanctionsList_1_1.csv",
        f"{eu_head}\n2025-04-01;;;{f};\n",
    )
    nbctf.write({g: ("2025-05-01", True)}, raw / "opensanctions_il_mod_crypto" / nbctf.OUT.name)
    write_text(
        raw / lists.COURT_CSV.relative_to(RAW),
        f"address,ground_truth_role_label\n{h},fraud platform\n",
    )
    zenodo = raw / "zenodo_24031003" / "model_data.parquet"
    zenodo.parent.mkdir(parents=True)
    pl.DataFrame({"address": [d, a], "label": [0, 1]}).write_parquet(zenodo)

    monkeypatch.setattr(  # the audit needs the real chain; the columns do not
        registry_build, "audit_numbers", lambda *args, **kw: {"splits_audit_definition": {}}
    )
    monkeypatch.setattr(ofac_history, "HISTORY", history)
    monkeypatch.setattr(seeds, "REGISTRY", interim / "registry")
    monkeypatch.setattr(seeds, "LISTS", interim / "lists")
    monkeypatch.setattr(kg, "LISTS", interim / "lists")
    registry_build.build(tron, interim / "registry")
    lists.build(raw, interim / "lists")
    seeds.build(raw, data / "final")
    kg.build(interim / "registry", interim / "kg")
    return data


P1_FILES = [
    "raw/trongrid/pulls.jsonl",
    "raw/opensanctions_il_mod_crypto/nbctf_tron_addresses.csv",
    "interim/registry/events.parquet",
    "interim/registry/proposals.parquet",
    "interim/registry/wallets.parquet",
    "interim/registry/batches.parquet",
    "interim/lists/list_entries.parquet",
    "interim/lists/court_labels.parquet",
    "interim/kg/edges.parquet",
    "interim/kg/nodes.parquet",
    "final/seed_wallets.parquet",
    "final/seed_wallets.csv",
]


def test_the_p1_tables_match_the_dictionary(p1):
    for relative in P1_FILES:
        check(section_for(relative), p1 / relative)
    # every column has a value somewhere, so each type above is the one the code gives it
    for relative in P1_FILES[2:-1]:
        frame = pl.read_parquet(p1 / relative)
        empty = [c for c in frame.columns if frame[c].null_count() == frame.height]
        assert not empty, f"{relative}: the made-up data leave {empty} empty"


# --- P4's tables, from the made-up world of tests/p4world.py --------------------------------------


def test_the_p4_tables_match_the_dictionary(p4):
    folders = {
        "interim/transfers/": p4.transfers_dir,
        "interim/features/": p4.out,
        "interim/kg/transfer_edges": p4.root / "kg",
    }
    seen = 0
    for s in sections().values():
        prefix = next((p for p in folders if s.path.startswith(p)), None)
        if prefix is None or not s.path.endswith(".parquet"):
            continue
        for relative in expand(s.path):
            path = folders[prefix] / relative.rsplit("/", 1)[-1]
            assert path.is_file(), f"the P4 world has no {relative}"
            check(s, path)
            seen += 1
    assert seen == 13  # 4 transfer tables, the transfer facts, observations, Set B, 2 x 3 splits


# --- the files on this laptop --------------------------------------------------------------------


def laptop_files(s: Section) -> list[Path]:
    out = []
    for name in expand(s.path):
        if not name.endswith(TABLES):
            continue
        if "YYYY-MM" in name:
            out += sorted(DATA.glob(name.replace("YYYY-MM", "????-??")))
        elif (DATA / name).is_file():
            out.append(DATA / name)
    return out


def test_the_files_on_this_laptop_match_the_dictionary():
    found = [(s, path) for s in sections().values() for path in laptop_files(s)]
    if not found:
        pytest.skip("no data files on this laptop (as in CI)")
    for s, path in found:
        check(s, path)
