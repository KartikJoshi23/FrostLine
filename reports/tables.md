# FrostLine: report tables

Built by `uv run python -m frostline.qa.pack` from the reports below; every number is read from them, never typed in. A table whose report does not exist yet says so.

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

Reports read:

- `reports/p2_benchmark.json`: SHA-256 `1c731e051d7e50c7`
- `reports/p5_tune.json`: SHA-256 `0de93e0db12fdab3`
- `reports/p5_test.json`: SHA-256 `a95cd06952fc4605`
- `reports/p5_screen_test.json`: SHA-256 `d3b0a5df9c946760`
- `reports/p5_waterfall.json`: SHA-256 `800dff5113f3e275`
- `reports/p6_freeze_types.json`: SHA-256 `090a88cd32a7f247`
- `reports/p7_cost_to_frame.json`: SHA-256 `acca0c9c7057861d`
- `reports/p8_networks.json`: SHA-256 `d573b5b7741ce175`
- `reports/p8_offramp.json`: SHA-256 `047657795c884926`
- `reports/p5_heldout.json`: SHA-256 `539573dc8231dec0`
- `trial/summary.json`: not written yet
- `docs/analysis-lock.md`: SHA-256 `e945710fecdce3ab`
- `trial/2026-12-11/root.json`: SHA-256 `cc3cc0361612ec81`
- `trial/2026-12-11/seal.json`: not written yet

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

| Step | AUROC, steps taken in turn | AUROC, this step alone |
|---|---|---|
| 2. The anchor: the authors' features and cut, on our own pull | 0.9471 | – |
| 3. Cut at the public vote (S minus 1 hour) | 0.9459 | 0.9459 |
| 4. Our cleaning instead of the dust rule | 0.9468 | 0.9456 |
| 5a. Comparison wallets from Set A | 0.9602 | 0.9597 |
| 5b. Comparison wallets from Set B | 0.8822 | 0.8796 |
| 6. Each batch's learning weight capped | 0.8829 | 0.9510 |
| 7a. Seven days before the vote | 0.8712 | – |
| 7b. Thirty days before the vote | 0.8906 | – |

Steps 1 and 2 on the authors' data are in Table 1. Each step is also taken alone on the anchor, because order matters (6.1).

Figure: `reports/figures/waterfall.png`.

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

| Check | What was measured | Passed |
|---|---|---|
| 1. Real | AUROC against Set B at 7 days 0.851 (0.832 to 0.869); strongest single number 0.753 (0.726 to 0.778); difference 0.098 (0.086 to 0.111); p from shuffling labels by batch 0.0010 | yes |
| 2. Better | early catches 17 against 0 for the checklist, difference 17.0 (8.0 to 28.0); early catches 17 against 14 for the strongest single number, difference 3.0 (-13.0 to 19.0) | no |
| 3. Useful | net benefit at the 4% yield line -0.00000 (-0.00000 to -0.00000) | no |
| 4. Strong | not held: without released wallets, without listed wallets, without the largest batches, without balance features, clean version, three of four Test quarters; 0 of 4 Test quarters | no |
| Verdict | It is real, but no better than a checklist. |  |

All four checks are made at 7 days before the vote, as fixed before testing.

## Table 5. How early: AUROC against Set B at the eight moments

Plan RQ2, 6.3 (P5). Source: reports/p5_test.json, check_1_real_by_moment and rq2_checklist_by_moment.

| Before the vote | Our model | Strongest single number | Checklist |
|---|---|---|---|
| 90 days | 0.849 (0.828 to 0.869) | 0.740 (0.707 to 0.773) | 0.502 (0.462 to 0.541) |
| 60 days | 0.834 (0.811 to 0.854) | 0.738 (0.708 to 0.769) | 0.501 (0.469 to 0.536) |
| 30 days | 0.845 (0.824 to 0.867) | 0.745 (0.715 to 0.775) | 0.504 (0.469 to 0.538) |
| 14 days | 0.846 (0.829 to 0.865) | 0.750 (0.725 to 0.776) | 0.507 (0.479 to 0.536) |
| 7 days | 0.851 (0.832 to 0.869) | 0.753 (0.726 to 0.778) | 0.510 (0.481 to 0.538) |
| 3 days | 0.852 (0.834 to 0.870) | 0.758 (0.731 to 0.782) | 0.510 (0.483 to 0.539) |
| 1 day | 0.872 (0.853 to 0.889) | 0.782 (0.756 to 0.807) | 0.515 (0.484 to 0.545) |
| 1 hour | 0.876 (0.857 to 0.891) | 0.789 (0.763 to 0.811) | 0.512 (0.482 to 0.544) |

