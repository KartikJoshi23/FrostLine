# Before the freeze: early warning for USDT wallets on TRON that Tether later freezes

Final report, draft. AI in Finance group project, crime domain. SP Jain School of Global Management, Dubai.
Team: Kartik Joshi, Prem Kukreja, Samuel Alex, Gagandeep Singh.

> **Draft of 4 December 2026, written before the analysis lock.** Every part that needs the Test months says so and names the table in `reports/tables.md` that will hold its numbers (`uv run python -m frostline.qa.pack` writes them from the reports). Numbers from the Tune months appear only where they fixed the method, and are labelled. Nothing here is a result of the Test months yet.

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Summary

Tether can freeze the USDT held in any TRON wallet, and every freeze is a public event on the chain. On TRON a freeze starts as a public vote in a two-of-three multisig wallet, so the target is known before the freeze takes effect. We asked whether wallets that Tether later freezes can be told apart from comparable wallets using only their public activity before that vote, how early, and what the answer says about issuer freezes as a control.

We built FrostLine, an early-warning tool with three reports about itself: how early it works and at what cost in wrong warnings (D1), what kind of freeze it has learned to recognise (D2), and how cheaply a stranger could push a wallet over its warning line with planted payments (D3). The rules, the model and the warning line were fixed in an analysis lock before any score on the Test months (January to October 2026). From the lock, one sealed warning list a day is published as a Merkle root, so that hits can be proved later without revealing anyone else on the list.

**To be written after the Test step:** the verdict (one of the six sentences fixed in advance, section 5.4), the share of later-frozen wallets warned at least seven days before the vote at a workload of 1,000 warnings a month (Table 4), and one sentence each for RQ1 to RQ5 (section 7).

## 1. The problem

