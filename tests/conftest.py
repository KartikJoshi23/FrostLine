"""Shared test fixtures."""

from __future__ import annotations

import pytest

from p4world import Run, run_world


@pytest.fixture(scope="session")
def p4(tmp_path_factory: pytest.TempPathFactory) -> Run:
    """Every P4 step, run once on the made-up world of tests/p4world.py."""
    return run_world(tmp_path_factory.mktemp("p4world"))