AUROC with 95% intervals from resampling freeze batches; all three on the same matched sets of later-frozen wallets and their Set B wallets.

Figure: `reports/figures/lead_times.png`.

## Table 6. The honest count: right, early and wrong per 1,000 warnings

Plan RQ2, 6.2, 6.7 (P5); scene 5. Source: reports/p5_test.json, honest_count.

| Line set for | Line | Warnings a month on Test | Right | Early | Wrong |
|---|---|---|---|---|---|
| 100 a month | 0.9846 | 1 | 666.7 (333.3 to 1,000.0) | 111.1 (0.0 to 333.3) | 333.3 (0.0 to 666.7) |
| 500 a month | 0.9619 | 1,029 | 4.6 (2.6 to 8.9) | 1.7 (0.7 to 3.5) | 995.4 (991.1 to 997.4) |
| 1,000 a month | 0.9585 | 1,271 | 4.4 (2.5 to 8.3) | 1.5 (0.6 to 3.3) | 995.6 (991.7 to 997.5) |

Early: right, with the public vote at least 7 days after the warning. Precision measured this way is a lower bound: some wallets not frozen at the time may be frozen later.

Figure: `reports/figures/honest_count.png`.

## Table 7. The calendar replay of the Test months

Plan RQ2 (P5). Source: reports/p5_test.json, test_replay; reports/p5_screen_test.json, screen.

| What | Count |
|---|---|
| Public votes in the Test months | 3,680 |
| Caught: warned in the 30 days before the vote | 50 |
| Caught early: warned at least 7 days before | 17 |
| Missed, though scored | 2,462 |
| Missed, set aside (not enough history to score) | 342 |
| Missed, not active | 826 |
| Median lead time, days | 3.7 |
| Warnings a month at the line, network-wide | 1,271 |
| Warnings the live screen (usdt_7d) would keep | 12 of 135; right: 5 of 51 |

The live screen keeps, each day, the 3,000 wallets that moved the most USDT in the last 7 days, network-wide (lock, section 6); only those are read and scored. Its row counts the replay's warnings, and the right ones, that it would have kept. A wallet is warned again only after 30 days, so each right warning is a different later-frozen wallet. A warning counts as right when the wallet's public vote came within the 30 days after it, even after the last Test day, as in the lock's Tune figure; so the right ones can outnumber the votes caught above.

## Table 8. RQ1: the 10 largest differences from Set B at 7 days

Plan RQ1 (P5). Source: reports/p5_test.json, rq1_against_set_b.

| Feature | Standardised difference | q | Passes 5% false-discovery control |
|---|---|---|---|
| new_share_30d | 0.396 (0.307 to 0.496) | 0.0014 | yes |
| new_share_90d | 0.369 (0.267 to 0.478) | 0.0014 | yes |
| new_share_7d | 0.341 (0.261 to 0.425) | 0.0014 | yes |
| max_usdt_7d | 0.311 (0.251 to 0.383) | 0.0014 | yes |
| senders_180d | 0.305 (0.236 to 0.394) | 0.0014 | yes |
| round_share_180d | 0.297 (0.225 to 0.370) | 0.0014 | yes |
| senders_90d | 0.294 (0.225 to 0.377) | 0.0014 | yes |
| round_share_90d | 0.293 (0.224 to 0.362) | 0.0014 | yes |
| dwell_median_hours_180d | 0.280 (0.193 to 0.360) | 0.0014 | yes |
| counterparties_180d | 0.280 (0.199 to 0.366) | 0.0014 | yes |

