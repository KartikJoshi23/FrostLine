def test_dagster_definitions_load():
    from pipelines.definitions import defs

    names = {a.key.to_user_string() for a in defs.assets}
    assert {
        "trongrid_events",
        "freeze_registry",
        "official_lists",
        "seed_wallets",
        "evidence_graph",
        "main_pull",
    } <= names


def test_every_plan_2_8_check_is_a_blocking_dagster_check_on_the_pull(tmp_path, monkeypatch):
    import json

    import dagster as dg
    from pipelines.definitions import PULL_CHECKS, defs

    from frostline.pull import quality

    specs = {
        spec.name: spec
        for checks in defs.asset_checks
        for spec in checks.check_specs
        if spec.asset_key == dg.AssetKey("main_pull")
    }
    names = {
        "schema",
        "months",
        "window",
        "row_counts",
        "duplicates",
        "balances",
        "trongrid_spot",
        "zenodo_gap",
    }
    assert set(PULL_CHECKS) == names
    assert all(specs[n].blocking for n in names)
    assert not specs["zenodo_gap_explained"].blocking

    # Each check reads its own entry of the report the asset wrote.
    report = {"checks": {n: {"passed": n != "balances"} for n in names}}
    report["checks"]["zenodo_gap"] |= {"explained_passed": False, "unexplained": 3}
    path = tmp_path / "p3_quality.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    monkeypatch.setattr(quality, "REPORT", path)
    results = {}
    for checks in defs.asset_checks:
        spec = next(iter(checks.check_specs))
        if spec.asset_key == dg.AssetKey("main_pull"):
            results[spec.name] = checks(dg.build_asset_check_context())
    assert {n: r.passed for n, r in results.items() if n in names} == {
        n: n != "balances" for n in names
    }
    assert not results["zenodo_gap_explained"].passed
    assert results["zenodo_gap_explained"].severity == dg.AssetCheckSeverity.WARN
