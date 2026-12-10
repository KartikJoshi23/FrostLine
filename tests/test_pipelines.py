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


def test_the_benchmark_is_in_the_line_with_a_warning_check(tmp_path, monkeypatch):
    import json

    import dagster as dg
    from pipelines.definitions import defs

    from frostline.evaluate import benchmark

    deps = {
        a.key.to_user_string(): {k.to_user_string() for k in a.dependency_keys} for a in defs.assets
    }
    assert deps["zenodo_benchmark"] == {"freeze_registry"}
    checks = {
        spec.name: (spec, c)
        for c in defs.asset_checks
        for spec in c.check_specs
        if spec.asset_key == dg.AssetKey("zenodo_benchmark")
    }
    spec, check = checks["zenodo_auc_reproduced"]
    assert not spec.blocking
    claims = [{"name": "behavioral_auc", "same_to_three_decimals": False}]
    path = tmp_path / "p2_benchmark.json"
    path.write_text(json.dumps({"step_1": {"claims": claims}}), encoding="utf-8")
    monkeypatch.setattr(benchmark, "REPORT", path)
    result = check(dg.build_asset_check_context())
    assert not result.passed and result.severity == dg.AssetCheckSeverity.WARN


def test_the_p5_steps_follow_the_features():
    from pipelines.definitions import defs

    deps = {
        a.key.to_user_string(): {k.to_user_string() for k in a.dependency_keys} for a in defs.assets
    }
    assert deps["p5_tune"] == {"features"}
    assert deps["p5_graphsage"] == {"p5_tune"}
    assert deps["p8_networks"] == {"features"}
    assert deps["p8_networks_test"] == {"p8_networks", "p5_test"}
    assert deps["p5_test"] == {"p5_tune"}
    assert deps["d3_cost_to_frame"] == {"p5_tune"}
    assert deps["d3_cost_to_frame_test"] == {"p5_test", "d3_cost_to_frame"}
    assert deps["waterfall_steps"] == {"p5_test", "zenodo_benchmark"}
    assert deps["d2_freeze_types"] == {"p5_tune", "official_lists"}
    assert deps["d2_freeze_types_test"] == {"p5_test", "d2_freeze_types"}


def test_the_p4_steps_follow_the_pull_and_the_evidence_graph():
    from pipelines.definitions import defs

    deps = {
        a.key.to_user_string(): {k.to_user_string() for k in a.dependency_keys} for a in defs.assets
    }
    assert deps["cleaned_transfers"] == {"main_pull"}
    assert deps["transfer_facts"] == {"cleaned_transfers", "evidence_graph"}
    assert deps["features"] == {"cleaned_transfers", "transfer_facts", "freeze_registry"}


def test_every_leakage_check_is_a_blocking_dagster_check_on_the_features(tmp_path, monkeypatch):
    import json

    import dagster as dg
    from pipelines.definitions import defs

    from frostline.features import leakage

    specs = {
        spec.name: spec
        for checks in defs.asset_checks
        for spec in checks.check_specs
        if spec.asset_key == dg.AssetKey("features")
    }
    assert set(specs) == set(leakage.CHECKS) == {f"L{i}" for i in range(1, 15)}
    assert all(spec.blocking for spec in specs.values())

    # Each check reads its own entry of the report the asset wrote.
    report = {"checks": {n: {"passed": n != "L7"} for n in leakage.CHECKS}}
    path = tmp_path / "p4_leakage.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    monkeypatch.setattr(leakage, "REPORT", path)
    results = {}
    for checks in defs.asset_checks:
        spec = next(iter(checks.check_specs))
        if spec.asset_key == dg.AssetKey("features"):
            results[spec.name] = checks(dg.build_asset_check_context())
    assert {n: r.passed for n, r in results.items()} == {n: n != "L7" for n in leakage.CHECKS}


def test_the_daily_list_has_a_job_and_a_schedule_that_starts_turned_off():
    import dagster as dg
    from pipelines.definitions import defs

    assert defs.resolve_job_def("daily_list").name == "daily_list"
    schedule = defs.resolve_schedule_def("daily_list_schedule")
    assert schedule.cron_schedule == "30 0 * * *" and schedule.execution_timezone == "UTC"
    assert schedule.default_status == dg.DefaultScheduleStatus.STOPPED  # turned on by hand


def test_the_registry_step_reads_the_raw_folder_it_is_given(monkeypatch, tmp_path):
    import dagster as dg
    from pipelines import definitions

    seen = []

    def built(*args):
        seen.append(args)
        return {"wallets": 1, "events": 2}

    monkeypatch.setattr(definitions.registry_build, "build", built)
    assets, only = list(definitions.defs.assets), dg.AssetSelection.assets("freeze_registry")
    assert dg.materialize(assets, selection=only).success  # TronGrid's raw files, by default
    config = {"ops": {"freeze_registry": {"config": {"raw_dir": str(tmp_path)}}}}
    assert dg.materialize(assets, selection=only, run_config=config).success
    assert seen == [(), (tmp_path,)]