## Table 9. RQ4: freezes by type, and matched to dated public lists, as a range

Plan RQ4, 5.2, step 1 (P6). Source: reports/p6_freeze_types.json, types.list_range and types.composition.

| Wallets | Count | Lower bound | Upper bound |
|---|---|---|---|
| Ever frozen | 9,372 | 707 (7.5%) | 993 (10.6%) |
| Still frozen | 7,104 | 706 (9.9%) | 991 (13.9%) |

Lower: on a list with a usable date no later than two days after the freeze. Upper: on any of the four lists (OFAC, UK, EU, NBCTF).

Every wallet ever frozen (9,372), by origin and by outcome:

| Type | Wallets | Share |
|---|---|---|
| origin: OFAC | 352 | 3.8% |
| origin: other list | 641 | 6.8% |
| origin: none of the four lists | 8,379 | 89.4% |
| outcome: destroyed | 1,264 | 13.5% |
| outcome: released | 1,004 | 10.7% |
| outcome: still frozen | 7,104 | 75.8% |

A wallet both released and destroyed counts as destroyed (2 wallets). 447 wallets were released in the mass release of 14 May 2026.

The OFAC wallets: the freeze against the listing date:

| Freeze against the OFAC listing date | Wallets |
|---|---|
| within two days | 300 |
| frozen more than a week before listing | 46 |
| no date | 4 |
| 2023 date, unreliable | 2 |

Freezes by quarter, each wallet in the quarter of its earliest freeze, beside the regime changes (5.2, step 1):

| Quarter | Freezes | OFAC | other list | none of the four lists | destroyed | released | still frozen | Regime change |
|---|---|---|---|---|---|---|---|---|
| 2020Q2 | 1 | 0 | 0 | 1 | 1 | 0 | 0 |  |
| 2020Q3 | 6 | 0 | 0 | 6 | 6 | 0 | 0 |  |
| 2020Q4 | 6 | 0 | 0 | 6 | 4 | 0 | 2 |  |
| 2021Q1 | 8 | 0 | 0 | 8 | 6 | 0 | 2 |  |
| 2021Q2 | 7 | 0 | 0 | 7 | 3 | 4 | 0 |  |
| 2021Q3 | 1 | 0 | 0 | 1 | 1 | 0 | 0 |  |
| 2021Q4 | 5 | 0 | 0 | 5 | 4 | 0 | 1 |  |
| 2022Q1 | 17 | 0 | 0 | 17 | 12 | 2 | 3 |  |
| 2022Q2 | 12 | 0 | 0 | 12 | 8 | 1 | 3 |  |
| 2022Q3 | 25 | 0 | 0 | 25 | 5 | 0 | 20 |  |
| 2022Q4 | 257 | 0 | 0 | 257 | 205 | 10 | 42 |  |
| 2023Q1 | 46 | 0 | 0 | 46 | 11 | 9 | 26 |  |
| 2023Q2 | 34 | 1 | 4 | 29 | 2 | 1 | 31 |  |
| 2023Q3 | 51 | 0 | 12 | 39 | 10 | 1 | 40 |  |
| 2023Q4 | 140 | 7 | 6 | 127 | 17 | 60 | 63 | OFAC auto-freezing begins |
| 2024Q1 | 169 | 5 | 76 | 88 | 35 | 14 | 120 |  |
| 2024Q2 | 286 | 2 | 0 | 284 | 87 | 17 | 182 |  |
| 2024Q3 | 276 | 2 | 0 | 274 | 26 | 16 | 234 |  |
| 2024Q4 | 492 | 9 | 11 | 472 | 90 | 36 | 366 |  |
| 2025Q1 | 572 | 1 | 61 | 510 | 158 | 46 | 368 |  |
| 2025Q2 | 768 | 36 | 95 | 637 | 116 | 42 | 610 |  |
| 2025Q3 | 1,593 | 21 | 193 | 1,379 | 127 | 56 | 1,410 | the 12 July 2025 batch |
| 2025Q4 | 573 | 33 | 61 | 479 | 167 | 46 | 360 |  |
| 2026Q1 | 1,100 | 12 | 28 | 1,060 | 92 | 445 | 563 | the March–April 2026 wave and its release |
| 2026Q2 | 1,002 | 4 | 40 | 958 | 70 | 161 | 771 | the March–April 2026 wave and its release |
| 2026Q3 | 1,207 | 209 | 9 | 989 | 1 | 27 | 1,179 | the reported end of T3 |
| 2026Q4 | 718 | 10 | 45 | 663 | 0 | 10 | 708 |  |