International bodies, a supervisor and court papers describe USDT on TRON as a common way to move the proceeds of crime. The Financial Action Task Force (FATF) reports that stablecoins are now the asset most used in transactions linked to crime: citing Chainalysis, it puts their share at 84% of US$154 billion in such virtual-asset volume in 2025 (FATF, 2026, paras 2 and 29). It reports that North Korean groups often convert stolen funds into USDT on TRON before converting them to cash, and that drug networks use it to pay overseas suppliers of precursor chemicals (paras 33 and 38). UNODC named USDT on TRON as a preferred choice in East and Southeast Asia in January 2024, which Tether and TRON disputed at the time (DL News, 2024). A US case about a network that moved over US$1 billion for clients, including drug trafficking organisations, ended in a 12-year prison sentence in November 2026 (U.S. Attorney's Office, 2026b); court papers at the charging stage, as reported by DL News, put USDT on TRON at its centre (Di Salvo, 2026). A UAE supervisory paper says TRON is particularly popular for such transactions and that firms should build scenario rules for USDT on TRON (Supervisory Subcommittee, n.d., sections 3.1 and 6.5).

FATF describes the route in three steps: proceeds are turned into stablecoins, sometimes through over-the-counter brokers; the coins hop between unhosted wallets, where no intermediary with anti-money-laundering duties takes part; and they leave through brokers, peer-to-peer platforms or underground banking (FATF, 2026, Annex A and paras 3, 33, 39, 47 and 48).

The main brake on this route is the issuer. Tether can freeze an address so that its USDT cannot move. FATF calls this a more reactive control, typically set off when law enforcement contacts the issuer or when a wallet appears on a national sanctions list (FATF, 2026, paras 54 and 66). Tether does not publish its reasons, but every freeze is a public event (Bitquery, 2026). A public analysis found that Tether had frozen all 355 TRON addresses on US, UK and EU sanctions lists, but 2 of 642 addresses named in Taiwanese fraud rulings (FreezeCheck, 2026); its authors note that some court-named addresses may belong to victims or intermediaries. Freeze labels therefore record when the issuer acted. They are not a map of every wallet that moves the proceeds of crime, and this project treats them as noisy labels.

## 2. Research questions

| RQ | Question |
|---|---|
| RQ1 | How different, before the freeze, is the observable activity of later-frozen wallets from that of comparable unfrozen wallets? |
| RQ2 | How early before a freeze, if at all, do those differences show up? |
| RQ3 | What groups or network structures do frozen wallets form, and do any match documented red flags? |
| RQ4 | How much of the "frozen" signal reflects sanctions-driven freezes rather than fraud or laundering, and what does that do to any conclusion? |
| RQ5 | What share of value reaches an apparent off-ramp before a freeze, and what can and cannot on-chain data say about the cross-border leg? |

## 3. What is new, and what is not

Predicting Tether freezes on TRON is not new. The Early Detection dataset on Zenodo (Muhammad et al., 2026) and FreezeCheck (n.d.) both do it. What we did not find in any tool or paper we read is a freeze early-warning tool that combines these eight design features. We found no published tool that does all of them; our search was wide but not exhaustive.

| # | Design feature | Why it matters (our audit, November 2026) |
|---|---|---|
| 1 | Information stops at the **public vote**, not at the freeze | We matched 9,328 of 9,357 freezes to their votes (the other 29 date from 2020 and early 2021). The median gap per freeze batch is 68 minutes: 103 minutes in 2024–25 and 23 minutes in 2026. A model that cuts at the freeze has seen activity from after the target was public, by a different amount in its learning and test years |
| 2 | Comparison wallets chosen only from **what was known at that moment** | In the Zenodo table's 2026 test rows, the average transfer size alone separates frozen from normal wallets with an AUC of 0.906, and the largest transfer alone with 0.909; the median average transfer is $26,040 for frozen wallets and $514 for normal ones. The groups differ in size before any model is trained |
| 3 | **Wrong warnings at each lead time**, under a fixed warning budget | The Zenodo notebook's lead-time test reports recall only; FreezeCheck reports recall at one hour, plus the flagged share of 287 other wallets on one date |
| 4 | Results that respect **batch freezing** | 78% of frozen wallets sit in batches of five or more, ten minutes or less apart, and one batch holds 779. Treating them as independent makes results look more certain than they are |
| 5 | Tests **what the label measures**, by freeze type and on independent court labels | In one day 447 wallets were released; of 346 OFAC-listed TRON wallets (2024–26), 46 were frozen more than a week before they were listed |
| 6 | Separates features a **stranger can write**, and measures the **cost to frame** a wallet | On the genuine USDT contract, a stranger can write a zero-value "outgoing" transfer into anyone's history, including one that points at a frozen wallet (read-only simulation) |
| 7 | Declines to score when history is too thin | Not new; FreezeCheck does it too |
| 8 | Rules **locked first**, then **tested live** on days that had not happened yet | A test on past months can be tuned, knowingly or not, until it looks good |

Not new, and not claimed: freeze labels, a time split, value weighting, graph neural network baselines, sanctions coverage, address-poisoning counts, declining thin wallets, sealing forecasts with OpenTimestamps (Gracia, 2026), the vote window as an event (Wu et al., 2026; FreezeCheck, 2026b), Merkle proofs (RFC 6962), AI writing helpers and live dashboards. The closest method-level precedent is on Bitcoin, where a re-test of Elliptic++ found that the F1 score for its positive class fell from 0.846 to 0.291 once future leakage was removed (arXiv:2611.04000).

## 4. Data

### 4.1 Sources

| Source | Used for | Licence or terms |
|---|---|---|
| TronGrid API: USDT contract and multisig events | Freeze, release and destruction times; vote times; the live feed | Free personal key; terms read 24 September 2026 |
| Google BigQuery, `goog_blockchain_tron_mainnet_us.decoded_events` | Every USDT transfer of the wallets studied | Public dataset in Preview; 1 TiB of queries a month free |
| Zenodo 24031003 (Muhammad et al., 2026) | The benchmark we rebuild | CC BY 4.0 |
| OFAC list (dated public mirror), UK and EU sanctions lists, Israel's NBCTF orders (OpenSanctions) | Freeze origin (RQ4) | MIT (mirror tool); Open Government Licence v3.0; European Commission reuse notice; CC BY-NC 4.0, non-commercial use |
| Taiwanese court labels (Tsai, 2026) | An independent label test (D2) | CC BY 4.0 |
| FreezeCheck data sets (2026b, 2026c) | Cross-checks on our own counts | CC BY 4.0 |
| List F, built by us from protocols' own documentation | Service labels for RQ3 and RQ5 | Addresses only, each with its public link and the source's terms recorded in `data/raw/SOURCES.md` |

All raw files are listed with their SHA-256 in `data/MANIFEST.csv`. No data is in the repository.

### 4.2 The freeze registry

One row per wallet ever blacklisted. The event time for the whole project is the public vote **S**: the start of the earliest proposal to freeze the wallet, executed or not. The freeze time F is the time of the earliest `AddedBlackList` event. Votes ten minutes apart or less form one batch. Each wallet carries origin flags (OFAC, UK, EU, NBCTF, with listing dates where known) and outcome flags (released, destroyed). Rules: first freeze only; the USDT contract's own address is removed; a wallet leaves the comparison pool at its earliest vote, executed or not.

Built from the chain on 26 November 2026: 11,728 freeze, release and destruction events, 12,052 votes and 11,918 executions, and 9,416 wallets frozen or voted on. It reproduces every audited number at the 24 November cut-off, including Bitquery's 8,017 events and 7,987 wallets to 12 August 2026, FreezeCheck's 8,206 wallets still frozen on 8 November, and the 447 releases of 14 May 2026.

The four lists hold 1,038 distinct TRON wallets (OFAC 352, UK 49, EU 3, NBCTF 688), and 993 of them were frozen by the cut-off. The court labels hold 640 valid TRON wallets (480 fraud platforms, 160 pseudo brokers).

### 4.3 The wallet universe and the transfer pull

Only transfers of the genuine USDT contract are read, so counterfeit tokens never enter. The window is 1 January 2024 to 31 October 2026. The wallets pulled were fixed before the pull: every wallet in the registry, every wallet on the lists and court labels, and the 9,249 normal wallets of the Zenodo table (19,348 wallets, fingerprinted on 26 November), plus a **hash sample** of all other wallets. A wallet is in the hash sample if the number formed by the opening four bytes of the SHA-256 of its address text is divisible by 200. Selection therefore cannot depend on activity or time, and each sampled wallet stands for 200.

The pull ran on 2 December 2026 inside BigQuery's free tier: 34 monthly files, 22,186,484 transfers, 1,532,996 monthly summaries of recipients (for RQ3 and RQ5), and 316 summaries for wallet-months over 5,000 transfers, which an output guard returns as summaries only; 666.3 GB were billed. All eight quality checks passed:

- every file had the expected schema and month;
- no transfer fell outside its month or in the held-out period;
- the network-wide count for September 2025 matched the sizing query (71,480,053 transfers among 11,885,074 wallets);
- there were no duplicate transfers;
- balances rebuilt from the transfers matched 836 of the 979 destructions checked (99 below, 28 below with no rows, none above, 10 not pulled);
- 200 of 200 transfers matched TronGrid in a spot check;
- all 1,061 wallets frozen since 2024 that the Zenodo table lacks were explained.

### 4.4 Cleaning planted transfers

Anyone can write two kinds of record into a wallet's history: zero-value transfers, and small deposits. Both are handled the same way for later-frozen and comparison wallets, before any feature is computed.

- Zero-value records are removed from features, edges and balances and counted apart (261,388).
- An inflow of up to 10 USDT from a sender that, by time t, has never sent more than 10 and has not been paid by the wallet is removed in the **Clean** version of the features and kept in the **Full** version. The pull holds 2,219,056 inflows of 10 USDT or less; 483,382 of them came from lookalike senders, whose address copies the start and end of a real counterparty's.
- The 10 USDT line is a choice; results are repeated at 1 and 100 USDT.

After cleaning, 21,925,096 non-zero transfers among 4,334,378 addresses remain.

### 4.5 Comparison wallets

Comparison wallets are drawn by **risk-set sampling**: at the exact moment of a later-frozen wallet's observation, from wallets active then and not yet voted on then. A wallet voted on later may serve as a comparison earlier, because nobody could have known.

- **Set A (population):** about 20 per frozen wallet and moment, from the hash sample, with weights that restore the network's real mix. Used for real-world wrong warnings.
- **Set B (look-alike):** about 5 per frozen wallet, taken from Set A and matched on days since the last transfer, the number of transfers, USDT moved and the month it was first seen. Used for RQ1's "comparable wallets".
- **Not enough history:** at each moment, a wallet with fewer than 3 real payments since 1 January 2024, or none in the 30 days before t, is set aside, frozen or not, and counted openly. A set-aside later-frozen wallet counts as a miss in the main results.
- **Very busy wallets** (over 1,000 distinct counterparties in 90 days, or over 5,000 transfers in 30 days) behave like services and are left out of both groups in the same way.

On Learn, 3,701 later-frozen wallets give 10,266 scored moments (19,193 set aside for thin history), against 345,273 Set A rows and 25,175 Set B pairs; 908 of these wallets had no real transfer before S minus one hour, so they cannot be warned about from USDT activity ("not warnable"). On Tune, 573 later-frozen wallets (5 not warnable) give 2,182 scored moments against 54,945 Set A rows and 3,757 Set B pairs.

### 4.6 Time and leakage

Each later-frozen wallet is observed at eight moments: S minus one hour, and 1, 3, 7, 14, 30, 60 and 90 days before S. Comparison wallets are observed at the same calendar moments. Features use only the 180 days before each moment.

A leakage register names fourteen ways the future could enter (L1 to L14), each with a rule and an automated check that stops the pipeline when it fails. Among them: nothing at or after S minus one hour (L1); comparison wallets judged at t, never from today (L4); a neighbour counts as frozen only if frozen before t (L5); release or destruction never a feature (L6); dated tags used only after their date (L7); the graph rebuilt at each t (L8); batches never split between splits (L11); the analysis chosen before seeing the Test months (L14). All fourteen checks passed on the features used.

### 4.7 Splits

| Split | Vote dates | Later-frozen wallets | Batches |
|---|---|---|---|
| Description only | before 1 July 2024 | 1,046 | 285 |
| Learn | 1 July 2024 – 30 September 2025 | 3,701 | 592 |
| Tune | 1 October – 31 December 2025 | 573 | 137 |
| Test | 1 January – 31 October 2026 | 3,794 | 758 |
| Held out | 1 November 2026 to the day before the lock | 233 to 26 November | 70 |

No batch crosses a split edge. The Learn months hold one batch of 779 wallets (12 July 2025); 718 of them are not in the Zenodo table, and none of the 45 we sampled had any USDT transfer before the freeze; wallets like these cannot be warned about from USDT activity and are counted as not warnable. A batch's learning weight is capped at that of 25 wallets. The Test months include the 447 wallets released on 14 May 2026, so Test results are also shown without them.

## 5. Methods

### 5.1 Features

The model reads 87 features, each computed at time t from the real (non-zero, not planted) transfers in the 180 days before t, over windows of 7, 30, 90 and 180 days: tempo (21), counterparties (19), size (16), local network (12), pass-through (8), dwell time between money arriving and leaving (4), round amounts (4) and life cycle (3). Local-network features read the evidence graph's dated facts, so "already frozen at t" is enforced in one place. Planted and lookalike counts are diagnostics for D3, never features.

Two further choices guard against shortcuts:

- **Balance.** Frozen wallets often still hold money, and the issuer may choose them partly for that, so balance describes the issuer's choice as much as the wallet. Every headline result is also given with a set without balance: no net flow, no 180-day pass-through, and no inflow and outflow totals (71 features under seven days before S, 74 at seven days or more).
- **Who can write it.** Outflows are signed by the wallet's own key; inflows above the 10 USDT line cost a stranger real money; zero-value records and small inflows are nearly free to write. Three versions of the model follow from this: **Full**, **Clean** (free-to-write records removed) and **Owner-only** (only what the wallet's own key signs: its outflows).

