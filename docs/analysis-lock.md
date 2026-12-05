# FrostLine: analysis lock

## 0. How this draft becomes the lock (plan 6.6)

1. Kartik settles every open item (done on 3 December 2026). On the lock day the fingerprints of section 2 are checked again, the ones left for that day are filled in and the draft banner is removed (done on 5 December 2026); then section 14 is filled in.
2. The file is committed to `main`. After that it is never edited: one changed byte changes its SHA-256 and shuts the Test step again.
3. ⛔ With Kartik's approval at that moment, its SHA-256 is written in `progress.md`, section 8. This opens the Test features and `p5 test`.
4. ⛔ Its SHA-256 is stamped with OpenTimestamps (`frostline.trial.stamp.stamp_file`); the `.ots` proof is committed at once, and again when Bitcoin confirms it.
5. Then the nine model files are checked against section 2, and only then run `uv run python -m frostline.models.p5 test`, waterfall steps 3 to 7, and the held-out pull (about 21 GB, inside BigQuery's free tier).

Section 14 and steps 2 to 4 are one command, which Kartik types on the master laptop: `uv run python -m frostline.qa.lockcheck record --names "..." --approved`. It refuses unless every fingerprint of section 2 is the same, and it never prints the full SHA-256.

Lock date 5 December 2026 (Kartik, 3 December), latest 6 December (`config/settings.toml`, `[trial]`).

## 1. What this lock fixes

From the moment its SHA-256 is recorded, everything below is fixed: the ten rules, the features, the models, the kept model and its warning line, the live screen, the measures, the four checks, the six verdicts, and the rules of the held-out check and the live lists. The Test months (1 January to 31 October 2026) are then scored once. Any later change is listed as exploratory (section 13).

## 2. Fingerprints

Values of the lock day, 5 December 2026, taken again from the files on the master laptop with `uv run python -m frostline.qa.lockcheck`.

| What | SHA-256 or version |
|---|---|
| Code | Commit `3b4fc46101e1d78e26023fd57e52e0735df0809d`, the commit of `main` the Test step runs on (5 December 2026). The P5 Tune run was commit `4f7fbf785f1b167cb710bc30f275944c0a18910a`; the code added since then (P6 to P13, the dashboard, the daily list, GraphSAGE, P5's 100 and 500 lines, scenes 4 and 5's numbers and the model-file check) changes none of P5's features, models or kept line |
| `config/settings.toml` | `9cef5c043d7352ec4d6d7b0094dd24652bbd283256ef4d22de1ebfa12edfdb7e`, after `lock_target` became 5 December on 3 December (before, `8e2cd722…`) |
| `reports/p5_tune.json` | `0de93e0db12fdab3343d719de46afbc05833201f9f327e1082d89a260a3b9f7d`, the file as git stores it (Unix line endings), after `p5 lines` added the 100 and 500 lines on 3 December. The value here before, `64104f01…`, was of a copy with Windows line endings; the file in git was `1bea6932…` |
| `reports/p5_graphsage.json`, GraphSAGE on Tune, 3 December: tested and dropped | `8e1cb367e44b6133735fabd494b27101c593f8535c09f74fcac1b0b8304c3949` |
| `reports/p6_freeze_types.json`, P6 on Learn and Tune, 3 December | `f0a1fdf8fe4611ad3f8541a104118208485120374f357272dd86de503ff91f42` |
| `reports/p7_cost_to_frame.json`, P7 on Learn and Tune, with scene 7's meter, 3 December | `af14eb25ef215ccfa67b31b0e32bde92b6291c996d3964ed2b3be397d4086ada` |
| `reports/p8_networks.json`, P8 on Learn and Tune; its red flags from list F, 5 December | `17c0836b3ec4406282fdebb0852c067ca7066bde6198b063ce46c119fbd10ba2` |
| `reports/p8_clusters.json`, P8's clusters on Learn and Tune, 3 December | `8413c0a3b6949df190a81c9784574c44e7ddc2c4514d393b1224d85414eea8af` |
| `reports/p8_offramp.json`, RQ5's off-ramp range on Learn and Tune, 5 December | `5cf10603c25e9058b95cacd241a3b62e883f955da52521e67c97d38866477672` |
| `data/raw/list_f.csv`, list F: 15 TRON contracts (10 swap, 5 bridge), rebuilt on 5 December from the pages `data/raw/SOURCES.md` names; never committed | `0169d211489ff9eda8eddcb0d556e0d432e3aa215fb147c4c5f5ccfe0cf965ff` |
| Seed list, fixed 26 November 2026 | `546809ec7d1a54b994a4901b33bac4ceb32d15a688e1c0b2e8c00220ddb57f7c` |

**Data** (`data/interim/`, as in `data/MANIFEST.csv`; never committed):

| File | SHA-256 |
|---|---|
| `transfers/transfers.parquet` (cleaned transfers) | `6c87aa5eab723e9aeaba814451cbc1034a07d4098d374f1f24b8a5adf6ae5e0b` |
| `registry/wallets.parquet` | `73c18cc83be25da5563b64cca437c4ffe5b0801ca040107d85ef0b441722120a` |
| `features/observations.parquet` | `eee7429d82b7717b32afae4ee342bccd87df8fad82edc4306ac9bafe06f865b9` |
| `features/set_b.parquet` | `2794d21bca7ef072a2f8132db58b7f5d6fe4c04a83ef512a1a717bc0e41a6e53` |
| `features/features-learn.parquet` | `af4b678da3a01c61c3a4c7be64bb419fa4b577a812c5deac7f8ee09b3ca28ac0` |
| `features/features-tune.parquet` | `63d0fdaf4c50069cc8870ca640a82c7c9bb802a6223434091a4530b77500132e` |
| `features/features-test.parquet` (built by P4, never read before the lock) | `256561aa33587ffc1937de14c245105bb44517921190798adc3bee4185325d3a` |

**Model files** (`data/final/models/` on the master laptop; never committed; a reviewer can check them there). The Test step loads these nine:

| File | SHA-256 |
|---|---|
| `lightgbm-with_balance.joblib` (**the kept model**) | `00977f50d00b8fb22928ae3f9af5881ce5b382fef1301a9205a6b74eaf1f002d` |
| `checklist-with_balance.joblib` | `20d21888a52e9360f12e5e19bec72bd47b388a4bbc047437ad61fe427c309e53` |
| `single_number-with_balance.joblib` | `e423112ddcb236da7bdc3a7c207323754a2de83e925cd5961f2b125c02a736cf` |
| `lightgbm-without_balance_near.joblib` | `0be6d9485ea8ecb076fa08db11645cdbc8eea8a159bccc66cf22502c508ab296` |
| `checklist-without_balance_near.joblib` | `8ee3282087dcb718b0d0fa8232d3b2fab522f890039539119a6908774879a8b6` |
| `single_number-without_balance_near.joblib` | `a4a60ee1e7e2daf922c5added121fbe533cee497a3d10b91bd4be18e8ceaa530` |
| `lightgbm-without_balance_early.joblib` | `32e74ab59310c46fb0dcb9fe05d42bf5b7c1b5943ec91cb1a219b377b31114bb` |
| `checklist-without_balance_early.joblib` | `d0e91f4655df74834655db09947885837ac8cc7676d8ea1b07d9e18d35771b44` |
| `single_number-without_balance_early.joblib` | `94c557120c1f705af57f1c3381b48af717bfc1158792acc2ef1885b3a74ed378` |

The Clean-version models of check 4 are fitted from the Learn months (Clean version) with the locked settings when the Test step runs.

## 3. The ten rules

The rules of the explainer page (Part 3), with the values that the code uses.

| # | Rule | Locked value | Set in |
|---|---|---|---|
| 1 | Which wallets count | First freeze only. A wallet with fewer than 3 real payments since 1 January 2024, or none in the 30 days before t, is set aside as "not enough history". These wallets are counted openly, and a set-aside frozen wallet is a miss in the main results. Very busy wallets (over 1,000 distinct counterparties in 90 days, or over 5,000 transfers in 30 days, at t) are left out of both groups | Plan 2.2, 2.3, 2.5; `[rules]` |
| 2 | Which day we stand on | S is the start of the earliest public vote to freeze the wallet, executed or not. The eight moments are S minus 1 hour, and 1, 3, 7, 14, 30, 60 and 90 days before S. Nothing at or after S minus 1 hour is used, and nothing older than 180 days before t | 2.2, 2.6, 3.1; `[moments]` |
| 3 | What counts as junk | Zero-value transfers are removed everywhere and counted apart. Inflows of up to 10 USDT are removed in the Clean version (kept in the Full version) when their sender, by t, has never sent more than 10 and has not been paid by the wallet | 2.4; `junk_usdt` |
| 4 | Which clues we use | The 87 features of section 4 | 3.1, 3.2; `features/columns.py` |
| 5 | Whom we compare with | Set A: about 20 wallets per frozen wallet and moment, drawn from the 1-in-200 hash sample, active in the 30 days before t and not voted on by t, with weights for the network's real mix. Set B: about 5 per frozen wallet, taken from Set A and matched on coarse bands | 2.3, 2.5; `hash_rate`, `set_a_per_frozen`, `set_b_per_frozen` |
| 6 | Which months teach and test | Learn: 1 July 2024 to 30 September 2025. Tune: 1 October to 31 December 2025. Test: 1 January to 31 October 2026. Held out: from 1 November 2026. Batches (votes 10 minutes apart or less) are never split, and a batch's learning weight is capped at that of 25 wallets | 2.7; `[splits]`, `batch_gap_minutes`, `batch_weight_cap` |
| 7 | Which models we try | Random and activity-only floors, the best single number, the red-flag checklist, logistic regression, LightGBM and a small neural network. The kept model is the one with the most right warnings on the Tune months at 1,000 warnings a month: LightGBM (section 5) | 3.3 |
| 8 | Where the warning line is | Set on the Tune months to give about 1,000 new warnings a month network-wide, scoring every day at 00:00 UTC and listing a wallet again only after 30 days. For the kept model the line is a score of 0.9584987427279826 (816 a month on Tune). Results are also shown at 100 and 500 warnings a month, with lines set the same way (`p5 lines`, 3 December): 0.9846443085727514 (about 1 a month on Tune) and 0.9618719508610594 (413 a month). Each sampled comparison wallet stands for 600 wallets (1 in 200, one part in three; plan 2.7), so over the three Tune months each one warned adds 200 warnings a month, while a registry wallet adds one. The workload therefore moves in steps of 200, and no line gives between 1.3 and 201 a month. The 100 line gives 4 warnings, all to registry wallets; the 500 and 1,000 lines include 2 and 4 warnings to comparison wallets. **Decided 3 December (Kartik):** the 100 workload is kept as the plan says, and scene 5 says that 100 a month is finer than the replay can measure | 6.7; `[warnings]` |
| 9 | What counts as a pass | The four checks of section 8, made at seven days before the vote with early warnings. Check 3 uses a yield line of 4% (1 in 25) | 6.7; `yield_line` |
| 10 | What we may say at the end | One of the six verdicts of section 9 | 6.7 |

## 4. The features (rule 4)

- 87 features, computed at t from the non-zero USDT transfers in the 180 days before t, over windows of 7, 30, 90 and 180 days, in two versions, Full and Clean (rule 3). Their exact definitions are the column texts in `src/frostline/features/columns.py`.
- By group: tempo 21, counterparties 19, size 16, local network 12, pass-through 8, dwell 4, round amounts 4, life cycle 3.
- Planted and lookalike counts are diagnostics for D3 only. They are never features.
- **The set without balance** (plan 3.2; decided 2 December 2026, pull request #5) leaves out:
  - net flow, in all windows;
  - pass-through over 180 days;
  - the inflow and outflow totals (`in_usdt`, `out_usdt`, all windows), which give net flow together.

  Pass-through over 7, 30 and 90 days stays only at moments of seven days or more. So this set has 71 features at moments under seven days before S, and 74 at seven days or more.
- All fourteen leakage checks (L1 to L14) passed on the rebuilt features on 2 December 2026.

## 5. Models and the kept model (rule 7)

Every model is fitted on the Learn months (Full version, with learning weights). The settings are tuned on the Tune months by AUPRC on the sample at seven days before the vote, over these grids (`zoo.GRID`):

| Model | Settings tried | Chosen (set with balance) | Tune AUPRC at 7 days |
|---|---|---|---|
| LightGBM | 15, 31 or 63 leaves | 15 leaves | 0.743 |
| Neural network (see 12, P5 choice 8) | weight decay 0.0001 or 0.001 | 0.0001 | 0.729 |
| Logistic regression | C 0.1, 1 or 10 | 0.1 | 0.684 |
| Best single number (the one feature with the highest weighted AUROC on Learn) | – | largest transfer in 180 days (`max_usdt_180d`) | 0.490 |
| Activity only (transfers per day over 30 days) | – | – | 0.264 |
| Checklist (see 12, P5 choice 7) | – | – | 0.179 |
| Random | – | – | 0.038 |

On the set without balance, LightGBM has 63 leaves near S and 15 at seven days or more; the other settings are as above.

GraphSAGE (plan 3.3, level 5) was built and tried on the Tune months on 3 December (`reports/p5_graphsage.json`). At seven days its AUPRC was 0.734 against LightGBM's 0.743; the change, -0.009, has a 95% interval from -0.037 to 0.018, whose lower bound is not above zero. So under its rule it is reported as tested and dropped, and the kept model stays LightGBM.

**Kept model: LightGBM on the set with balance, 15 leaves, Full version, one model for all eight moments.** In the calendar replay of the Tune days, its line gave 816 warnings a month. Results at that line:

- 12 right warnings and about 1,826 wrong. The wrong count is an estimate, because each sampled wallet stands for 600.
- 11 of the 363 Tune votes caught, 6 of them early.
- A median lead of 7.6 days.

The other models found fewer right warnings: the network 11, logistic regression 4 and the single number 2. The checklist, activity and random rankings found none.

Known before the lock: this is about 6.5 right warnings per 1,000, while check 3's yield line is 40 per 1,000.

## 6. The live screen (plan 6.9, step 1)

Each day, wallets active in the last 7 days are ranked by the USDT they moved in those 7 days (in plus out, `usdt_7d`). The top 3,000 network-wide are kept, counted with the hash-sample weights. Only these go on to the TronGrid history step (a budget of 13,000 calls a run, set from the rehearsals; section 11) and to scoring.

In the Tune replay, this screen would have passed 6 of the kept model's 52 replay warnings and 3 of its 15 right ones. The other three 7-day numbers did worse: the largest transfer kept 3 and 1, while the number of transfers and the number of counterparties kept none.

**Decided 3 December (Kartik):** this screen and its cap of 3,000 wallets a day are kept. A larger cap passes more of these warnings on Tune (6,000 a day: 11 of the 52, 4 of the 15 right; 10,000: 21 and 7), but at about two calls a wallet the history step would then need 12,000 or 20,000 of the 20,000 TronGrid calls a day that the live service shares (plan 7.2). The rehearsals measure the real number of calls (section 11).

**Measured 4 December:** about 4.7 calls a wallet, not two, and TronGrid refused our key after about 15,000 calls in one day. So one key can read about the 3,000 kept wallets a day, and no more; the cap stays at 3,000 (section 11).

Its losses on the Test months are reported after the lock (6.9).

## 7. Measures (plan 6.2 to 6.5)

- AUROC weighted to the network's real mix, and AUPRC on the sample.
- Recall at the 1-in-25 yield and at false-alarm rates of 0.01%, 0.1% and 1%.
- Precision at true prevalence (with sampling weights), and in the top 100, 500 and 1,000.
- Value reached, with the ten largest wallets shown apart.
- Calibration curve and Brier score.
- Set-aside wallets: recall is reported with them left out, and with them counted as misses.
- Every measure is given at all eight moments and in the calendar replay. A result that holds only at S minus 1 hour is reported as "near-freeze only".
- Intervals: bootstrap over freeze batches, 1,000 resamples, 95%; paired bootstrap for comparisons; repeated with network communities as the resampling unit (2.6). Results by wallet, by batch and by quarter.
- Repeats (6.5):
  - cleaning line at 1 and 100 USDT;
  - batch gap at 60 minutes;
  - very-busy limits halved and doubled;
  - without the 779-wallet batch, without the 14 May 2026 releases, and without the 25 March to 2 April wave;
  - three later Learn start dates, 1 October 2024, 1 January 2025 and 1 April 2025, each to 30 September 2025 (Kartik, 3 December; the plan does not name them);
  - half as many comparison wallets (explainer page, rule 5; plan 6.5 does not list it; kept by Kartik on 3 December).
- Key measures are repeated as if 0.1% and 1% of the comparison wallets were hidden cases (3.3).

## 8. The four checks (plan 6.7; `frostline.evaluate.checks`)

All four are made at seven days before the vote, with early warnings wherever warnings are counted.

| Check | Pass rule |
|---|---|
| 1. Real | Against Set B, the kept model's AUROC beats the best single number's. The lower 95% bound of the paired difference must be above zero, and p must be below 0.01 in a test that shuffles labels by batch (1,000 shuffles, within each matched set, the same way for every set of one batch) |
| 2. Better | At the kept model's own monthly workload on Test, it catches more later-frozen wallets early than the checklist and than the best single number. The lower bound of each paired difference must be above zero (resampling vote batches) |
| 3. Useful | Net benefit at a 4% threshold, at the network's real mix, is positive with its lower 95% bound above zero. It is also shown from 1% to 10% |
| 4. Strong | Checks 1 and 2 also hold without released wallets, without listed wallets, without batches of over 25 wallets, without balance features, on the Clean version, and in at least three of the four Test quarters |

## 9. The six verdicts (plan 6.7)

Read the table from the top. The first row that fits is the verdict.

| Result | Verdict |
|---|---|
| Check 1 fails at every lead time | No early warning found. |
| Check 1 passes only under seven days | It only works in the last seven days before the vote. |
| Check 1 passes at seven days, check 2 fails | It is real, but no better than a checklist. |
| Checks 1 and 2 pass, check 3 fails | It is real and better, but not useful at this scale. |
| Checks 1 to 3 pass, check 4 fails | It is promising, and we name the check that failed. |
| All four checks pass | Useful early warning. |

Two notes:

- The table does not cover one pattern: check 1 fails at seven days but passes further out. If that happens, it is reported as it is, not forced into a row.
- Precision measured this way is a lower bound.

## 10. Judging warnings (RQ2, agreed 25 November 2026)

- A warning is right if the public vote on that wallet starts within 30 days after it, and wrong otherwise.
- A vote is caught if the wallet was warned in the 30 days before it, and caught early if it was warned at least 7 days before. The lead time runs from the earliest warning in those 30 days.
- A vote that never leads to a freeze is listed apart.
- Freezes of wallets that were never warned are misses. Set-aside wallets are counted apart.
- In the replays, only warnings whose 30 days end inside the split, and votes whose 30 days before lie inside it, are judged (P5 choice 4).

## 11. The held-out check and the live lists (plan 6.9)

**Held-out check.** The days from 1 November 2026 to the day before the lock are pulled only after the lock (about 21 GB). They are scored once, in the same daily rhythm, with the locked model and line.

**Live lists.** One run a day on the master laptop, from the lock day to 14 December, with the data cut-off at 00:00 UTC:

1. Screen the active wallets (section 6).
2. Read 180 days of TronGrid history for each kept wallet.
3. Score:
   - set aside thin, silent and very busy wallets;
   - skip wallets that were on a list in the previous 30 days, and wallets already voted on;
   - keep the wallets above the line.
4. Seal the list.

Two rehearsal runs before the lock (Kartik, 3 December). Each runs the whole job (screen, TronGrid history, scoring, sealing) for one day in late December 2025, inside the Tune months, because the job refuses a later cut-off until the lock is recorded. They are marked as rehearsals and are never judged, and they measure how many TronGrid calls a run needs. Their screens stay inside BigQuery's free tier, so they run without a separate approval (`progress.md`, section 2, 4 December).

What they measured (4 and 5 December):

- Rehearsal 1 (cut-off 30 December 2025): 6,000 calls in 107 minutes read 1,132 of the 2,999 wallets to read (765 whole, 367 cut at 10 pages). The busiest come first: about 7.7 calls a wallet in the top 100, about 4.7 from rank 700 on.
- Rehearsal 2 (cut-off 31 December 2025): TronGrid refused our key after 9,001 more calls, about 15,000 that day ("Exceed the user daily usage"). TronGrid publishes no fixed daily limit. The history step then kept nothing; it now keeps what was read and counts the rest as not read.
- Rehearsal 2 again (5 December, 1,000 calls): every step ran. 1,000 calls read 137 wallets (60 whole, 77 cut at 10 pages), about 7.3 calls a wallet at the top of the screen; the list was sealed, stamped and published. The same run wrote rehearsal 1's seal time from its Bitcoin block, 33 minutes after its stamp.
- So a run reads with a budget of 13,000 calls (about four hours), which reaches about nine in ten of the wallets to read (our estimate from rehearsal 1). The quota guard stops at 15,000 calls a day, shared with the live service (plan 7.2). Wallets not read are set aside and counted.
- A live list is sealed only on its own date (UTC), so its history step starts no wallet after 23:30 UTC of that date: the list is then scored and sealed with what was read, and the wallets not read are set aside and counted. A run started after 23:30 UTC reads nothing, and that day stays without a list. To read its whole budget, a run starts by about 19:30 UTC (23:30 in Dubai).

**Sealing.**

- Each entry (wallet, list date, rank band) gets its own 32-byte random salt.
- The salted entries are the leaves of an RFC 6962 Merkle tree (SHA-256).
- Exactly one root a day, with the list size and the data cut-off, is pushed to `trial/YYYY-MM-DD/` within an hour and stamped with OpenTimestamps.
- A day without a root is never filled in later.
- The seal time is the time of the Bitcoin block that confirms the root. Only votes that start after it count for that list.

**Rank bands** (Kartik, 3 December; the plan does not define them): each entry carries the band of its rank on that day's list: 1-10, 11-25 or 26-plus (`frostline.trial.daily.rank_band`). A band is seen only when its entry is revealed.

**Reveals.** When a listed wallet is frozen, that one entry is revealed with its salt and its proof path. Entries of wallets that were not frozen are never revealed.

**Trial or demonstration.** The lists count as the live trial only if the verdict is "Useful early warning". Otherwise they are shown as a demonstration of the method, not a trial.

## 12. Method choices the plan does not fix

These choices were made during P4 and P5 (`progress.md`, section 10, 2 December 2026). Kartik kept every one on 3 December 2026, and this wording is part of the lock.

**P4: features and comparison sets**

1. One split per comparison wallet. The hash sample is cut into three fixed parts (bytes 4 to 7 of the same SHA-256), one each for Learn, Tune and Test.
2. Set A's draw. Each wallet has a fixed place on a ring (bytes 8 to 15). The draw starts at a hash of the frozen wallet and the moment, and takes the first 20 wallets of the pool at t. The weight is 200 × 3 × pool size ÷ wallets drawn.
3. Set B. It is drawn from Set A rows of the same split and matched on four things: days since the last real transfer, real transfers in the 180 days before t, USDT moved in those 180 days (all in coarse bands), and the first-seen month. The nearest in time comes first, at most 7 days apart, and each row is used once.
4. "Real" (non-zero and not planted at t) applies in every count. "So far" counts from 1 January 2024.
5. A status "output_guard" marks observations whose 180 days overlap a wallet-month that the pull returned only as a summary.
6. "Not warnable" means a later-frozen wallet with no real transfer before S minus 1 hour.
7. Planted transfers. "Never sent more than 10" means no single transfer over 10 USDT, judged on what the pull shows. For lookalikes, a real counterparty is one the wallet paid, or one that paid it more than 10 USDT.
8. A shared funder is a sender known by t to have paid a wallet whose freeze was public by t.
9. Transfer facts cover only transfers that touch a registry wallet. A daily total is known from its last transfer.

**P5: models, line, screen and checks**

1. One model for all eight moments. Full is the main version; Clean and the set without balance are check 4's variants. The replay uses the seven-days-or-more form of the set without balance.
2. Case-control training. Frozen rows weigh min(1, 25 ÷ batch size), and each Set A row weighs 1.
3. Settings are tuned on Tune by AUPRC on the sample at seven days, over the grids of section 5.
4. The replay judges only warnings and votes whose 30-day windows lie inside the split. The kept model has the most right warnings; a tie goes to the higher Tune AUPRC.
5. The screen uses one of four 7-day numbers and keeps the top 3,000 wallets a day network-wide. The number chosen is the one that loses the fewest right warnings (section 6).
6. Check 1 shuffles labels within matched sets, the same way for every set of one batch. Check 2 compares at the kept model's own workload on Test. Check 4's "largest batches" are those of over 25 wallets.
7. The checklist has seven rules, from the plan's mapping to FATF Annex A (3.1):
   - many transfers per day, and bursts, over 7 days (T2, T15);
   - short dwell, and pass-through near one, over 7 days (T4);
   - many counterparties, and a high share of new ones, over 30 days (T2, T3);
   - sudden activation (T16).

   A rule fires above the 90th percentile, or below the 10th, of the Learn comparison rows; "near one" means 0.9 to 1.1. The score is the number of rules that fire. Checked against Annex A of the FATF report (March 2026) on 4 December: its 40 indicators are numbered as the plan numbers them. T4 (a transit account) fits the dwell and pass-through rules well. The other rules fit in part: the indicators speak of large values, and no rule uses an amount; T2 and T3 each look at one direction (sending, receiving), while the rules count both; the rules cited for T15 measure activity only, not large transfers around a quiet spell; `activation_ratio` meets T16 and A2 in part. The seven rules are kept as planned (changing a baseline after seeing the Tune months could look like tuning it), and the report states these differences. The rule for a high share of new counterparties can never fire: on the Learn comparison rows its 90th percentile is 1.0, the most a share can be (42% of those rows are at 1.0), and a rule fires only above its cut-off (found by P8's red flags, 3 December). **Decided 3 December (Kartik):** the rule stays as planned, and every report of the checklist says that it never fires, so the checklist works on six rules. Changing it after seeing the Tune months could look like tuning the baseline.
8. The neural network has hidden layers of 64 and 32, dropout 0.1, and the Adam optimiser. It trains for 15 passes over the rows or at least 1,500 steps, and five seeds are averaged.
9. Waterfall steps 3 to 7 score the Zenodo split again from our own pull, after the lock.

## 13. After the lock

- This file is not edited after its SHA-256 is recorded. Any later change to what it fixes is listed in `progress.md` as exploratory, with its date and reason, and results that use the change are labelled exploratory.
- This lock fixes P5's analysis. P6 to P8 (RQ3 to RQ5, D2 and D3) were built on 3 December and run on Learn and Tune before the lock (`reports/p6_freeze_types.json`, `p7_cost_to_frame.json`, `p8_networks.json` and `p8_clusters.json`; `progress.md`, section 10, 3 December). Their Test work follows the plan as written (3.4, 3.5, section 4, 5.2 and 5.3) with the choices their builders took, which Kartik kept on 3 December (`progress.md`, section 9), and any result that rests on a choice the plan does not fix says so. On Tune no target was framed in any version within 10,000 USDT (P7, 3 December), so 5.3's test of success (Clean or Owner-only halving the share framed at 100 USDT) cannot be computed at the main line. **Decided 3 December (Kartik):** when no target is framed within 10,000 USDT, as on Tune, D3's test of success is reported as not reached, and the versions are compared by how far planted deposits move their scores (scene 7's meter). No exploratory test at a larger workload is added.
- P8's red flags from service labels (RQ3, plan 3.1) were added on 4 December, before any run on real data (`progress.md`, section 10): A2, A8, A9 and A10 of Annex A in part, from transfers with list F's bridges and swap contracts; A3 is reported as not testable, since list F names no exchange. Their rules are `SERVICE_FLAGS` in `src/frostline/evaluate/networks.py` at the lock's code commit.

## 14. Agreement

Agreed by: Kartik Joshi, Prem Kukreja, Samuel Alex, Gagandeep Singh · Date: 5 December 2026
