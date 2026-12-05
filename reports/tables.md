# FrostLine: report tables

Built by `uv run python -m frostline.qa.pack` from the reports below; every number is read from them, never typed in. A table whose report does not exist yet says so.

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

Reports read:

- `reports/p2_benchmark.json`: SHA-256 `1c731e051d7e50c7`
- `reports/p5_tune.json`: SHA-256 `0de93e0db12fdab3`
- `reports/p5_test.json`: not written yet
- `reports/p5_waterfall.json`: not written yet
- `reports/p6_freeze_types.json`: SHA-256 `f0a1fdf8fe4611ad`
- `reports/p7_cost_to_frame.json`: SHA-256 `af14eb25ef215ccf`
- `reports/p8_networks.json`: SHA-256 `17c0836b3ec44062`
- `reports/p8_offramp.json`: SHA-256 `5cf10603c25e9058`
- `trial/summary.json`: not written yet

## Table 1. The Zenodo benchmark, rebuilt

Plan 6.1, steps 1 and 2 (P2). Source: reports/p2_benchmark.json, step_1 and step_2.

| Figure | Reported | Rebuilt | Same to three decimals |
|---|---|---|---|
| full AUC | 0.969 | 0.9687 | yes |
| behavioural AUC | 0.965 | 0.9653 | yes |
| behavioural F1 | 0.881 | 0.8864 | no |
| AUC clean labels | 0.968 | 0.9683 | yes |
| logistic AUC | 0.850 | 0.8503 | yes |

Step 1, the authors' behavioural features: AUROC 0.965 (0.957 to 0.973), AUPRC 0.950 (0.939 to 0.960), with 95% intervals.

Step 2, without the features that rebuild the balance (in_value, out_value, passthrough): AUROC 0.948 (0.939 to 0.958), a change of -0.017 (-0.022 to -0.013) from step 1.

## Table 2. The AUC waterfall, steps 2 to 7

Plan 6.1 (P5). Source: reports/p5_waterfall.json, cumulative and alone.

Not run yet: it waits for the analysis lock (plan 6.6).

## Table 3. Fixed on the Tune months, before the lock

Plan 3.3, 6.7, 6.9 (P5). Source: reports/p5_tune.json, kept_model, tune_replay and screen.

| What | Value |
|---|---|
| Kept model | lightgbm (num_leaves 15) |
| Feature set | with_balance |
| Warning line, for 1,000 warnings a month | 0.9585 |
| Warnings a month at that line, Tune replay | 816 |
| Line for 100 warnings a month | 0.9846 (1 a month on Tune) |
| Line for 500 warnings a month | 0.9619 (413 a month on Tune) |
| Screen for the live lists | usdt_7d |
| Right warnings per 1,000, Tune replay | 6.5 |
| Votes caught early, Tune replay | 6 of 363 |

The Tune months are where the model, the line and the screen were chosen. These figures fixed the method before the lock; they are not results of the Test months.

## Table 4. The four checks and the verdict

Plan 6.7 (P5). Source: reports/p5_test.json, check_1_real_by_moment, check_2_better, check_3_useful, check_4_strong and verdict.

Not run yet: it waits for the analysis lock (plan 6.6).

## Table 5. How early: AUROC against Set B at the eight moments

Plan RQ2, 6.3 (P5). Source: reports/p5_test.json, check_1_real_by_moment and rq2_checklist_by_moment.

Not run yet: it waits for the analysis lock (plan 6.6).

## Table 6. The honest count: right, early and wrong per 1,000 warnings

Plan RQ2, 6.2, 6.7 (P5); scene 5. Source: reports/p5_test.json, honest_count.

Not run yet: it waits for the analysis lock (plan 6.6).

## Table 7. The calendar replay of the Test months

Plan RQ2 (P5). Source: reports/p5_test.json, test_replay.

Not run yet: it waits for the analysis lock (plan 6.6).

## Table 8. RQ1: the 10 largest differences from Set B at 7 days

Plan RQ1 (P5). Source: reports/p5_test.json, rq1_against_set_b.

Not run yet: it waits for the analysis lock (plan 6.6).

## Table 9. RQ4: freezes matched to dated public lists, as a range

Plan RQ4, 5.2 (P6). Source: reports/p6_freeze_types.json, types.list_range.

| Wallets | Count | Lower bound | Upper bound |
|---|---|---|---|
| Ever frozen | 9,372 | 707 (7.5%) | 993 (10.6%) |
| Still frozen | 7,104 | 706 (9.9%) | 991 (13.9%) |

Lower: on a list with a usable date no later than two days after the freeze. Upper: on any of the four lists (OFAC, UK, EU, NBCTF).

Figure: `reports/figures/rq4_range.png`.

## Table 10. D2: learn on one freeze origin, test on another (Test months)

Plan 5.2, steps 2 and 3 (P6). Source: reports/p6_freeze_types.json, grid_test.origin.

Not run yet: it waits for the analysis lock (plan 6.6).

## Table 11. D3: the cost to push a comparison wallet over the line (Test months)

Plan 5.3 (P7). Source: reports/p7_cost_to_frame.json, cost_to_frame_test.

Not run yet: it waits for the analysis lock (plan 6.6).

## Table 12. RQ3: red flags in later-frozen wallets and in Set B (Test months)

Plan RQ3, 3.4 (P8). Source: reports/p8_networks.json, test.red_flags and test.network.campaign_test.

Not run yet: it waits for the analysis lock (plan 6.6).

## Table 13. RQ5: where USDT sent out before the vote appears to go (Test months)

Plan RQ5, 2.1 (P8). Source: reports/p8_offramp.json, test.

Not run yet: it needs list F (plan 2.1), and the Test months wait for the analysis lock (6.6).

## Table 14. The live lists so far

Plan 6.9 (P12). Source: trial/summary.json.

No live list yet: lists begin at the analysis lock, one a day to 14 December (6.9).