### 5.2 Models, and how one was kept

| Level | Model | Why it is there |
|---|---|---|
| 0 | Random ranking; activity-only ranking | Floor |
| 1 | A checklist of FATF Annex A red flags that transfers can show; the single most separating number | What a supervisor could use today |
| 2 | Logistic regression | Simple and explainable |
| 3 | LightGBM (gradient-boosted trees) | Main candidate |
| 4 | A small neural network (two hidden layers, five seeds) | Compared on equal terms |
| 5 | GraphSAGE, time-respecting | Kept only if it beats LightGBM on Tune with the lower bound of a paired batch bootstrap above zero |

Every model is fitted on the Learn months (Full version, with learning weights) and tuned on the Tune months by AUPRC at seven days before the vote. The rule for keeping a model, fixed on 25 November 2026, is the most right warnings on the Tune months at a workload of 1,000 warnings a month. **Tune months only; these numbers fixed the method and are not results** (`reports/tables.md`, Table 3; lock draft, section 5):

| Model | Tune AUPRC at 7 days |
|---|---|
| LightGBM, 15 leaves | 0.743 |
| Neural network | 0.729 |
| Logistic regression | 0.684 |
| Largest transfer in 180 days (the single number that separates best on Learn) | 0.490 |
| Activity only | 0.264 |
| Checklist | 0.179 |
| Random | 0.038 |

