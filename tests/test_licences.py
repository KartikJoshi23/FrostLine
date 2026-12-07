"""The licence records (GS3). Plan 8.1 has one row for every direct dependency that pyproject.toml
and dashboard/package.json name, at the version its lock file installs, with the licence the
installed package states. data/raw/SOURCES.md gives every source of raw data its licence or terms
and the date they were checked."""

from __future__ import annotations

import json
import re
import tomllib
from importlib import metadata

import pytest

from frostline.config import RAW, ROOT

PLAN = ROOT / "implementation-plan.md"
SOURCES = ROOT / "data" / "raw" / "SOURCES.md"
DICTIONARY = ROOT / "docs" / "data-dictionary.md"
DASHBOARD = ROOT / "dashboard"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
SPDX = re.compile(r"\(?[A-Za-z0-9.+-]+\)?(?: (?:AND|OR|WITH) \(?[A-Za-z0-9.+-]+\)?)*")
LINK = re.compile(r"https?://[^\s,;]+?(?=[.,;]?(?:\s|$))")
FROM_FILE = " (licence file)"
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE = re.compile(rf"\d{{1,2}} (?:{MONTHS}) \d{{4}}")


def normal(name: str) -> str:
    """One spelling for a Python package's name (PEP 503)."""
    return re.sub(r"[-_.]+", "-", name).lower()


def table(text: str, first: str) -> list[list[str]]:
    """The rows of the Markdown table whose header begins with `| first |`, as lists of cells."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"| {first} |"))
    rows = []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows


def plan_rows(first: str, python: bool) -> dict[str, tuple[str, str, str]]:
    """Plan 8.1's table of dependencies: package -> (group, version, licence)."""
    text = PLAN.read_text(encoding="utf-8")
    section = text[text.index("### 8.1 ") : text.index("### 8.2 ")]
    found = {}
    for cells in table(section, first):
        assert len(cells) == 4, f"plan 8.1, {cells[0]}: four cells expected"
        name = cells[0].strip("`")
        name = normal(name) if python else name
        assert name not in found, f"{name} has two rows in plan 8.1"
        found[name] = (cells[1], cells[2], cells[3])
    return found


