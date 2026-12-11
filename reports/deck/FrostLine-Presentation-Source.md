# FrostLine Presentation Source

**FrostLine: Early Warning of Issuer Freezes of USDT Wallets on TRON**
AI in Finance (MAIB AI 217) · Master of Artificial Intelligence in Business · Group 2 · Final presentation, 15 December 2026

This document is the one source for the slide deck of FrostLine's final presentation: 15 minutes, for classmates and faculty who do not know the project. **Part A** is the slide plan: one section for each slide, S1 to S14, in the order of the talk. Each section gives the slide's message in one sentence, what goes on the slide, its numbers with the file each comes from, its flowchart where it has one (drawn, and written as numbered steps), and what the speaker says (about one minute). **Part B** explains every term the slides use. Copy every number, name and label exactly as written here, and add no number, name or claim that is not here.

Every result in this deck carries one sentence: **A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.**

Where the numbers come from: the project's repository, branch `main`, on 11 December 2026. `reports/tables.md` (Tables 1 to 15, each read from a report in `reports/`), `reports/slide_inputs.md`, `docs/analysis-lock.md` (the analysis lock), the interim report `submission-2/FrostLine_Submission2_Interim_Report.tex`, and `progress.md` (sections 3, 4, 8 and 10).

# Part A. The slide plan

## S1. Title

**Message:** FrostLine asks whether the USDT wallets that Tether later freezes can be told apart before the freeze, from public data alone.

**On the slide:**

- FrostLine
- Early Warning of Issuer Freezes of USDT Wallets on TRON
- Kartik Joshi: Project Lead, Solution Architect and Lead Developer
- Prem Kukreja: Dashboard and DevOps
- Samuel Alex: Research and Quality Assurance
- Gagandeep Singh: Data Engineering
- AI in Finance (MAIB AI 217) · Master of Artificial Intelligence in Business · Group 2

**Numbers:** none.

**Say:** Good morning. We are Group 2, and our project is FrostLine: early warning of issuer freezes of USDT wallets on TRON. USDT is a stablecoin issued by Tether and meant to be worth one US dollar. It moves on several blockchains, TRON among them, where every transfer is public. Tether can freeze a wallet, so that its USDT can no longer move. We asked one question: using only public data, can the wallets that Tether later freezes be told apart from comparable wallets before the freeze, and how early? In the next fifteen minutes we show how we tested this honestly, what we found, and the working system we built around it.

## S2. The problem

**Message:** Freezes come after the money has moved, and the tools that try to warn earlier look better than they are.

**On the slide:**

- Title: Freezes come after the money has moved
- The big number: US$721 million of US$808 million
- Under it: had left 151 wallets before Tether froze them (June 2025; BlockSec, 2025)
- A freeze is the issuer's decision, and a public vote comes before it
- Tested fairly, a published benchmark falls from AUROC 0.947 to 0.871

**Numbers:**