GraphSAGE was tried on Tune on 3 December: AUPRC 0.734 against LightGBM's 0.743, a change of −0.009 with a 95% interval from −0.037 to 0.018. Under its rule it is reported as tested and dropped. The kept model is LightGBM on the set with balance, Full version, one model for all eight moments.

**The warning line** is set on the Tune months so that scoring every wallet every day, and listing a wallet again only after 30 days, gives about 1,000 new warnings a month network-wide, a load a small team can read. For the kept model this is a score of 0.9585 (816 a month in the Tune replay). Lines for 100 and 500 warnings a month are set the same way. Each sampled comparison wallet stands for 600 wallets (1 in 200, in one of three parts of the hash sample), so over the three Tune months each one warned adds 200 warnings a month, and the replay's workload moves in steps of 200. A workload of 100 a month is finer than the replay can measure; the 100 line is kept as planned and reported with that caveat.

Known before the lock, and stated here so it cannot be read as hindsight: at its line the kept model gave about 6.5 right warnings per 1,000 in the Tune replay, while the usefulness check (section 5.4, check 3) needs about 40 per 1,000.

### 5.3 Evaluation

- **The AUC waterfall.** Start from the Zenodo table, its features and its split, and change one thing at a time: (1) reproduce the reported AUC; (2) remove features that rebuild the balance; (3) cut at the public vote; (4) clean planted transfers; (5) replace the normal wallets with Set A, then Set B; (6) cap batch weight; (7) move to seven and thirty days before the vote. Each change is also tested alone. Steps 1 and 2 are done (section 7.1); steps 3 to 7 run after the lock.
- **Measures.** AUROC weighted to the network's real mix and AUPRC; recall at a yield of one right warning in 25 and at false-alarm rates of 0.01%, 0.1% and 1%; precision at true prevalence; value still in the wallet when first warned; calibration. Every measure at all eight moments; a result that holds only at S minus one hour is reported as "near-freeze only".
- **Uncertainty.** Bootstrap over freeze batches (1,000 resamples, 95% intervals), paired for comparisons, repeated with network communities as the resampling unit. Results by wallet, by batch and by quarter.
- **Robustness.** Cleaning line at 1 and 100 USDT; batch gap at 60 minutes; very-busy limits halved and doubled; without the 779 batch, the 14 May releases and the 25 March to 2 April wave; three later Learn start dates; half as many comparison wallets; and key measures repeated as if 0.1% or 1% of comparison wallets were cases nobody had found.
- **Judging warnings.** A warning is right if the public vote on that wallet starts within 30 days after it, and wrong otherwise. A vote is caught if the wallet was warned in the 30 days before it, and caught early if warned at least 7 days before. A vote that never leads to a freeze is listed apart. A **calendar replay** scores every active wallet every day of the Test months, without knowing who will be frozen, in the same rhythm as the live lists.

### 5.4 The analysis lock, the four checks and the six verdicts

Before any score on the Test months, the group writes a dated lock file listing the rules, features, models, the kept model, the warning line, the live screen, the measures, the checks and the verdicts (`docs/analysis-lock.md`). Its SHA-256 is recorded in `progress.md` and stamped with OpenTimestamps; the nine model files the Test step loads are fingerprinted in it, and the Test step refuses to run if any differs. Later changes are labelled exploratory. The lock date is 5 December 2026 (latest 6 December).

Why a usefulness test is needed: in 2026 about 370 wallets a month were frozen, against a reported 10 million or more monthly active stablecoin users on TRON (a sponsored report), roughly 1 in 27,000. At a 0.1% false-alarm rate there would be about 10,000 wrong warnings a month, so even a model that caught every case would be right about 3.6% of the time. All four checks are made at seven days before the vote, with early warnings, and were fixed before testing:

| Check | Question | Pass rule |
|---|---|---|
| 1. Real | Is there any signal against comparable wallets? | AUROC against Set B beats the single most separating number: lower 95% bound of the paired difference above zero, and p below 0.01 in a test that shuffles labels by batch |
| 2. Better | Does it beat what a supervisor could do today? | At the same workload it catches more later-frozen wallets early than the checklist and the single number; lower bound of each paired difference above zero |
| 3. Useful | Would a reviewer accept it? | Positive net benefit at a 4% threshold (1 right warning in 25) at true prevalence, lower 95% bound above zero; shown from 1% to 10% |
| 4. Strong | Does it survive the known traps? | Checks 1 and 2 also hold without released wallets, without listed wallets, without batches over 25 wallets, without balance features, on the Clean version, and in at least three of the four Test quarters |

The 4% line is an outside reference, not our choice: nineteen US banks reported about 16 million alerts and over 640,000 reports to their financial intelligence unit in 2017 (Bank Policy Institute), which is 4% by our arithmetic. Seven days is used because funds leave fast: Bitquery finds that on Ethereum a freeze within an address's first week kept 59 cents per dollar received, against 12 after 180 days, and that four in five freezes come more than a week after an address first received funds; our check of the Zenodo table gives 77.5% for TRON.

The verdict is the top row of this table that fits, reading down:

| Result | Verdict |
|---|---|
| Check 1 fails at every lead time | No early warning found. |
| Check 1 passes only under seven days | It only works in the last seven days before the vote. |
| Check 1 passes at seven days, check 2 fails | It is real, but no better than a checklist. |
| Checks 1 and 2 pass, check 3 fails | It is real and better, but not useful at this scale. |
| Checks 1 to 3 pass, check 4 fails | It is promising, and we name the check that failed. |
| All four checks pass | Useful early warning. |

Precision measured this way is a lower bound, because some comparison wallets may be frozen later or may be cases nobody has found.

### 5.5 Methods for RQ1 and RQ3 to RQ5, and for D2 and D3

- **RQ1.** Later-frozen wallets against Set B (and Set A for context) at each moment: standardised differences per feature with batch-level 95% intervals and false-discovery control at 5%; combined, the AUROC and AUPRC of the Clean model against Set B. Pre-set reading of a negative result: if most differences vanish against Set B, earlier contrasts came from comparing with unlike wallets.
- **RQ3, networks.** Later-frozen wallets and their direct counterparties, with cleaned transfers as dated edges, each before the wallet's vote minus one hour. Measures: in and out degree, reciprocity, concentration, shared funders, hops between frozen wallets. Communities by Louvain (NetworkX, fixed seed). The campaign test asks whether freeze batches match communities better than chance (adjusted Rand index against 1,000 shuffles of the batch labels, which keep batch sizes).
- **RQ3, red flags.** FATF's Annex A lists 40 indicators. Seven checklist rules test five of them from transfers alone (T2, T3, T4, T15 and T16), each firing above the 90th or below the 10th percentile of the Learn comparison rows (pass-through fires when it is near one, 0.9 to 1.1). One of the seven, a high share of new counterparties, can never fire (its 90th percentile on Learn is 1.0, the largest value a share can take), so the checklist works on six rules; it was kept as planned rather than changed after seeing the Tune months. Checked against the Annex A text on 4 December: the rules fit T4 well and the others in part, since the indicators speak of large values and no rule uses an amount. Four anonymity indicators are tested in part from service labels (list F): A2 (two or more transfers with a bridge in the last 7 days, after 30 days without any transfer, in a wallet active before), A8 (a transfer with a bridge in the last 30 days), A9 (two or more in 7 days) and A10 (both a bridge and a swap contract in 30 days). A3 needs exchange addresses, which list F does not have, so it is reported as not testable. Each flag's prevalence in later-frozen wallets and in their Set B matches is compared as an odds ratio with a batch-level interval.
- **RQ4 and D2, freeze types.** Each freeze gets one origin (OFAC, with its listing date; another list; on none of the four lists) and one outcome (released, destroyed, still frozen), kept apart. Steps: composition by quarter against known regime changes; a grid that learns on each origin and tests on every other; leave-one-out results; and a test on the Taiwanese court labels, scored on day one of every month in which it was active in the previous 30 days, since the data give no case dates.
- **RQ5, off-ramps.** The destinations of each later-frozen wallet's outflow before its vote, at one hop and at two hops through deposit-like wallets (a wallet that sends at least 90% of a month's inflow to one wallet). The share reaching a named service is a lower bound; adding deposit-like wallets whose onward wallet is not named gives an upper bound. List F holds 15 TRON contracts that SUN.io (with its SunSwap exchange), Butter Network and Allbridge publish in their own documentation (swap contracts and bridges), each with its link; every one has received USDT directly. No exchange addresses were used, because the terms of exchanges' proof-of-reserve pages were unclear. RQ5's lower bound therefore counts protocols only. The chain cannot say who owns a wallet, in which country, or whether a deposit was paid out, so no cross-border claim is made.
- **D3, cost to frame.** Take comparison wallets below the warning line; in a copy of the data, add records a stranger could write (zero-value records, including ones pointing at frozen wallets; small deposits; larger deposits) at budgets of fees only, 10, 100, 1,000 and 10,000 USDT; recompute the score in the Full, Clean and Owner-only versions; report the share pushed over the line and the median cost. Simulation only: nothing is sent on-chain and no step-by-step method is published. Known before the lock: on Tune no target was pushed over the line in any version within 10,000 USDT, so the planned test of success (Clean or Owner-only halving the share framed at 100 USDT) cannot be computed at the main line. It is then reported as not reached, and the versions are compared by how far planted payments move their scores (decided 3 December).