def python_dependencies() -> dict[str, str]:
    """Every package pyproject.toml names -> its group: main, an extra, a dependency group, or
    build (the build backend)."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    groups = {"main": project["project"]["dependencies"]}
    groups |= project["project"].get("optional-dependencies", {})
    groups |= project.get("dependency-groups", {})
    groups["build"] = project["build-system"]["requires"]
    found = {}
    for group, requirements in groups.items():
        for requirement in requirements:
            name = normal(NAME.match(requirement).group(0))
            assert name not in found, f"{name} is named twice in pyproject.toml"
            found[name] = group
    return found


def python_locked() -> dict[str, str]:
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    return {normal(p["name"]): p["version"] for p in lock["package"] if "version" in p}


def dashboard_dependencies() -> dict[str, str]:
    package = json.loads((DASHBOARD / "package.json").read_text(encoding="utf-8"))
    return {
        n: group for group in ("dependencies", "devDependencies") for n in package.get(group, {})
    }


def dashboard_locked() -> dict[str, str]:
    """The versions pnpm-lock.yaml installs for package.json's own packages (its importer "."),
    without the peer packages pnpm adds in brackets."""
    text = (DASHBOARD / "pnpm-lock.yaml").read_text(encoding="utf-8")
    importer = text[text.index("\n  .:\n") : text.index("\npackages:")]
    pattern = r"^      '?([^'\n]+?)'?:\n        specifier: .+\n        version: ([^\s(]+)"
    return dict(re.findall(pattern, importer, flags=re.M))


def test_every_direct_dependency_has_one_row_in_plan_8_1():
    for wanted, first, python in (
        (python_dependencies(), "Python package", True),
        (dashboard_dependencies(), "Dashboard package", False),
    ):
        rows = plan_rows(first, python)
        assert sorted(set(wanted) - set(rows)) == [], f"no row in plan 8.1 ({first})"
        assert sorted(set(rows) - set(wanted)) == [], (
            f"a row in plan 8.1 names no dependency ({first})"
        )
        assert {name: row[0] for name, row in rows.items()} == wanted  # each row's group


def test_each_row_has_the_version_its_lock_file_installs():
    locked = python_locked()
    for name, (group, version, _) in plan_rows("Python package", True).items():
        if name in locked:
            assert version == locked[name], (
                f"{name}: plan 8.1 has {version}, uv.lock {locked[name]}"
            )
        else:  # only the build backend is outside uv.lock
            assert group == "build" and version.startswith("not locked"), name
    locked = dashboard_locked()
    for name, (_, version, _) in plan_rows("Dashboard package", False).items():
        assert version == locked[name], f"{name}: plan 8.1 has {version}, the lock {locked[name]}"


def test_each_python_licence_is_the_one_the_installed_package_states():
    for name, (group, _, licence) in plan_rows("Python package", True).items():
        if group == "build":
            continue  # uv builds the project in an environment of its own; it is not installed here
        expression = metadata.metadata(name).get("License-Expression")
        if expression:
            assert licence == expression, (
                f"{name}: plan 8.1 has {licence!r}, the package {expression!r}"
            )
        else:  # no expression in the metadata: read from the licence file the package ships
            assert licence.endswith(FROM_FILE) and licence != FROM_FILE.strip(), name
            files = [str(f).upper() for f in metadata.files(name) or []]
            if not any("LICEN" in f or "COPYING" in f for f in files):
                # networkit 11.3's Linux wheel (CI) ships no licence file, only the licence's
                # text in its metadata; its Windows wheel ships License.txt as well. That text
                # must then name the licence plan 8.1 gives.
                text = metadata.metadata(name).get("License") or ""
                wanted = licence.removesuffix(FROM_FILE)
                assert re.search(rf"\b{re.escape(wanted)}\b", text), (
                    f"{name} ships no licence file, and its metadata does not name {wanted!r}"
                )


def test_each_dashboard_licence_is_the_one_its_package_states():
    modules = DASHBOARD / "node_modules"
    if not modules.is_dir():
        pytest.skip("the dashboard's packages are not installed here (pnpm install)")
    for name, (_, _, licence) in plan_rows("Dashboard package", False).items():
        package = json.loads((modules / name / "package.json").read_text(encoding="utf-8"))
        stated = package["license"]
        if SPDX.fullmatch(stated):
            assert licence == stated, f"{name}: plan 8.1 has {licence!r}, the package {stated!r}"
        else:  # a licence that is not an SPDX expression is named by its link
            links = LINK.findall(stated)
            assert links and all(link in licence for link in links), f"{name}: {stated!r}"


def test_every_source_has_its_licence_and_the_date_it_was_checked():
    text = SOURCES.read_text(encoding="utf-8")
    for folder, source, licence, checked, _ in table(text, "Folder"):
        assert source and licence, f"{folder}: no source or no licence"
        assert DATE.fullmatch(checked), f"{folder}: no date checked"
    list_f = next(line for line in text.splitlines() if line.startswith("| Service |"))
    assert DATE.search(list_f)  # list F's terms were checked on the date its header gives
    for cells in table(text, "Service"):
        assert all(cells), f"list F, {cells[0]}: a cell is empty"


def test_every_raw_folder_has_a_row_in_sources():
    folders = {cells[0] for cells in table(SOURCES.read_text(encoding="utf-8"), "Folder")}
    named = set(re.findall(r"`raw/([^/`]+)/", DICTIONARY.read_text(encoding="utf-8")))
    assert named and sorted(named - folders) == [], "the data dictionary names a folder with no row"
    here = {path.name for path in RAW.iterdir() if path.is_dir()} if RAW.is_dir() else set()
    assert sorted(here - folders) == [], "a folder of data/raw on this laptop has no row"
