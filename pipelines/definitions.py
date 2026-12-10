"""Dagster runs the P1 steps, the P2 benchmark, the P3 checks and the P4 and P5 steps in order; a
failed blocking check stops the line (plan 7.1). The P5 Test steps refuse to run until the analysis
lock is recorded (plan 6.6). The job `daily_list` makes the day's live list (plan 6.9); its schedule
runs it at 00:30 UTC once it is turned on in Dagster's page, on the master laptop only.

uv run dagster dev -m pipelines.definitions
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import dagster as dg

from frostline import kg, lists, seeds
from frostline.clean import transfers as clean_transfers
from frostline.config import load_env
from frostline.evaluate import (
    benchmark,
    clusters,
    framing,
    freeze_types,
    networks,
    offramp,
    waterfall,
)
from frostline.features import build as features_build
from frostline.features import leakage
from frostline.models import graphsage, p5
from frostline.pull import quality
from frostline.registry import build as registry_build
from frostline.registry import pull as registry_pull
from frostline.trial import daily
from frostline.trongrid import TronGrid

EXPECTED_LISTS = {"OFAC": 352, "UK": 49, "EU": 3, "NBCTF": 688}


@dg.asset(group_name="registry", description="Freeze and vote events from TronGrid, append-only.")
def trongrid_events() -> dg.MaterializeResult:
    load_env()
    client = TronGrid()
    added = registry_pull.pull_events(client)
    added["proposal_transactions"] = registry_pull.pull_unexecuted_proposals(client)
    return dg.MaterializeResult(metadata={"calls": client.calls, **added})


@dg.asset(
    deps=[trongrid_events],
    group_name="registry",
    description="One row per wallet (plan 2.2).",
    config_schema={
        "raw_dir": dg.Field(
            str,
            default_value="",
            description=(
                "The raw event files to read: TronGrid's, appended to by each pull, when empty. "
                "P13's rerun from raw gives them as they stood at the pull the analysis lock "
                "fixed (section 5, item 13)."
            ),
        )
    },
)
def freeze_registry(context) -> dg.MaterializeResult:
    raw_dir = context.op_execution_context.op_config["raw_dir"]
    s = registry_build.build(Path(raw_dir)) if raw_dir else registry_build.build()
    return dg.MaterializeResult(metadata={"wallets": s["wallets"], "events": s["events"]})


@dg.asset_check(
    asset=freeze_registry, blocking=True, description="Every audited number reproduced."
)
def registry_matches_audit() -> dg.AssetCheckResult:
    s = json.loads((registry_build.OUT / "summary.json").read_text(encoding="utf-8"))
    diff = s["audit_differences"]
    return dg.AssetCheckResult(passed=not diff, metadata={"differences": ", ".join(diff) or "none"})


@dg.asset(group_name="lists", description="Official-list wallets and court labels; no names.")
def official_lists() -> dg.MaterializeResult:
    s = lists.build()
    return dg.MaterializeResult(metadata={"distinct": s["distinct_list_wallets"], **s["by_source"]})


@dg.asset_check(asset=official_lists, blocking=True, description="List counts as audited.")
def lists_match_audit() -> dg.AssetCheckResult:
    s = json.loads((lists.OUT / "summary.json").read_text(encoding="utf-8"))
    ok = s["by_source"] == EXPECTED_LISTS and s["distinct_list_wallets"] == 1038
    return dg.AssetCheckResult(passed=ok, metadata={"by_source": json.dumps(s["by_source"])})


@dg.asset(
    deps=[freeze_registry, official_lists], group_name="seeds", description="Fixed before the pull."
)
def seed_wallets() -> dg.MaterializeResult:
    s = seeds.build()
    return dg.MaterializeResult(
        metadata={"seed_wallets": s["seed_wallets"], "sha256": s["seed_csv_sha256"]}
    )


@dg.asset(
    deps=[freeze_registry, official_lists], group_name="evidence_graph", description="Plan 3.7."
)
def evidence_graph() -> dg.MaterializeResult:
    s = kg.build()
    return dg.MaterializeResult(metadata={"nodes": s["nodes"], "edges": s["edges"]})


@dg.asset(
    deps=[seed_wallets, freeze_registry],
    group_name="pull",
    description=(
        "The main pull's monthly files (plan 2.3). Only the gated command "
        "`frostline.pull.transfers run` writes them; this asset never queries BigQuery. It runs "
        "the plan 2.8 checks on them, with about 200 TronGrid calls."
    ),
)
def main_pull() -> dg.MaterializeResult:
    load_env()
    tron = TronGrid()
    report = quality.run_checks(tron=tron)
    report["trongrid_calls"] = tron.calls
    quality.write_report(report)
    return dg.MaterializeResult(
        metadata={
            "months": report["checks"]["months"]["found"],
            "failed": ", ".join(report["failed"]) or "none",
        }
    )


PULL_CHECKS = {
    "schema": "Each part of each month file against its Pandera schema.",
    "months": "All 34 months, each logged by the run with the seed list fixed before the pull.",
    "window": "Every transfer inside its month, and none from the held-out period.",
    "row_counts": "Rows against each month's totals and the hash sample's size; September 2025 "
    "against the sizing query.",
    "duplicates": "No transfer twice, and no wallet twice in a month's summaries.",
    "balances": "Balances rebuilt from the pull against Tether's destroyed amounts.",
    "trongrid_spot": "200 transfers compared with TronGrid.",
    "zenodo_gap": "The 1,061 wallets the Zenodo table lacks: found again, all in the seed list.",
}


def _pull_check(name: str, description: str) -> dg.AssetChecksDefinition:
    @dg.asset_check(
        asset=main_pull, name=name, blocking=True, description=f"Plan 2.8. {description}"
    )
    def _check() -> dg.AssetCheckResult:
        result = quality.read_report()["checks"][name]
        return dg.AssetCheckResult(
            passed=bool(result["passed"]), metadata={"result": dg.MetadataValue.json(result)}
        )

    return _check


@dg.asset_check(
    asset=main_pull,
    description=(
        "Plan 2.7. Gap wallets with real transfers from 2024 to their freeze. A warning, not a "
        "stop: it describes the benchmark table, not the pull."
    ),
)
def zenodo_gap_explained() -> dg.AssetCheckResult:
    result = quality.read_report()["checks"]["zenodo_gap"]
    return dg.AssetCheckResult(
        passed=bool(result["explained_passed"]),
        severity=dg.AssetCheckSeverity.WARN,
        metadata={"unexplained": result["unexplained"]},
    )


@dg.asset(
    deps=[main_pull],
    group_name="features",
    description=(
        "Plan 2.4: the pull in one address format (L10), zero-value records kept apart, and the "
        "planted-transfer marks judged at t."
    ),
)
def cleaned_transfers() -> dg.MaterializeResult:
    s = clean_transfers.build()
    return dg.MaterializeResult(
        metadata={
            "transfers": s["transfers"],
            "zero_value": s["zero_value"],
            "small_inbound": s["small_inbound"],
        }
    )


@dg.asset(
    deps=[cleaned_transfers, evidence_graph],
    group_name="evidence_graph",
    description="Plan 3.7: dated facts from the cleaned transfers that touch a registry wallet.",
)
def transfer_facts() -> dg.MaterializeResult:
    s = kg.build_transfer_facts()
    return dg.MaterializeResult(metadata={"edges": s["edges"]})


@dg.asset(
    deps=[cleaned_transfers, transfer_facts, freeze_registry],
    group_name="features",
    description=(
        "Plan 2.5, 2.6, 3.1 and 3.2: moments, Sets A and B, statuses and features at t; then the "
        "leakage checks L1 to L14. Test features stay shut until the analysis lock."
    ),
)
def features() -> dg.MaterializeResult:
    features_build.run()
    report = leakage.run_checks()
    leakage.write_report(report)
    return dg.MaterializeResult(metadata={"failed": ", ".join(report["failed"]) or "none"})


def _leakage_check(name: str, description: str) -> dg.AssetChecksDefinition:
    @dg.asset_check(
        asset=features, name=name, blocking=True, description=f"Plan 2.6, {name}. {description}"
    )
    def _check() -> dg.AssetCheckResult:
        result = leakage.read_report()["checks"][name]
        return dg.AssetCheckResult(
            passed=bool(result["passed"]), metadata={"result": dg.MetadataValue.json(result)}
        )

    return _check


@dg.asset(
    deps=[freeze_registry],
    group_name="benchmark",
    description=(
        "P2, plan 6.1 steps 1 and 2 on the Zenodo 24031003 table: the reported AUC rebuilt, then "
        "without the features that rebuild the balance, with batch-bootstrap intervals (6.4). "
        "Writes reports/p2_benchmark.json."
    ),
)
def zenodo_benchmark() -> dg.MaterializeResult:
    report = benchmark.run()
    benchmark.write_report(report)
    return dg.MaterializeResult(
        metadata={
            "step_1_auroc": report["step_1"]["auroc"]["value"],
            "step_2_auroc": report["step_2"]["auroc"]["value"],
        }
    )


@dg.asset_check(
    asset=zenodo_benchmark,
    description=(
        "Plan 9.2, P2: every reported AUC rebuilt to three decimals. A warning, not a stop: a "
        "difference is reported and explained (plan 11, risk 11)."
    ),
)
def zenodo_auc_reproduced() -> dg.AssetCheckResult:
    report = benchmark.read_report()
    return dg.AssetCheckResult(
        passed=benchmark.reproduced(report),
        severity=dg.AssetCheckSeverity.WARN,
        metadata={"claims": dg.MetadataValue.json(report["step_1"]["claims"])},
    )


@dg.asset(
    deps=[features],
    group_name="networks",
    description=(
        "P8, before the lock: networks, communities and the campaign test, red flags against "
        "Set B, and clusters with the 2-D map, on Learn and Tune; the off-ramp range when list F "
        "exists (plan 3.4, 3.5, RQ3, RQ5). Aggregates only."
    ),
)
def p8_networks() -> dg.MaterializeResult:
    networks.main([])
    clusters.main([])
    if offramp.LIST_F.is_file():
        offramp.main([])
    return dg.MaterializeResult(metadata={"list_f": offramp.LIST_F.is_file()})


@dg.asset(
    deps=[p8_networks, "p5_test"],  # by name: p5_test is defined further down
    group_name="networks",
    description="P8, after the lock only: the same on Test months.",
)
def p8_networks_test() -> dg.MaterializeResult:
    networks.main(["--test"])
    clusters.main(["--test"])
    if offramp.LIST_F.is_file():
        offramp.main(["--test"])
    return dg.MaterializeResult()


@dg.asset(
    deps=[features],
    group_name="models",
    description=(
        "P5, before the lock: models fitted on Learn and tuned on Tune, the Tune replay, the "
        "warning line for 1,000 warnings a month, the kept model and the live-scoring screen "
        "(plan 3.3, 6.7, 6.9). Writes reports/p5_tune.json."
    ),
)
def p5_tune() -> dg.MaterializeResult:
    report = p5.tune()
    p5.write_report(report)
    kept = report["kept_model"]
    return dg.MaterializeResult(
        metadata={
            "kept_model": kept["name"],
            "line": kept["line"],
            "screen": report["screen"]["choice"],
        }
    )


@dg.asset(
    deps=[p5_tune],
    group_name="models",
    description=(
        "P5, before the lock: GraphSAGE, time-respecting, on Learn, against LightGBM on Tune at "
        "seven days; kept only if the paired batch bootstrap's lower bound is above zero (plan "
        "3.3). Writes reports/p5_graphsage.json (aggregates only)."
    ),
)
def p5_graphsage() -> dg.MaterializeResult:
    report = graphsage.tune()
    graphsage.write_report(report)
    return dg.MaterializeResult(metadata={"kept": report["kept"]})


@dg.asset(
    deps=[p5_tune],
    group_name="models",
    description=(
        "P5, after the lock only: Test scoring, the four checks, the verdict, RQ1 and RQ2 (plan "
        "6.7). Refuses to run until the analysis lock is recorded in progress.md (6.6, L14)."
    ),
)
def p5_test() -> dg.MaterializeResult:
    report = p5.test()
    p5.write_report(report, p5.TEST_REPORT)
    return dg.MaterializeResult(metadata={"verdict": str(report["verdict"])})


@dg.asset(
    deps=[p5_tune],
    group_name="d3",
    description=(
        "P7, before the lock: the Full, Clean and Owner-only versions and the cost-to-frame test "
        "on Tune, simulated on a copy of the data (plan 3.1, 5.3). Writes "
        "reports/p7_cost_to_frame.json (aggregates only)."
    ),
)
def d3_cost_to_frame() -> dg.MaterializeResult:
    framing.main([])
    return dg.MaterializeResult()


@dg.asset(
    deps=[p5_test, d3_cost_to_frame],
    group_name="d3",
    description="P7, after the lock only: the cost-to-frame test on Test months.",
)
def d3_cost_to_frame_test() -> dg.MaterializeResult:
    framing.main(["--test"])
    return dg.MaterializeResult()


@dg.asset(
    deps=[p5_test, zenodo_benchmark],
    group_name="models",
    description=(
        "P5, after the lock only: waterfall steps 3 to 7 (plan 6.1) on our own pull. Refuses to "
        "run until the analysis lock is recorded."
    ),
)
def waterfall_steps() -> dg.MaterializeResult:
    if waterfall.main() != 0:
        raise PermissionError("waterfall steps 3 to 7 wait for the analysis lock (plan 6.6)")
    return dg.MaterializeResult()


@dg.asset(
    deps=[p5_tune, official_lists],
    group_name="d2",
    description=(
        "P6, before the lock: freeze types (origin and outcome), the composition by quarter, the "
        "range of freezes matched to lists, the type grid and the court test on Tune (plan 5.2, "
        "RQ4). Writes reports/p6_freeze_types.json (aggregates only)."
    ),
)
def d2_freeze_types() -> dg.MaterializeResult:
    for step in ("types", "grid", "court"):
        freeze_types.main([step])
    return dg.MaterializeResult()


@dg.asset(
    deps=[p5_test, d2_freeze_types],
    group_name="d2",
    description="P6, after the lock only: the type grid and the court test on Test months.",
)
def d2_freeze_types_test() -> dg.MaterializeResult:
    for step in ("grid", "court"):
        freeze_types.main([step, "--test"])
    return dg.MaterializeResult()


@dg.op(description="Plan 6.9: screen, history, score, seal, stamp and publish today's list.")
def make_daily_list(context) -> None:
    load_env()
    result = daily.run_day(
        datetime.now(UTC).date(), daily.real_outside(), rehearsal=False, say=context.log.info
    )
    if result["problems"]:
        raise dg.Failure(description="; ".join(result["problems"]))


@dg.job(description="The day's live list, one run a day on the master laptop (plan 6.9).")
def daily_list() -> None:
    make_daily_list()


daily_list_schedule = dg.ScheduleDefinition(
    job=daily_list,
    cron_schedule="30 0 * * *",
    execution_timezone="UTC",
    default_status=dg.DefaultScheduleStatus.STOPPED,
    description="Half an hour after the data cut-off; turned on by hand on the master laptop.",
)


defs = dg.Definitions(
    assets=[
        trongrid_events,
        freeze_registry,
        official_lists,
        seed_wallets,
        evidence_graph,
        zenodo_benchmark,
        main_pull,
        cleaned_transfers,
        transfer_facts,
        features,
        p8_networks,
        p5_tune,
        p5_graphsage,
        p5_test,
        d3_cost_to_frame,
        d3_cost_to_frame_test,
        waterfall_steps,
        p8_networks_test,
        d2_freeze_types,
        d2_freeze_types_test,
    ],
    asset_checks=[
        registry_matches_audit,
        lists_match_audit,
        zenodo_auc_reproduced,
        *(_pull_check(name, text) for name, text in PULL_CHECKS.items()),
        zenodo_gap_explained,
        *(_leakage_check(name, text) for name, text in leakage.CHECKS.items()),
    ],
    jobs=[daily_list],
    schedules=[daily_list_schedule],
)