### 5.6 The live lists and the held-out check

From the lock to 14 December, one list a day is made on the master laptop with the locked rules, model and line, with a data cut-off at 00:00 UTC:

1. **Screen** (BigQuery): rank every wallet active in the last 7 days by the USDT it moved in those 7 days, and keep the top 3,000 network-wide. On Tune this screen would have passed 6 of the kept model's 52 replay warnings and 3 of its 15 right ones (lock draft, section 6). A larger cap would pass more, but the TronGrid history would then need more calls than one key gets in a day, so the cap of 3,000 was kept (decided 3 December). The rehearsals measured about 4.7 calls a wallet, and TronGrid refused our key after about 15,000 calls in one day (4 December). Its losses on the Test months are reported after the lock.
2. **History** (TronGrid): read 180 days of USDT history for each kept wallet, with a budget of 13,000 calls a run (about four hours). Wallets the budget does not reach, or whose history is longer than 2,000 transfers, are set aside and counted.
3. **Score**: set aside thin, silent and very busy wallets; skip wallets listed in the previous 30 days or already voted on; keep those above the line.
4. **Seal**: each entry (wallet, list date, rank band) gets its own 32-byte random salt; the salted entries are the leaves of an RFC 6962 Merkle tree; exactly one root a day, with the list size and the cut-off, is pushed to the public repository within an hour and stamped with OpenTimestamps. A day without a root is never filled in later. Only votes that start after the Bitcoin block confirming the root count for that list.

When a listed wallet is frozen, that one entry is revealed with its salt and proof path, which anyone can check against the published root. Entries of wallets that were not frozen are never revealed. The lists count as a live trial only if the verdict is "Useful early warning"; otherwise they are shown as a demonstration of the method. Rehearsal 1 (cut-off 30 December 2025, inside the Tune months, never judged) screened 3,000 wallets, scored 765 and sealed a list of 7; its history step took 6,000 TronGrid calls and 107 minutes.

The held-out check pulls the days from 1 November 2026 to the day before the lock only after the lock, and scores them once in the same daily rhythm.

### 5.7 AI helpers

Numbers alone are hard to read, so three AI helpers turn the public facts of one frozen wallet into a short note: a fact finder that may read only the evidence graph's facts as of a date (internal IDs, no addresses), a doubter that argues against the score (planted records, thin history, batch effects), and a writer that writes 80 to 150 words with both sides under the wording rules. Ordinary code then checks every number and date against the stored facts; a note that fails twice is replaced by a fixed template. A person reads every note and says yes or no, and only approved notes about frozen wallets are shown. The steps run in LangGraph with a local model through Ollama, so no data leaves the laptop.

The plan's default model, Qwen3 4B, could not be downloaded on the collaborator laptop, so the notes use the model already there, `qwen2.5:7b` (Apache-2.0), and each note records its model; no comparison between models was run. In the 20-note test of 4 December, 16 notes passed the number check at once, 2 on the second try and 2 took the template; a note took 59.5 seconds on average, and 14 of 20 took under a minute (`reports/p9_helpers.json`). The helpers explain; they never produce a result.

## 6. The system