- US$721 million of the US$808 million received by 151 wallets frozen in June 2025 had left them before the freeze: BlockSec (2025), as cited in the interim report (`submission-2/FrostLine_Submission2_Interim_Report.tex`, section 1.2, "Motivation and problem statement").
- 9,372 wallets on TRON frozen by Tether since 2020: `reports/tables.md`, Table 9 (`reports/p6_freeze_types.json`).
- AUROC 0.947 (0.9471: the benchmark's own features and cut, on our data) falls to 0.871 (0.8712: seven days before the public vote, against matched comparison wallets): `reports/tables.md`, Table 2 (`reports/p5_waterfall.json`); `reports/slide_inputs.md`, slide 1.

**Say:** A freeze is the issuer's own decision. Tether adds a wallet to a blacklist in its USDT contract, and the wallet's USDT can no longer move. On TRON, each freeze is preceded by a public vote among Tether's key holders. The difficulty is timing. BlockSec followed 151 wallets frozen in June 2025: of the 808 million US dollars they had received, 721 million had already left before the freeze. A warning helps only if it comes earlier. Tools that try to warn earlier exist, but they are evaluated in ways that flatter them. When we tested a published benchmark fairly, with its data cut seven days before the public vote and matched comparison wallets, its AUROC fell from 0.947 to 0.871. That is the problem FrostLine takes on.

## S3. The research questions

**Message:** Five questions, unchanged since the proposal, and all five are now answered on the Test months under rules locked in advance.

**On the slide:** five numbered cards, each with its mark "Answered: Test months".

- RQ1. How different are later-frozen wallets before the freeze? 76 of 87 features differ
- RQ2. How early do the differences show? AUROC 0.849 at 90 days, 0.851 at 7 days
- RQ3. Do they match documented red flags? 3 of 11 red flags more common
- RQ4. How much of the signal is sanctions? 7.5% to 10.6% on dated public lists
- RQ5. How much value reaches an apparent off-ramp? 0.2% to 25.0% appears to reach an exchange

**The five questions in full** (interim report, section 1.4):

- RQ1. How different, before the freeze, is the observable activity of later-frozen wallets from that of comparable unfrozen wallets?
- RQ2. How early before a freeze, if at all, do those differences show up?
- RQ3. What groups or network structures do frozen wallets form, and do any of them match documented red flags?
- RQ4. How much of the "frozen" signal reflects sanctions-driven freezes rather than fraud or laundering, and how does that affect any conclusion?
- RQ5. What share of value reaches an apparent off-ramp before a freeze, and what can and cannot on-chain data reveal about the cross-border leg?

**Numbers:**

- RQ1: 76 of 87 features differ from Set B at 7 days before the vote, after false-discovery control at 5%: `reports/slide_inputs.md`, slide 6 (Table 8; `reports/p5_test.json`).
- RQ2: AUROC against Set B 0.849 (0.828 to 0.869) at 90 days and 0.851 (0.832 to 0.869) at 7 days before the vote: `reports/tables.md`, Table 5 (`reports/p5_test.json`).
- RQ3: 3 of 11 red flags are more common in later-frozen wallets than in Set B, with the whole 95% interval of the odds ratio above 1: `reports/slide_inputs.md`, slide 6 (Table 12; `reports/p8_networks.json`).
- RQ4: 7.5% to 10.6% of the 9,372 ever-frozen wallets are matched to dated public lists: `reports/tables.md`, Table 9 (`reports/p6_freeze_types.json`).
- RQ5: by value, between 0.2% and 25.0% of the USDT sent out before the vote appears to reach a service labelled as an exchange: `reports/tables.md`, Table 13 (`reports/p8_offramp.json`).

**Say:** We asked five research questions, unchanged since the proposal. How different are later-frozen wallets before the freeze? How early does that show? Do they match documented red flags? How much of the freeze signal is sanctions? And how much of their value reaches an apparent off-ramp? All five are now answered on the Test months, under rules locked in advance. In short: 76 of 87 features differ from matched wallets; the model separates them about as well 90 days before the vote as 7 days before; 3 of 11 red flags are more common; only 7.5 to 10.6 percent of frozen wallets match a dated public list; and between 0.2 and 25 percent of the money sent out appears to reach a service labelled as an exchange.

## S4. The literature review

**Message:** Our review of 37 works in six strands shows that what is missing is an honest evaluation, more than a new model.

**On the slide:**

- In the centre: 37 works
- Six tiles around it: Monitoring and blockchain forensics · TRON and stablecoins · Freezes as enforcement · Early warning of frozen wallets · Honest evaluation of machine learning · Planted transfers, manipulation and sealing
- The gap, in one bold line: no test, under rules fixed in advance, of whether a warning before the public vote is useful at the network's real scale

**The six strands** (interim report, section 2): from transaction monitoring to blockchain forensics; TRON and stablecoins in the literature; stablecoin freezes as an enforcement instrument; early warning of frozen and flagged wallets; honest evaluation of machine learning; planted transfers, manipulation, AI assistance and sealing.

**Works the talk may name** (as the interim report describes them): Axelsson (2000), the base-rate fallacy: when the event is rare, most alarms are wrong. Weber et al. (2019), the Elliptic data: a random forest beat a graph network. Pendlebury et al. (2019), TESSERACT: evaluation that keeps time in order. BlockSec (2025): funds leave before freezes. Muhammad et al. (2026): the Early Detection benchmark of issuer-freeze labels. Gracia (2026): sealed forecasts.

**Numbers:** 37 works in six strands: interim report, section 2 ("Literature Survey"). The gap: interim report, section 2.8 ("Synthesis and research gap").

**Say:** Our review covers 37 works in six strands: transaction monitoring and blockchain forensics; TRON and stablecoins; stablecoin freezes as an enforcement tool; early warning of frozen and flagged wallets; honest evaluation of machine learning; and planted transfers, manipulation and sealed forecasts. Three lessons shaped FrostLine. Tree-based models are hard to beat on tables of blockchain activity. Results collapse when future information leaks into training or testing. And when the event is rare, most warnings are wrong, so false warnings must be counted at the real scale. What we did not find is a test, under rules fixed in advance, of whether a warning before the public vote is useful at the network's real scale. That missing evaluation, more than a missing model, is the gap FrostLine addresses.

## S5. Our solution

**Message:** FrostLine goes from public data to one sealed warning list a day, checked thirty days later, with automated checks at every step.

**On the slide:** the title and the flowchart below; nothing else.

**Flowchart** (left to right):

![Flowchart: our solution, from public data to a warning list checked later](figures/s05-solution.svg)

1. Public data in: freezes, votes, transfers -> 2. Freeze registry and cleaned transfers -> 3. Fair comparison: 87 features, cut one hour before the vote -> 4. Learn, Tune, then lock the rules -> 5. Score the Test months once -> 6. One sealed warning list a day -> 7. Checked thirty days later

**Numbers:**

- 87 features, computed only from what was public one hour before the public vote; 14 leakage checks, all passing: interim report, sections 1.5 and 3.6; `progress.md`, section 3 (P4).
- A warning line set for about 1,000 warnings a month network-wide: `reports/tables.md`, Table 3 (`reports/p5_tune.json`).
- A warning is right when the wallet's public vote comes within the 30 days after it: `reports/tables.md`, Table 7.

**Say:** FrostLine is a pipeline in five stages. First, it builds a freeze registry from Tether's public contract events and pulls the USDT transfers of the wallets we study, cleaned of records that outsiders can plant. Second, it makes the comparison fair: each later-frozen wallet is observed one hour before its public vote, beside comparison wallets active at that same moment, using 87 features of what was public then. Fourteen leakage checks must pass before anything else runs. Third, models learn on the Learn months, and the Tune months choose the model, the warning line and a daily screen; then the rules are locked. Fourth, the Test months are scored once. Fifth, the locked model writes one sealed warning list a day, which is checked thirty days later.

## S6. What is new

**Message:** None of the parts is new on its own; what is new is their combination, and a test showing that it changes the answer.

**On the slide:**

- Three cards: Before the vote, at real scale · Locked in advance, stamped on Bitcoin · Sealed daily lists, revealed only if frozen
- One line: We found no published tool that does all of these.
- Below: a small flowchart of how each day's list is sealed

**Flowchart** (left to right): how each day's list is sealed and stamped on Bitcoin before anyone can check it.

![Flowchart: how a daily list is sealed and stamped on Bitcoin](figures/s06-sealing.svg)

1. Screen: the 3,000 wallets that moved the most USDT in 7 days -> 2. Score them with the locked model -> 3. Give each listed wallet a random salt -> 4. Hash the entries into one Merkle root -> 5. Publish the root and stamp it on Bitcoin -> 6. Reveal an entry only if Tether freezes the wallet

**Numbers:**

- The rules were locked on 5 December 2026; the lock's stamp is in Bitcoin block 978,902: `progress.md`, section 8.
- The daily screen keeps 3,000 wallets a day: `docs/analysis-lock.md`, section 6.
- The steps to a fair test (the cut at the public vote, our cleaning, matched comparison wallets, capped batch weights, seven days before the vote) move the benchmark's AUROC from 0.947 to 0.871: `reports/tables.md`, Table 2.

**Say:** None of the parts is new on its own; what is new is the combination, and a test that it changes the answer. One: we stop the data one hour before the public vote, compare with wallets active at the same moment, and count wrong warnings at the network's real scale. On the published benchmark, these steps together move AUROC from 0.947 to 0.871. Two: the rules were locked and stamped on Bitcoin before any Test score existed, on 5 December 2026, in block 978,902. Three: each daily list is sealed before anyone can check it. Every listed wallet gets a random salt, the entries are hashed into one Merkle root, and the root is published and stamped on Bitcoin. An entry is revealed only if Tether freezes that wallet.

## S7. Tech architecture

**Message:** FrostLine is working software in layers, from public sources to a dashboard, with automated checks at every layer.

**On the slide:** the layered flowchart below, with its bottom bar; only parts that are built.

**Flowchart** (left to right, one column per layer):

![Flowchart: the tech architecture in layers](figures/s07-architecture.svg)

1. Public sources: TronGrid, BigQuery, sanctions lists and court labels, the benchmark -> 2. Ingest and store: a daily quota guard, a byte cap on every query, append-only raw files, SHA-256 fingerprints -> 3. Pipeline: Dagster runs 20 steps with 24 blocking checks, in Polars -> 4. Models: LightGBM, scikit-learn and PyTorch, tracked in MLflow -> 5. Lock and daily lists: the analysis lock, the daily job, the Merkle seal, OpenTimestamps on Bitcoin -> 6. Serve and show: a read-only FastAPI service, a live service, and a React dashboard of six pages, with three AI agents that run on the laptop and a person who approves each note

Bottom bar: checks at every layer: 472 automated tests, Ruff, pre-commit hooks and GitHub Actions.

**Numbers:**

- 20 pipeline steps and 24 blocking checks: `pipelines/definitions.py`; interim report, section 3.7.
- Six dashboard pages: `progress.md`, section 4 (PK8) and section 10 (11 December).
- 472 automated tests: `uv run pytest` on `main`, 11 December 2026 (`progress.md`, section 10).
- Three AI agents (Fact finder, Doubter, Writer) on a Qwen model run by Ollama on the laptop: interim report, section 3.7.

**Say:** This is the system as built, in layers from left to right. Public sources come in through two guarded clients: TronGrid within a daily call quota, and BigQuery, where every query is sized first and capped at that size. Raw files are only ever appended to, and every file is fingerprinted. Dagster runs the pipeline's 20 steps, with 24 blocking checks that stop the run when one fails. Models are fitted with LightGBM, scikit-learn and PyTorch and tracked in MLflow. The lock and the daily job seal and stamp each list. A read-only API and a live service feed a dashboard of six pages, where three AI agents, run on the laptop, draft a short note on a frozen wallet's case, and a person approves it. 472 automated tests run on every change.

## S8. Data and formulation

**Message:** Public data only, a label that is the issuer's decision, and time kept strictly in order, with the rules locked before the Test.

**On the slide:**

- Left, as icons with short labels: freeze, release and vote events (TronGrid) · 22,186,484 USDT transfers, January 2024 to October 2026 (BigQuery) · four dated sanctions lists and court labels · the published benchmark · 15 service contracts (list F)
- Right: the timeline flowchart below
- One line: The label is a freeze: the issuer's decision. Data stop one hour before the public vote. 14 leakage checks pass.

**Flowchart** (left to right, a timeline):

![Flowchart: the timeline from Learn to the live lists](figures/s08-timeline.svg)

1. Learn: 1 July 2024 to 30 September 2025 -> 2. Tune: 1 October to 31 December 2025 -> 3. Analysis lock: 5 December 2026, Bitcoin block 978,902 -> 4. Test: 1 January to 31 October 2026, scored once -> 5. Held-out days: 1 November to 4 December 2026, scored once -> 6. Live lists: from 5 December 2026

**Numbers:**

- 22,186,484 USDT transfers in 34 monthly files, January 2024 to October 2026: `progress.md`, section 3 (P3); interim report, section 3.1.
- The four dated lists: OFAC (US), UK, EU and Israel's NBCTF; 640 wallets named in Taiwanese court labels; the benchmark's 7,212 frozen and 9,249 normal wallets; list F, 15 service contracts (10 swap, 5 bridge): interim report, section 3.1; `reports/tables.md`, Tables 9 and 10.
- The split dates: interim report, section 3.6 ("Data splits"); the held-out days: `reports/tables.md`, Table 15.
- The lock and its block: `progress.md`, section 8.
- 14 leakage checks, L1 to L14, all passing: `progress.md`, section 3 (P4); interim report, section 3.6.

**Say:** We use five kinds of public data: Tether's freeze, release and vote events from TronGrid; 22,186,484 USDT transfers from Google BigQuery's public copy of TRON; four dated sanctions lists and a set of court labels; the published benchmark; and a short list of service contracts. The label is a freeze, which is the issuer's decision, not a finding of crime. Time is kept strictly in order. Models learn on July 2024 to September 2025; the last quarter of 2025 chooses the model and its warning line; then the rules were locked on 5 December 2026. Only then were the Test months, January to October 2026, scored, once. The held-out days were scored once after that, and the live lists run from 5 December. Fourteen leakage checks guard every step.

## S9. The verdict

**Message:** The signal is real, but it does not beat simple rules, and the verdict was fixed before testing.

**On the slide:**

- The verdict, as a large quote: "It is real, but no better than a checklist."
- 0.851 against 0.753: AUROC 7 days before the vote, our model against the strongest single number
- 17 against 14: public votes caught early in the Test months
- 4.4 in 1,000: right warnings, at the line for 1,000 warnings a month
- The four checks: Real, passed · Better, not passed · Useful, not passed · Strong, not passed

**Numbers:**

- The verdict, one of six sentences fixed before the Test: `reports/tables.md`, Table 4 (`reports/p5_test.json`); `docs/analysis-lock.md`, section 9.
- AUROC against Set B at 7 days: our model 0.851 (0.832 to 0.869); the strongest single number 0.753 (0.726 to 0.778): Tables 4 and 5.
- Early catches: 17 for our model against 14 for the strongest single number; the difference, 3.0 (-13.0 to 19.0), could be zero: Table 4.
- Per 1,000 warnings at the line for 1,000 a month: 4.4 (2.5 to 8.3) right, 1.5 (0.6 to 3.3) early, 995.6 (991.7 to 997.5) wrong: Table 6; `reports/slide_inputs.md`, slide 5.
- 17 of 3,680 public votes in the Test months caught early, at least 7 days ahead: Table 7.

**Say:** Before the Test, we fixed four checks and six possible verdicts. Real: seven days before the vote, our model ranks later-frozen wallets above matched comparison wallets with an AUROC of 0.851, against 0.753 for the strongest single number. That check passes. Better: our model caught 17 public votes early, the strongest single number 14; the difference could be zero, so that check fails. Useful: at the network's real scale, only 4.4 of every 1,000 warnings were right, and the check of net benefit fails. Strong: it fails the robustness checks fixed in the lock, and holds in none of the four Test quarters on its own. So the verdict, chosen from the six before testing, is: it is real, but no better than a checklist. We report it as it is.

## S10. Insights

**Message:** Three findings stand out: later-frozen wallets show known red flags, most of their money cannot be followed to an exchange, and the days nobody had looked at tell the same story as the Test.

**On the slide:** three columns, each with one big number, one line and one small chart.

1. **4.24**, the odds ratio: 57.5% of later-frozen wallets had many counterparties over 30 days, against 24.2% of matched wallets. Chart: three pairs of bars, later-frozen against matched (Set B): many transfers a day, 47.5% against 22.4%; many transfers in one hour, 37.3% against 15.4%; many counterparties, 57.5% against 24.2%.
2. **0.2% to 25.0%** of the USDT sent out before the vote appears to reach a service labelled as an exchange. Chart: one bar of 100%, split into 0.2% (lower bound), 24.8% more (upper bound) and 75.0% unlabelled.
3. **2 of 61** public votes on the held-out days were caught early. Chart: the 61 votes as one bar: 2 caught early, 46 missed though scored, 2 set aside (not enough history), 11 not active.

![Charts: the three insights](figures/s10-insights.svg)

**Numbers:**

- The three red flags, measured 7 days before the vote; "many" means above the 90th percentile of the comparison wallets in the Learn months. Transfers per day in 7 days: 47.5% against 22.4%, odds ratio 3.13 (2.51 to 3.93). Most transfers in one clock hour in 7 days: 37.3% against 15.4%, odds ratio 3.27 (2.57 to 4.15). Distinct counterparties in 30 days: 57.5% against 24.2%, odds ratio 4.24 (3.43 to 5.17): `reports/tables.md`, Table 12 (`reports/p8_networks.json`); `src/frostline/evaluate/networks.py`.
- The money trail, Test months, 3,065 later-frozen wallets: by value, 0.2% (lower) to 25.0% (upper) appears to reach a service labelled as an exchange; 75.0% goes to wallets with no label. What the chain cannot say: country, owner, payout, or whether a deposit was paid out: `reports/tables.md`, Table 13 (`reports/p8_offramp.json`).
- The held-out days, 1 November to 4 December 2026, scored once after the lock: 61 public votes judged; 2 caught early; 46 missed though scored; 2 set aside; 11 not active; 0.6 (0.0 to 5.0) right per 1,000 judged warnings; median lead time 16.6 days: `reports/tables.md`, Table 15 (`reports/p5_heldout.json`); `reports/slide_inputs.md`, slide 11.

**Say:** Three findings stand out. First, red flags. Seven days before the vote, 57.5 percent of later-frozen wallets had dealt with many counterparties over the past 30 days, against 24.2 percent of matched wallets: an odds ratio of 4.24. Bursts of transfers show the same pattern. Second, the money trail. Of the USDT these wallets sent out before the vote, between 0.2 and 25 percent appears to reach a service labelled as an exchange; three quarters goes to wallets with no label, so the chain alone cannot say where it ends. Third, the days nobody had looked at. On the held-out days, scored once after the lock, 2 of 61 public votes were caught early. The counts are small, but they tell the same story as the Test.

## S11. Where it stands

**Message:** The study is done and the system runs; one sealed list a day runs to 14 December, the rerun from raw found a close call, and the final report is left.

**On the slide:**

- The timeline flowchart below: done, running, left
- The live lists, exactly: no list on 5, 6, 7, 8, 9 and 10 December; the list of 11 December sealed with 18 wallets; its Bitcoin block pending
- One line: the rerun from raw reproduced the data steps; retrained on a second laptop, the neural network would be kept over LightGBM (exploratory)

**Flowchart** (left to right, a timeline):

![Flowchart: where the project stands](figures/s11-status.svg)

1. Done: registry and benchmark re-test (1 and 2 December) -> 2. Done: the lock and the Test step (5 December) -> 3. Done: networks, off-ramps, held-out check, rerun from raw (10 December) -> 4. Done: dashboard of six pages (11 December) -> 5. Running: one sealed list a day, to 14 December -> 6. Left: last checks (13 and 14 December), this talk (15 December), the final report, and each list judged after 30 days

**Numbers:**

- Registry and lists done 1 December; benchmark re-test 2 December: `progress.md`, section 3 (P1, P2).
- Lock recorded 5 December 2026, 14:44 UTC; Test step run the same day: `progress.md`, sections 3 (P5) and 8.
- Networks and off-ramps on the Test months, the held-out check, and the rerun from raw on 10 December: `progress.md`, section 3 (P8) and section 10 (10 December).
- Dashboard of six pages, 11 December: `progress.md`, section 4 (PK8).
- The live lists: no list on 5, 6, 7, 8, 9 and 10 December; the list of 11 December published with 18 wallets, its Bitcoin block pending: `reports/tables.md`, Table 14 (`trial/2026-12-11/root.json`); `progress.md`, section 8. A day without a published root is a day without a list, never filled in later.
- The rerun from raw (10 December): every data step reproduced, and LightGBM gave the same results on the Tune months; retrained on a second laptop, the neural network had 15 right warnings in the Tune replay instead of 11, so the locked rule would keep it in place of LightGBM (12), and the Test step then refuses, as the lock requires. Exploratory; the Test results stand as scored with the locked model files: `reports/p13_rerun.json`; `progress.md`, section 10 (10 December, 17:55 UTC).
- Final report after the presentation: `progress.md`, section 4 (K8).

**Say:** Where the project stands. Done: the freeze registry and the benchmark re-test, the lock and the Test step on 5 December, the network and money-trail studies and the held-out check on 10 December, and the dashboard. Running: one sealed list a day until 14 December. There was no list from 5 to 10 December, for reasons logged each day, and a day without a list is never filled in later. The list of 11 December was sealed with 18 wallets. We also reran the pipeline from raw data on a second laptop. Every data step reproduced; but retrained there, the neural network would have been kept in place of LightGBM, so the choice on the Tune months was close. That result is exploratory, and the Test results stand. Left: the last checks, this talk and the final report.

## S12. Live demo

**Message:** The dashboard shows FrostLine working, live on TRON.

**On the slide:**

- Title: Live demo
- One line: The dashboard, live on TRON: six pages, read-only
- An illustration of a dark dashboard screen

**The six pages:** Live on TRON (transfers and the freeze watch as they happen) · Before the vote · The honest count · Does it hold up? · The live trial (the sealed lists) · The verdict.

**Numbers:** six pages: `progress.md`, section 4 (PK8) and section 10 (11 December, 06:28 UTC). The demo runs from a standby laptop with its own TronGrid key (PK8).

**Say:** Now the live demo. The dashboard reads only stored results and the live chain, and it never shows a score for a wallet that Tether has not frozen. It has six pages: Live on TRON, with transfers and the freeze watch as they happen; Before the vote; The honest count; Does it hold up?; The live trial, with the sealed lists; and The verdict.

## S13. Limits and fair use

**Message:** FrostLine keeps three rules of fair use, and its limits are stated plainly.

**On the slide:**

- A freeze is the issuer's decision, not a finding of crime
- No score for any wallet never frozen; list entries stay sealed
- The label is a mix: 89.4% of frozen wallets are on none of the four public lists
- Precision is a lower bound; the held-out counts are small
- The live lists are a demonstration of the method, not a trial

**Numbers:**

- 89.4% of the 9,372 ever-frozen wallets are on none of the four public lists: `reports/tables.md`, Table 9.
- Precision measured this way is a lower bound: some wallets not frozen at the time may be frozen later: `reports/tables.md`, Table 6; `docs/analysis-lock.md`, section 9.
- With the Test verdict, the lists are shown as a demonstration of the method, not a trial: `reports/tables.md`, Table 14.
- One TronGrid key reads about 3,000 wallets a day: `docs/analysis-lock.md`, section 6.

**Say:** Three rules held throughout. A freeze is the issuer's decision, not a finding of crime, and we describe wallets only by what is public about them. No score is shown for a wallet that was never frozen: list entries stay sealed unless Tether freezes the wallet. And no wallet is tied to a person. The limits are real. The label mixes very different kinds of freeze: 89.4 percent of frozen wallets are on none of the four public lists we checked. Precision is a lower bound, since some warned wallets may still be frozen later. The held-out counts are small. One TronGrid key reads only about 3,000 wallets a day. And the live lists are a demonstration of the method, not a trial.

## S14. Thank You

**Message:** The talk ends.

**On the slide:** only the words "Thank You". Nothing else.

**Numbers:** none.

**Say:** Thank you. We are glad to take your questions.

# Part B. Background for NotebookLM

Every term the slides use, in plain words.

- **USDT (Tether USD):** a stablecoin, a crypto token whose issuer aims to keep it worth one US dollar.
- **Tether:** the company that issues USDT. It is the issuer, so it decides which wallets to freeze.
- **TRON:** a public blockchain. USDT is one of the tokens that move on it, and every transfer is recorded on a ledger anyone can read. The ledger shows how USDT moves between wallets, not who controls them.
- **Wallet:** an address on the blockchain that holds and sends tokens. This deck shows no wallet address.
- **Freeze:** Tether adds a wallet to the blacklist of its USDT contract, so the wallet's USDT can no longer move. A freeze is the issuer's decision, not a finding of crime. A frozen wallet can later be released, or its balance destroyed.
- **Issuer:** the company that creates a token and controls its contract; for USDT, Tether.
- **Public vote:** on TRON, Tether's freezes go through a wallet that needs two of three key holders. One proposes the freeze, which is public on the chain, a second confirms it, and the freeze is then carried out. FrostLine stops its data one hour before this vote.
- **Later-frozen wallet:** a wallet that Tether froze after the moment at which it is observed.
- **Comparison wallets, Set A and Set B:** wallets not frozen at that time. Set A is drawn from all wallets active at the same moment and weighted to the network's real mix; Set B is a smaller set matched on activity and size.
- **Feature:** a number computed from a wallet's public history up to the moment it is scored, for example its transfers per day. FrostLine uses 87.
- **Learn, Tune, Test:** three periods of time, in order. Models learn on the Learn months (July 2024 to September 2025); the Tune months (October to December 2025) choose the model, the warning line and the daily screen; the Test months (January to October 2026) are scored once, after the rules are locked.
- **Held-out days:** 1 November to 4 December 2026, kept untouched until after the lock and then scored once.
- **Leakage:** when information from the future, such as the freeze itself, slips into what a model learns from. It makes results look better than they are. FrostLine has 14 automated leakage checks.
- **The analysis lock:** a document that fixes the model, the warning line, the checks and the possible verdicts before any Test result exists. Its fingerprint was stamped on Bitcoin on 5 December 2026.
- **Warning line:** the score above which a wallet is warned, set for about 1,000 warnings a month network-wide.
- **Right, early and wrong warnings:** a warning is right when the wallet's public vote comes within the 30 days after it, early when that vote comes at least 7 days after it, and wrong otherwise.
- **AUROC:** the chance that the model ranks a random later-frozen wallet above a random comparison wallet. 0.5 is a coin toss; 1.0 is perfect.
- **The strongest single number:** the one feature that, alone, best separates the two groups; a simple rule to beat.
- **Checklist:** simple rules of thumb (red flags), each with a fixed cut-off, used as a second simple rule to beat.
- **The four checks and six verdicts:** Real, Better, Useful and Strong, fixed in the lock with six possible verdict sentences. FrostLine's verdict: "It is real, but no better than a checklist."
- **Red flag:** a pattern that public guidance links to misuse of virtual assets, such as many counterparties or bursts of transfers. FrostLine maps its red flags to the FATF's list of indicators.
- **Odds ratio:** how much more common a pattern is in one group than in another; above 1 means more common in later-frozen wallets.
- **Off-ramp:** a place where crypto can be turned into ordinary money, such as an exchange.
- **List F:** FrostLine's short list of 15 service contracts (10 swap, 5 bridge), each from the service's own documentation.
- **Sanctions lists:** public lists of addresses named by authorities: OFAC (US), the UK, the EU, and Israel's NBCTF.
- **Merkle root:** one short fingerprint made by hashing many entries together, two at a time. It seals a whole list: any change to any entry changes the root, and one entry can later be proven without showing the others.
- **Salt:** a random value added to each list entry before hashing, so that nobody can test guesses against the published root.
- **SHA-256:** a standard way to compute a fixed-length fingerprint of a file.
- **OpenTimestamps:** a free public service that writes a fingerprint into the Bitcoin blockchain, proving that a file existed at that time.
- **Bitcoin block:** a batch of Bitcoin transactions, numbered in order; a fingerprint in block 978,902 existed when that block was made.
- **BigQuery:** Google's service for querying very large tables; it holds a public copy of the TRON blockchain, used within its free monthly tier.
- **TronGrid:** a public service that lets programs read the TRON blockchain; used with a daily call limit.
- **LightGBM:** a model made of many small decision trees, each correcting the errors of those before; FrostLine's kept model.
- **Logistic regression:** a simple model that adds up weighted features into one score.
- **Neural network (MLP):** a model of layers of simple units; FrostLine's has two hidden layers.
- **GraphSAGE:** a neural network that learns from linked wallets; tried before the lock and not kept.
- **Dagster:** a tool that runs a chain of data steps in the right order and stops when a check fails.
- **MLflow:** a record of every training run.
- **FastAPI:** a library for a fixed way for programs to ask for data; FrostLine's serves results read-only.
- **React dashboard:** the web pages that show FrostLine's results and live data.
- **AI agents:** three small programs built on a language model (Qwen, run on the laptop by Ollama) that write a short note on a frozen wallet's case from its dated public facts; a person approves each note, and the note never gives a score.
- **The rerun from raw:** running every step again from the raw data, on another laptop, to see whether the same files come out.