The regime changes and their sources are in plan 5.2, step 1.

Figure: `reports/figures/rq4_range.png`.

## Table 10. D2: learn on one freeze type, test on another; the court-label test (Test months)

Plan 5.2, steps 2 to 4 (P6). Source: reports/p6_freeze_types.json, grid_test and court_test.

| Learn on an origin, then test on | OFAC | none of the four lists | other list | all |
|---|---|---|---|---|
| OFAC (44 wallets) | 0.846 | 0.921 | 0.895 | 0.918 |
| none of the four lists (1,827 wallets) | 0.902 | 0.971 | 0.977 | 0.969 |
| other list (137 wallets) | 0.854 | 0.922 | 0.955 | 0.920 |
| all (2,008 wallets) | 0.904 | 0.971 | 0.980 | 0.970 |

Each AUROC is at 7 days before the vote: the later-frozen wallets of a type against Set A, the population sample, weighted to the network's real mix. Set B is not used here.

Learn on one outcome, then test on another:

| Learn on an outcome, then test on | destroyed | released | still frozen | all |
|---|---|---|---|---|
| destroyed (409 wallets) | 0.978 | 0.958 | 0.967 | 0.966 |
| released (167 wallets) | 0.965 | 0.930 | 0.955 | 0.951 |
| still frozen (1,432 wallets) | 0.978 | 0.961 | 0.968 | 0.967 |
| all (2,008 wallets) | 0.979 | 0.963 | 0.970 | 0.970 |

Leave one out: each type is left out of learning, and the model is tested on it and on all types:

| Type left out | Later-frozen wallets learned on without it | AUROC on it: learned without it | AUROC on it: learned on all | AUROC on all: learned without it | AUROC on all: learned on all |
|---|---|---|---|---|---|
| origin: OFAC | 1,964 | 0.900 | 0.904 | 0.969 | 0.970 |
| origin: none of the four lists | 181 | 0.925 | 0.971 | 0.924 | 0.970 |
| origin: other list | 1,871 | 0.978 | 0.980 | 0.969 | 0.970 |
| outcome: destroyed | 1,599 | 0.978 | 0.979 | 0.968 | 0.970 |
| outcome: released | 1,841 | 0.964 | 0.963 | 0.969 | 0.970 |
| outcome: still frozen | 576 | 0.967 | 0.970 | 0.966 | 0.970 |

The court-label test (plan 5.2, step 4), Test months:

| Court-label test | Value |
|---|---|
| Wallets named in the Taiwanese court labels | 640 |
| With a real transfer in the main pull | 317 |
| Active on or after 1 July 2024 | 201 |
| First seen on or after 1 July 2024 | 129 |
| Surviving cleaning and matching in the Test months | 3 |
| Wallet-months scored | 3 |
| Matched comparison rows | 3 |
| AUROC | not reported: no claim |

3 surviving wallets are fewer than the 150 the plan asks, so the test is a description with no claim, and its AUROC is not reported.

Figure: `reports/figures/type_grid.png`.

## Table 11. D3: the cost to push a comparison wallet over the line (Test months)

Plan 5.3 (P7). Source: reports/p7_cost_to_frame.json, cost_to_frame_test.

| Version | Pushed over, fees only | Pushed over, 10 USDT | Pushed over, 100 USDT | Pushed over, 1,000 USDT | Pushed over, 10,000 USDT | Median cost | Recall at its line |
|---|---|---|---|---|---|---|---|
| Full | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | not reached with 10,000 USDT | 0.8% |
| Clean | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | not reached with 10,000 USDT | 0.9% |
| Owner-only | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | not reached with 10,000 USDT | 0.0% |