FrostLine runs as one pipeline: a freeze registry, a transfer store, cleaning, comparison sets, features at t, models, a versioned result store, a read-only API and a dashboard, with an evidence graph of dated facts beside them. Dagster runs the steps in order, and its blocking checks (the leakage checks, the pull's quality checks) stop the line when one fails. MLflow records every model run. A rerun from raw data compares the fingerprints of every output with the official run.

- **Read-only API** (FastAPI): precomputed results only, with a frozen OpenAPI file the dashboard is built against. It cannot score a wallet that someone types in. A never-frozen check asks every route and fails if any answer shows a full address that is not a frozen wallet.
- **Live service:** reads votes, freezes, releases and destructions every 60 seconds (every 10 while the dashboard is open) and, only while the dashboard is open, USDT transfers as counts and amount bands. A quota guard keeps each key under 15,000 TronGrid calls a day, shared with the daily list. Every message is also recorded; a recording replays with a "Recorded on [date, time]" badge and is never shown as live. A full address appears only after a freeze executes; a wallet under a public vote shows a short form. **To add:** the 24-hour run's result (started on the collaborator laptop on 4 December, 18:06 UTC).
- **Dashboard:** a story mode of ten scenes for the presentation (TRON right now, freeze watch, the vote window, how early, the honest count, fair and clear, can it be tricked, sealed and live, the evidence view for frozen wallets only, and the verdict) and a console mode for daily use with a system-health panel. Every results scene carries the standard sentence. Screen tests open every scene and fail on console errors, a banned word, or a full address that is not a frozen wallet. The frame-rate target is 60 frames a second, with graphics quality presets (high, low, off). Measured on the collaborator laptop on 4 December (Intel Iris Xe, 60 Hz screen, 1920×1080): with "off" every view held 55 frames a second or more; with "low" one view fell to 54; with "high" three scenes fell to between 51 and 55. The check (`pnpm fps`) runs again on the presentation laptop the day before, and its answer decides the preset.

## 7. Results

**Everything in this section after 7.1 waits for the analysis lock**, except where marked as known before it. Each subsection names its table in `reports/tables.md`.

### 7.1 The benchmark, rebuilt (Table 1)

Every AUC that the Zenodo record reports was rebuilt from its own data to three decimals: full AUC 0.9687 against 0.969 reported, behavioural AUC 0.9653 against 0.965, AUC with clean labels 0.9683 against 0.968, logistic AUC 0.8503 against 0.850; the behavioural F1 rebuilt as 0.8864 against 0.881. With the authors' behavioural features, AUROC is 0.965 (95% interval 0.957 to 0.973) and AUPRC 0.950 (0.939 to 0.960). Removing the three features that rebuild the balance (in value, out value, pass-through) lowers AUROC to 0.948 (0.939 to 0.958), a change of −0.017 (−0.022 to −0.013). Steps 3 to 7 of the waterfall (Table 2) run after the lock.

### 7.2 The verdict (Table 4)

*After the lock:* the four checks with their numbers, and the verdict sentence.

### 7.3 RQ1: how different (Table 8)

*After the lock:* the largest standardised differences from Set B at seven days, with intervals, and the Clean model's AUROC and AUPRC against Set B.

### 7.4 RQ2: how early (Tables 5, 6 and 7)

*After the lock:* AUROC against Set B at the eight moments; right, early and wrong warnings per 1,000 at the 100, 500 and 1,000 lines; the calendar replay of the Test months; results with and without the 14 May releases and by quarter.

### 7.5 RQ3: networks and red flags (Table 12)

*After the lock:* network measures, the campaign test, and the odds ratios of the checklist flags and the service-label flags.

### 7.6 RQ4 and D2: freeze types (Tables 9 and 10)

Known before the lock (descriptive, all wallets ever frozen, Table 9): of 9,372 wallets ever frozen, between 707 (7.5%) and 993 (10.6%) are matched to dated public lists; of 7,104 still frozen, between 706 (9.9%) and 991 (13.9%). The lower bound counts a wallet on a list with a usable date no later than two days after its freeze; the upper bound counts any wallet on any of the four lists. About nine freezes in ten are on none of these lists, which does not mean they had no public reason: forfeiture complaints, court papers and press releases are not covered.

*After the lock:* the learn-on-one-origin, test-on-another grid and the court-label test (Table 10).

### 7.7 D3: can it be tricked? (Table 11)

*After the lock:* the share of comparison wallets pushed over the line at each budget in the Full, Clean and Owner-only versions, and how far planted payments move each version's median score.

### 7.8 RQ5: what reaches an off-ramp (Table 13)

*After the lock, and once list F is on the master laptop:* the lower and upper bounds by value and by wallet, with the ten largest wallets shown apart.

### 7.9 The live lists so far (Table 14)

*From the lock:* each list's date, root, Bitcoin block, size, days elapsed of its 30, and hits and early hits so far. Totals are labelled "so far": a warning becomes wrong only when its 30 days are over, so no wrong warning can be counted by 15 December, and early hits are possible only for lists at least seven days old.

## 8. Limitations

- **The labels are noisy.** A freeze records when the issuer acted, mostly after sanctions or requests from authorities. Released wallets stay in the main test because nobody knew at the time; a release is not read as proof of anything, and a destruction is not either. Every headline result is repeated without released wallets, without the 14 May block, and on destroyed wallets only.
- **Many freezes cannot be warned about from USDT activity.** On Learn, 908 of 3,701 later-frozen wallets had no real transfer before their vote; of 45 sampled from the 779-wallet batch, none had any USDT transfer before the freeze. They count as misses in the main results and are also reported apart.
- **The signal on Tune was weak.** Before the lock the kept model gave about 6.5 right warnings per 1,000 on the Tune months, against the 40 per 1,000 that check 3 needs (section 5.2).
- **The live screen loses most warnings.** Ranking by 7-day volume and keeping 3,000 wallets a day would have passed 6 of 52 Tune replay warnings; the cap follows the TronGrid call budget.
- **The live lists are short.** About ten lists before 15 December, none with its 30 days over by then.
- **Planting.** Deliberate large payments look like ordinary ones; the 10 USDT line can be outspent; planting before 2024 is invisible to us. "Owner-signed" means signed by the wallet's valid key, not by its owner: Bitquery found 3,776 funded wallets that no longer answer to their original key.
- **List F names no exchange.** RQ5's lower bound counts protocols only, and FATF indicator A3 cannot be tested. A service reached through contracts not on the list is missed.
- **The checklist works on six of its seven rules,** since one rule can never fire; it was kept as planned.
- **Sampling.** The hash sample cannot find every coordinated wallet, and the replay's workload moves in steps of 200 warnings a month.
- **The AI helpers** use a different model from the plan's default, with no comparison between models.

## 9. Ethics and wording

- A freeze is the issuer's decision, not a finding of crime. No wallet is tied to a named person; name columns in sanctions files are dropped on load. No claim is made that any wallet is engaged in crime, frozen or not, released or not.
- No address-level score is shown for a wallet that was never frozen, in any output or demo. A full address appears only for a wallet Tether has frozen, with the public fact of the freeze.
- Planting is simulated offline; nothing is sent on-chain, and no how-to is published.
- The tool is not for blocking, reporting or accusing anyone. A warning list is never shown or published; only entries of wallets Tether has since frozen are revealed, each with its proof.
- Court material is described with its status, and data licences are kept (attribution for CC BY sources, non-commercial use only for OpenSanctions).
- Wording rules apply to every output, the dashboard and the AI notes ("later-frozen wallet", "resembles wallets that were later frozen", "resemblance score"), and an automated check scans for the phrases they rule out. The group confirmed that no school ethics approval is needed. This is coursework, not legal advice.

## 10. How the project was built

The work followed the steps of the course's process model: problem, data, cleaning, analysis, evaluation and use. Claude Code, an AI coding assistant, wrote most of the code and drafted documents, including this draft; team members set the direction, reviewed the work, ran it and checked the results. Official runs (the BigQuery pull, Test scoring, the daily lists, the final rerun from raw) happen on one master laptop, which holds the data, the model files and the trial store; any member can run everything else on their own laptop. Tool versions are pinned in lock files, a release must be at least 14 days old before it is installed, and continuous integration runs the tests on every change to `main`. `progress.md` records every session, decision and approval.

**Contributions:** to be written by the team.

## References

Entries marked [PS] have a title or link containing words that the automated wording check rules out for our own text; their full entries are in `Before-the-freeze-Problem-Statement.md`, section 16, and go into the final document unchanged. Entries without a date give the source as the plan links it.

Arp, D., et al. (2022). Dos and don'ts of machine learning in computer security. USENIX Security Symposium. https://arxiv.org/abs/2010.09470

Bank Policy Institute. Getting to effectiveness: Report on U.S. financial institution resources devoted to BSA/AML and sanctions compliance. https://bpi.com/getting-to-effectiveness-report-on-u-s-financial-institution-resources-devoted-to-bsa-aml-sanctions-compliance/

Bitquery. (2026, August 13). [Investigation of Tether's USDT freeze regime on Ethereum and TRON]. https://bitquery.io/investigations/tether-blacklist-audit

Bitquery. [Investigation of TRON permission changes]. https://bitquery.io/investigations/tron-permission-changes

Di Salvo, M. (2026, January 17). USDT on Tron central to $1 billion money laundering scheme, feds say. DL News. [PS: link]

DL News. (2024, January 18). [Report on the UNODC study naming USDT on Tron in Asian organised crime]. https://dlnews.com/articles/defi/tether-takes-fire-as-un-says-usdt-is-used-in-asia-crime/

Financial Action Task Force. (2026). Targeted report on stablecoins and unhosted wallets: Peer-to-peer transactions. https://www.fatf-gafi.org/en/publications/Virtualassets/targeted-report-stablecoins-unhosted-wallets.html

FreezeCheck. (n.d.). Methodology. https://freezecheck.org/en/methodology.html

FreezeCheck. (2026, November 11). Who Tether freezes on TRON, and who it doesn't. DEV Community. https://dev.to/freezecheck/who-tether-freezes-on-tron-and-who-it-doesnt-3hfg

FreezeCheck. (2026b). Tether USDT freezes on TRON: Multisig proposal-to-freeze window, Nov 2025 - Nov 2026 [Data set]. Zenodo. https://doi.org/10.5281/zenodo.24124768

FreezeCheck. (2026c). Tether USDT unfreezes and burns of frozen balances on TRON, Nov 2025 - Nov 2026 [Data set]. Zenodo. https://doi.org/10.5281/zenodo.24124777

Gracia. (2026). [Sealed forecasts with OpenTimestamps and Bitcoin]. arXiv:2610.34245. https://arxiv.org/abs/2610.34245

IETF. (2013). RFC 6962: Certificate Transparency. https://www.rfc-editor.org/rfc/rfc6962

Muhammad, W., Alsafi, T., & Iqbal, N. (2026). [Data and code for the Early Detection study of USDT accounts on TRON] (Version 1) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.24031003 [PS: title]

Supervisory Subcommittee. (n.d.). Virtual asset service providers (VASPs): Emerging ML/TF/PF risks, threats & vulnerabilities in the UAE relating to stablecoins. Central Bank of the UAE. https://www.centralbank.ae/media/z02hk1ct/jointp-3.pdf

Tsai, M. L. (2026, August 3). Judicially grounded virtual asset address labels and TRON TRC20-USDT behavioral analysis dataset (Version 3) [Data set]. Mendeley Data. https://doi.org/10.17632/62dmsngtfb.3

U.S. Attorney's Office, Eastern District of Virginia. (2026b, November 3). [Press release on the 12-year sentence]. U.S. Department of Justice. [PS: title and link]

Wu et al. (2026). [The freeze vote window as an event]. arXiv:2603.27739. https://arxiv.org/abs/2603.27739

[Re-test of Elliptic++ without future leakage]. (2026). arXiv:2611.04000. https://arxiv.org/abs/2611.04000