Clean: at 100 USDT no comparison wallet is pushed over its line or over Full's, so there is nothing to cut. Its recall at its line is 0.9%, 0.1 points above Full's 0.8%.

Owner-only: at 100 USDT no comparison wallet is pushed over its line or over Full's, so there is nothing to cut. Its recall at its line is 0.0%, 0.8 points below Full's 0.8%.

Plan 5.3's test of success, a cut of at least half at 100 USDT, is not reached: Full pushes no comparison wallet over at 100 USDT, so there is no share to cut, and the versions are compared by how far planted payments move their scores (lock, section 13). Scene 7's meter: with 8 planted payments of 10 USDT each, the median score of the comparison wallets drawn goes from 0.0006 to 0.0013 in Full (its line 0.9585), stays at 0.0006 in Clean (its line 0.9546) and stays at 0.0021 in Owner-only (its line 0.9726).

Simulated offline on a copy of the data, by any family of planted payments: nothing is sent on-chain, no method is published, and simulated records never enter learning.

Figure: `reports/figures/cost_to_frame.png`.

## Table 12. RQ3: red flags in later-frozen wallets and in Set B (Test months)

Plan RQ3, 3.4 (P8). Source: reports/p8_networks.json, test.red_flags and test.network.campaign_test.

| Red flag | FATF Annex A | Later-frozen | Set B | Odds ratio |
|---|---|---|---|---|
| per_day_7d (high) | T2, T15 | 47.5% | 22.4% | 3.13 (2.51 to 3.93) |
| max_per_hour_7d (high) | T2, T15 | 37.3% | 15.4% | 3.27 (2.57 to 4.15) |
| dwell_median_hours_7d (low) | T4 | 1.3% | 4.5% | 0.28 (0.15 to 0.57) |
| pass_through_7d (near_one) | T4 | 21.5% | 35.5% | 0.50 (0.39 to 0.65) |
| counterparties_30d (high) | T2, T3 | 57.5% | 24.2% | 4.24 (3.43 to 5.17) |
| new_share_30d (high) | T2, T3 | 0.0% | 0.0% | – |
| activation_ratio (high) | T16 | 13.3% | 10.2% | 1.34 (0.96 to 1.97) |
| Two or more transfers with a bridge in the 7 days before t, after 30 days without any transfer, in a wallet active before (list F) | A2 | 0.0% | 0.0% | – |
| A transfer with a bridge in the 30 days before t (list F) | A8 | 0.0% | 0.0% | – |
| Two or more transfers with a bridge in the 7 days before t (list F) | A9 | 0.0% | 0.0% | – |
| Transfers with both a bridge and a swap contract in the 30 days before t (list F) | A10 | 0.0% | 0.0% | – |

A3 (Transfers both to and from a labelled exchange in the 30 days before t): not testable, list F names no exchange.

Service labels from list F (5 bridge, 10 swap): a flag counts a wallet's transfers with labelled contracts, either way, so a service reached through others is missed.

Freeze batches against network communities: adjusted Rand index 0.121, p 0.001 against shuffled batches (611 communities, 751 batches).

Figure: `reports/figures/red_flags.png`.

## Table 13. RQ5: where USDT sent out before the vote appears to go (Test months)

Plan RQ5, 2.1 (P8). Source: reports/p8_offramp.json, test.

| Wallets | Counted | USDT | Lower, by value | Upper, by value | Unlabelled, by value | Lower, by wallet | Upper, by wallet |
|---|---|---|---|---|---|---|---|
| All | 3,065 | 39,371,602,761 | 0.2% | 25.0% | 75.0% | 4.0% | 82.3% |
| The ten largest | 10 | 9,617,023,562 | 0.0% | 43.4% | 56.6% | 0.0% | 90.0% |
| The rest | 3,055 | 29,754,579,199 | 0.2% | 19.1% | 80.9% | 4.1% | 82.2% |

Lower: appears to reach a service labelled as an exchange in list F, directly or through a deposit-like wallet. Upper: adds deposit-like wallets whose onward destination is not named. It cannot say: country, owner, payout, or whether a deposit was paid out.

Figure: `reports/figures/offramp.png`.

## Table 14. The live lists so far

Plan 6.9 (P12). Source: trial/YYYY-MM-DD/root.json and seal.json, and trial/summary.json, lists and votes.

| Day | List | Root | Bitcoin block | Wallets | Days of 30 | Hits so far | Early hits so far |
|---|---|---|---|---|---|---|---|
| 2026-12-05 | No list | – | – | – | – | – | – |
| 2026-12-06 | No list | – | – | – | – | – | – |
| 2026-12-07 | No list | – | – | – | – | – | – |
| 2026-12-08 | No list | – | – | – | – | – | – |
| 2026-12-09 | No list | – | – | – | – | – | – |
| 2026-12-10 | No list | – | – | – | – | – | – |
| 2026-12-11 | Published | `00c6e4c24f06e0e9…` | pending | 18 | – | – | – |

A day without a published root is a day without a list, never filled in later (6.9). A day is shown once it is over and the hour in which its root would be pushed has passed.

Root: its leading 16 hexadecimal characters; the full root is in trial/YYYY-MM-DD/root.json, and the Bitcoin block that sets the list's seal time in seal.json, pending until it is fetched.

Not judged yet: `uv run python -m frostline.trial judge --approved` writes the hits to trial/summary.json.

With the Test verdict "It is real, but no better than a checklist.", the lists are shown as a demonstration of the method, not a trial (6.9).

## Table 15. The held-out check: the days nobody had looked at

Plan 6.9; lock, section 11 (P5). Source: reports/p5_heldout.json, days, census, kept_model, replay, honest_count, open_warnings, at_or_above_line_7d_before_vote and screen.

| What | Value |
|---|---|
| Held-out days | 2026-11-01 to 2026-12-04 (34 days) |
| Kept model and line | lightgbm on with_balance, line 0.9585 |
| Census date (the registry copy the check judges with) | 2026-12-09 12:33 UTC |
| Registry wallets at the census (voted on or frozen) | 9,638 |
| Of them outside the seed list fixed before the main pull | 222 |
| Warnings per 30 days at the line, network-wide | 2,651 |
| Warnings judged: their 30 days ended inside the held-out days | 4 |
| Right per 1,000 judged warnings | 0.6 (0.0 to 5.0) |
| Early per 1,000 judged warnings | 0.6 (0.0 to 5.0) |
| Wrong per 1,000 judged warnings | 999.4 (995.0 to 1,000.0) |
| Public votes judged | 61 |
| Caught: warned in the 30 days before the vote | 2 |
| Caught early: warned at least 7 days before | 2 |
| Missed, though scored | 46 |
| Missed, set aside (not enough history to score) | 2 |
| Missed, not active | 11 |
| Median lead time, days | 16.6 |
| Warnings still open at the census date, network-wide | 1,204 |
| Of them right so far | 4 |
| Of them pending | 1,200 |
| Votes whose daily run 7 days before fell on a held-out day | 403 |
| Of them scored on that run | 198 |
| Of them at or above the line on that run | 2 |
| Warnings the live screen (usdt_7d) would keep | 1 of 10; right: 1 of 5 |

Right: a public vote within 30 days after the warning; early: right, with the vote at least 7 days after. Per 1,000 judged warnings by weight, with 95% intervals from resampling freeze batches. Network-wide counts weigh each wallet of the hash sample by the wallets it stands for. Warnings whose 30 days had not ended by the census date are right so far or pending, never wrong (6.9).

The held-out check scores the days from 1 November 2026 to the day before the analysis lock once, after the lock, with the locked model and line, in the daily rhythm of the Test replay. A freeze is the issuer's decision, not a finding of crime. The counts are small and their intervals wide; warnings whose 30 days had not ended by the census date are shown as right so far or pending, never as wrong.
