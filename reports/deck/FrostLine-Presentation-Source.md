# FrostLine Presentation Source

**FrostLine: Early Warning of Issuer Freezes of USDT Wallets on TRON**

AI in Finance (MAIB AI 217) · Master of Artificial Intelligence in Business · Group 2 · Final presentation, 15 December 2026

This document is the one source for the slide deck of FrostLine's final presentation: 15 minutes, for classmates and faculty who do not know the project. **Part A** is the slide plan: one section for each slide, S1 to S14, in the order of the talk. Each section gives the slide's message in one sentence, what goes on the slide, the numbers it uses with the file each comes from, its flowchart where it has one (drawn, and written as numbered steps), and what the speaker says (about one minute). **Part B** explains every term the slides use. Copy every number, name and label exactly as written here, and add no number, name or claim that is not here. A slide shows only what its "On the slide" list gives: few words, and only the most important numbers. The other numbers under "Numbers" back the answers and stay off the slide.

The talk has three parts: the problem and the system (S2 to S6); the study and its results (S7 to S10); where it stands, the live demo and the limits (S11 to S13).

Every result in this deck carries one sentence: **A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.**

Where the numbers come from: the project's repository, branch `main`, on 12 December 2026. `reports/tables.md` (Tables 1 to 15, each read from a report in `reports/`), `reports/slide_inputs.md`, `docs/analysis-lock.md` (the analysis lock), the interim report `submission-2/FrostLine_Submission2_Interim_Report.tex`, and `progress.md` (sections 3, 4, 8 and 10).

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

**Say:** Hello everyone. We are Group 2, and our project is FrostLine: early warning of issuer freezes of USDT wallets on TRON. USDT is a stablecoin issued by Tether and meant to be worth one US dollar. It moves on several blockchains, TRON among them, where every transfer is public. Tether can freeze a wallet, so that its USDT can no longer move. We asked one question: using only public data, can the wallets that Tether later freezes be told apart from comparable wallets before the freeze, and how early? In the next fifteen minutes we show the system we built to answer it, how we tested it honestly, what we found, and the system running live.

## S2. The problem

**Message:** Freezes come after the money has moved, so a warning helps only if it comes earlier and is tested honestly.

**On the slide:**

- Title: Freezes come after the money has moved
- The big number: US$721M of US$808M
- Under it: had already left 151 wallets before Tether froze them (June 2025; BlockSec, 2025)
- A freeze is the issuer's decision; on TRON, a public vote comes just before it
- Our question: can these wallets be told apart earlier, from public data alone?
- The picture: a wallet whose money leaves for other wallets; the same wallet, later, frozen; and a timeline under it: money leaves, then the public vote, then the freeze

**Numbers:**

- US$721 million of the US$808 million received by 151 wallets frozen in June 2025 had left them before the freeze: BlockSec (2025), as cited in the interim report (`submission-2/FrostLine_Submission2_Interim_Report.tex`, section 1.2, "Motivation and problem statement").

**Say:** A freeze is the issuer's own decision. Tether adds a wallet to a blacklist in its USDT contract, and the wallet's USDT can no longer move. On TRON, a freeze goes through a wallet that needs two of Tether's three key holders: one proposes it, in public on the chain, and a second confirms it. We call that proposal the public vote. The difficulty is timing. BlockSec followed 151 wallets frozen in June 2025: of the 808 million US dollars they had received, 721 million had already left before the freeze. A warning helps only if it comes earlier. The tools that already try to warn are evaluated in ways that can make a weak signal look strong. That is the problem FrostLine takes on.

## S3. Our solution

**Message:** FrostLine goes from public data to one sealed warning list a day, tested once under rules fixed in advance, with each warning checked thirty days later.

**On the slide:** the title, "From public data to a warning list, checked later", and the flowchart below; nothing else.

**Flowchart** (left to right):

![Flowchart: our solution, from public data to a warning list checked later](figures/solution.svg)

1. Public data: freezes, votes and USDT transfers -> 2. Freeze registry: every freeze and its public vote -> 3. Fair comparison: matched wallets at the same moment, only data public then -> 4. Learn and tune: models compared, LightGBM kept, rules locked -> 5. Test once: the Test months scored once -> 6. Daily sealed list: each warning checked 30 days later

**Numbers:**

- LightGBM, the model kept on the Tune months: `reports/tables.md`, Table 3 (`reports/p5_tune.json`).
- A warning is right when the wallet's public vote comes within the 30 days after it: `reports/tables.md`, Tables 6 and 7.

**Say:** FrostLine works in six steps. First, it reads public data: Tether's freeze and vote events, and the USDT transfers of the wallets we study. Second, it builds a registry of every freeze and the public vote before it. Third, it makes the comparison fair: each later-frozen wallet is observed at fixed moments before its vote, beside comparison wallets active at that same moment, using only what was public then. Fourth, models learn on the Learn months and are compared on the Tune months; LightGBM was kept, and then every rule was locked. Fifth, the Test months were scored once. Sixth, the locked model writes one sealed warning list a day, and each warning is checked thirty days later.

## S4. What is new

**Message:** No part is new on its own; the combination is, and tested this way a published benchmark's score falls.

**On the slide:**

- Title: The combination is new, and it changes the answer
- Three cards: An honest test: data cut before the vote; matched wallets; wrong warnings counted at real scale · Locked in advance: rules fixed before any Test score; the lock file stamped on Bitcoin · Sealed daily lists: sealed before the outcome is known; each warning judged 30 days later
- One number, under the cards: 0.965 → 0.871: a published benchmark's AUROC: as reported, then 7 days before the vote, against matched wallets
- Beside it, one line: We found no published tool that does all of these.
- Below: a small flowchart, "How each day's list is sealed"

**Flowchart** (left to right): how each day's list is sealed and stamped on Bitcoin before the outcome is known.

![Flowchart: how a daily list is sealed and stamped on Bitcoin](figures/sealing.svg)

1. Screen: the wallets that moved the most USDT in 7 days -> 2. Score: with the locked model -> 3. Salt: a random value for each entry -> 4. Merkle root: one fingerprint for the whole list -> 5. Stamp: the root published and stamped on Bitcoin -> 6. Reveal: an entry only if Tether freezes the wallet

**Numbers:**

- The published benchmark's AUROC: 0.965 as its authors report it and as we rebuilt it (0.9653); 0.871 (0.8712) when tested seven days before the public vote against matched comparison wallets, one change at a time: `reports/tables.md`, Tables 1 and 2 (`reports/p2_benchmark.json`, `reports/p5_waterfall.json`); interim report, abstract and section 4.2. Most of the fall comes from the matched wallets: 0.9602 with Set A as the comparison, 0.8822 with Set B (Table 2).
- The rules were locked on 5 December 2026 at 14:44 UTC, before any Test score: `progress.md`, section 8, and section 10 (5 December, evening). The Test result was committed at 15:30 UTC (`a02ab8d`). The lock file's Bitcoin time stamp is in block 978,902, made at 15:56 UTC the same day (mempool.space and blockstream.info, read 12 December 2026). So say "locked before any Test score" and "stamped on Bitcoin the same day", never "stamped before".

**Say:** No part of FrostLine is new on its own; what is new is the combination, and a test showing that it changes the answer. First, an honest test: data stop before the public vote, comparison wallets are matched, and wrong warnings are counted at the network's real scale. Seven days before the vote, against matched wallets, a published benchmark's score falls from 0.965 to 0.871. Second, the rules were locked before any Test score existed, and the lock file was stamped on Bitcoin the same day. Third, each daily list is sealed before its outcome is known: each entry gets a random salt, the entries are hashed into one Merkle root, and the root is published and stamped on Bitcoin. An entry is revealed only if Tether freezes that wallet. We found no published tool that does all of these.

## S5. Tech architecture

**Message:** FrostLine is working software, from public sources to a live dashboard, with automated checks on every change.

**On the slide:** the title, "Working software, end to end", and the architecture diagram below: five layers from left to right, each a panel with four components and the tool that runs each, with arrows between the layers, the live path under them and a bar of the checks. Only parts that are built.

**Flowchart** (left to right, one column per layer):

![Architecture: five layers from public sources to the dashboard](figures/architecture.svg)

1. Data sources (Public and free): TRON blockchain (TronGrid API); USDT transfers (Google BigQuery); Sanctions lists (OFAC, UK, EU, NBCTF); Benchmark data (Zenodo) -> 2. Ingest and store (Inside free quotas): Guarded clients (Quota guard, byte cap); Raw files (Append-only; JSON lines, Parquet); Data checks (Pandera); Fingerprints (SHA-256 manifest) -> 3. Pipeline (Run by Dagster): Freeze registry (Every freeze and vote); Clean and match (Polars); Features (Leakage checks); Models (LightGBM, PyTorch, scikit-learn; MLflow) -> 4. Lock and lists (Fixed, sealed, stamped): Analysis lock (Before the Test); Daily list job (Screen and score); Merkle seal (Salted entries); Bitcoin stamp (OpenTimestamps) -> 5. Serve and show (Results and live data): API (FastAPI); Live service (Server-Sent Events); Dashboard (React, TypeScript); AI case notes (LangGraph agents, Qwen on Ollama; a person approves)

Under the layers, a dashed line from layer 2 (Guarded clients) to layer 5 (Live service): "Live path: votes, freezes and transfer counts go straight to the dashboard". At the bottom, one bar: "Checks on every change: pytest · Ruff · pre-commit hooks · GitHub Actions CI · pinned lock files".

**Numbers:** none. **Sources:** interim report, section 3.8 ("System architecture"), its figure and its table of tools. The report draws the same system in seven layers; here its pipeline and models are one, and its serving and presentation one. The live path: the caption of that figure, and `src/frostline/live/service.py`. The tools: `pyproject.toml`; `dashboard/package.json`; `pipelines/definitions.py`; `src/frostline/ai/notes.py`; `.github/workflows/ci.yml`; the dashboard: `progress.md`, section 10 (11 December, 06:28 UTC).

**Say:** This is the system as built, from left to right. Data comes from public sources: TRON through the TronGrid API, Google BigQuery's public copy of TRON, sanctions lists and the published benchmark. Guarded clients keep us inside the free quotas, and raw files are only appended to, checked and fingerprinted. Dagster runs the pipeline: the freeze registry, cleaning, matching, features and models, and it stops when a check fails. The lock fixes the rules, and a daily job seals each list. FastAPI serves the results to a React dashboard. A second, live path skips the pipeline: votes, freezes and transfer counts go straight to the dashboard. Three AI agents draft notes on frozen wallets, and a person approves each one. Automated tests check every change.

## S6. Data and formulation

**Message:** Public data only, a label that is the issuer's decision, and time kept strictly in order, with the rules locked before the Test was scored.

**On the slide:**

- Title: Public data, and time kept in order
- Five small cards: Freeze and vote events (TronGrid) · 22.2 million USDT transfers (BigQuery, Jan 2024 to Oct 2026) · Sanctions lists and court labels (OFAC, UK, EU, NBCTF; Taiwanese courts) · The published benchmark (Zenodo) · Swap and bridge contracts (list F)
- The timeline below, as one bar, with the lock marked on it ("Rules locked on 5 Dec 2026", "before any Test score; stamped on Bitcoin") and two brackets under it: "Used to build and tune the model" (Learn and Tune) and "Scored once, after the lock" (Test and the held-out days)
- One line: The label is a freeze: the issuer's decision. Only data public before the vote are used, under automated leakage checks.

**Flowchart** (a timeline, left to right):

![Timeline: Learn, Tune, Test, the held-out days and the live lists, with the lock](figures/timeline.svg)

1. Learn: July 2024 to September 2025 -> 2. Tune: October to December 2025 -> 3. Test: January to October 2026 -> 4. Held-out days: 1 November to 4 December 2026 -> 5. Live lists: 5 to 14 December 2026. The rules were locked on 5 December 2026, before any Test score, and the lock file is stamped on Bitcoin; the Test months and the held-out days were each scored once, after the lock.

**Numbers:**

- 22.2 million USDT transfers (22,186,484, in 34 monthly files, January 2024 to October 2026): interim report, abstract and sections 3.1 and 3.3; `progress.md`, section 3 (P3).
- The split dates: interim report, section 3.7 ("Time design, data splits and leakage control"); the held-out days: `reports/tables.md`, Table 15.
- The lock, 5 December 2026, and its Bitcoin stamp: `progress.md`, section 8; the times are in S4. The live lists run to 14 December: `progress.md`, section 4 (K1).

**Say:** We use five kinds of public data: Tether's freeze, release and vote events from TronGrid; 22.2 million USDT transfers from Google BigQuery's public copy of TRON; dated sanctions lists and court labels; the published benchmark; and a short list of swap and bridge contracts. The label is a freeze, which is the issuer's decision, not a finding of crime. Time is kept strictly in order. Models learn on data from July 2024 to September 2025, and the last quarter of 2025 tunes them. On 5 December 2026 the rules were locked. Only then were the Test months, January to October 2026, scored, once; the held-out days followed, also once. The daily lists run from the lock to 14 December. Automated leakage checks stop the pipeline if anything from the future slips in.

## S7. The literature review

**Message:** Our review of 37 works in six strands shows that what is missing is an honest evaluation, more than a new model.

**On the slide:**

- Title: 37 works, six strands, one gap
- In the centre: 37 works
- Six tiles around it: Monitoring and blockchain forensics · TRON and stablecoins · Freezes as enforcement · Early warning of frozen wallets · Honest evaluation of machine learning · Planted transfers, manipulation and sealing
- The gap, in one bold line: no test, under rules fixed in advance, of whether a warning before the public vote is useful at the network's real scale

**The six strands** (interim report, section 2): from transaction monitoring to blockchain forensics; TRON and stablecoins in the literature; stablecoin freezes as an enforcement instrument; early warning of frozen and flagged wallets; honest evaluation of machine learning; planted transfers, manipulation, AI assistance and sealing.

**Works the talk may name** (as the interim report describes them): Axelsson (2000), the base-rate fallacy: when the event is rare, most alarms are wrong. Weber et al. (2019), the Elliptic data: a reference benchmark for machine learning on blockchain transactions. Pendlebury et al. (2019), TESSERACT: evaluation that keeps time in order. BlockSec (2025): funds leave before freezes. Muhammad et al. (2026): the Early Detection benchmark of issuer-freeze labels. Gracia (2026): forecasts sealed on Bitcoin.

**Numbers:** 37 works in six strands: interim report, section 2 ("Literature Survey"): 29 read in full or in the parts that matter, 7 from their summaries, and one industry report that could not be read. The gap: interim report, section 2.8 ("Synthesis and research gap").

**Say:** Before the results: what do others already know? Our review covers 37 works in six strands: transaction monitoring and blockchain forensics; TRON and stablecoins; stablecoin freezes as an enforcement tool; early warning of frozen and flagged wallets; honest evaluation of machine learning; and planted transfers, manipulation and sealed forecasts. Three lessons shaped FrostLine. Tree-based models are hard to beat on tables of blockchain activity. Results look better than they are when future information leaks into training or testing. And when the event is rare, most warnings are wrong, so wrong warnings must be counted at the real scale. What we did not find is a test, under rules fixed in advance, of whether a warning before the public vote is useful at the network's real scale. That missing evaluation is the gap FrostLine fills.

## S8. The research questions

**Message:** Five questions, unchanged since the proposal, all answered on the Test months under rules locked in advance.

**On the slide:** the title, "Five questions, all answered on the Test months", and five numbered cards, each with its question in one line and its short answer.

- RQ1. How different are later-frozen wallets before the freeze? Different: clearly, on most features
- RQ2. How early do the differences show? Early: already 90 days before the vote
- RQ3. Do they match documented red flags? Partly: bursts of transfers, many counterparties
- RQ4. How much of the signal is sanctions? Little: at most about 1 in 10 frozen wallets is on a public list
- RQ5. How much value reaches an apparent off-ramp? Unclear: three quarters goes to wallets with no label

**The five questions in full** (interim report, section 1.4):

- RQ1. How different, before the freeze, is the observable activity of later-frozen wallets from that of comparable unfrozen wallets?
- RQ2. How early before a freeze, if at all, do those differences show up?
- RQ3. What groups or network structures do frozen wallets form, and do any of them match documented red flags?
- RQ4. How much of the "frozen" signal reflects sanctions-driven freezes rather than fraud or laundering, and how does that affect any conclusion?
- RQ5. What share of value reaches an apparent off-ramp before a freeze, and what can and cannot on-chain data reveal about the cross-border leg?

**Numbers** (behind the short answers; they stay off the slide):

- RQ1: 76 of 87 features differ from Set B at 7 days before the vote, after false-discovery control at 5%: `reports/slide_inputs.md`, slide 6 (Table 8; `reports/p5_test.json`).
- RQ2: AUROC against Set B 0.849 (0.828 to 0.869) at 90 days and 0.851 (0.832 to 0.869) at 7 days before the vote: `reports/tables.md`, Table 5 (`reports/p5_test.json`).
- RQ3: 3 of 11 red flags are more common in later-frozen wallets than in Set B, with the whole 95% interval of the odds ratio above 1: transfers a day and transfers in one hour in the last 7 days (bursts), and counterparties in the last 30 days: `reports/tables.md`, Table 12 (`reports/p8_networks.json`).
- RQ4: 7.5% to 10.6% of the 9,372 ever-frozen wallets are matched to the four dated public lists: `reports/tables.md`, Table 9 (`reports/p6_freeze_types.json`).
- RQ5: by value, 75.0% of the USDT sent out before the vote goes to wallets with no label; 0.2% to 25.0% reaches a named swap or bridge contract of list F or a deposit-like wallet: `reports/tables.md`, Table 13 (`reports/p8_offramp.json`). List F names no exchange yet (Table 12, the note on A3).

**Say:** Our question splits into five research questions, unchanged since the proposal, and all five are answered on the Test months. One: before the freeze, later-frozen wallets are clearly different from matched wallets, on most of our features. Two: the difference shows early; the model separates them about as well 90 days before the public vote as 7 days before. Three: some documented red flags are more common in later-frozen wallets, namely bursts of transfers and dealing with many counterparties. Four: sanctions explain little of the label; at most about one in ten frozen wallets is on any of the four public lists we checked. Five: where the money ends is unclear; three quarters of what they send out goes to wallets with no label.

## S9. The verdict

**Message:** The signal is real, but it does not beat simple rules, and the verdict was fixed before testing.

**On the slide:**

- Title: The Test, scored once under the lock
- The verdict, as a large quote: "It is real, but no better than a checklist."
- Under it: One of six verdicts fixed before the Test
- Four cards, one for each check:
    - Real, passed: 0.851 vs 0.753: AUROC, our model against the strongest single number
    - Better, not passed: 17 vs 14: public votes caught early; the gap could be zero
    - Useful, not passed: 4.4 in 1,000: warnings right, at the network's real scale
    - Strong, not passed: did not hold: Real held in all robustness checks; Better in none

**Numbers:**

- The verdict, one of six sentences fixed before the Test: `reports/tables.md`, Table 4 (`reports/p5_test.json`); `docs/analysis-lock.md`, section 9. "The name stands for simple rules in general": interim report, section 4.5.
- AUROC against Set B, 7 days before the vote: our model 0.851 (0.832 to 0.869); the strongest single number 0.753 (0.726 to 0.778): Tables 4 and 5. In plain words, a later-frozen wallet ranks above a matched one 85 times in 100, against 75: interim report, section 4.5.
- Early catches in the Test months: 17 for our model against 14 for the strongest single number, a difference of 3.0 (-13.0 to 19.0) that could be zero; and 17 against 0 for the checklist, a difference of 17.0 (8.0 to 28.0). Check 2 needs the lower bound of both differences above zero: Table 4; `docs/analysis-lock.md`, section 8.
- Per 1,000 warnings at the line for 1,000 a month: 4.4 (2.5 to 8.3) right: Table 6; `reports/slide_inputs.md`, slide 5. Check 3 needs a net benefit above zero at a 4% threshold, that is, more than 40 right in 1,000: `docs/analysis-lock.md`, section 8; `src/frostline/evaluate/metrics.py`.
- Strong needs checks 1 and 2 to hold in the robustness checks of the lock. Check 1 held in all five variants and in all four Test quarters; check 2 held in none of them: Table 4 (`reports/p5_test.json`, check_4_strong); interim report, section 4.5.

**Say:** Before the Test, we fixed four checks and six possible verdicts. Real: seven days before the vote, our model ranks a later-frozen wallet above a matched one about 85 times in 100, against 75 for the strongest single number. That passes. Better: our model caught 17 public votes early. It beat the checklist, which caught none, but not the strongest single number, which caught 14, since that difference could be zero. That fails. Useful: at the network's real scale, 4.4 of every 1,000 warnings were right, and the check needed more than 40. Strong: in every robustness check, Real held but Better did not. So the verdict is the sentence fixed for this outcome: it is real, but no better than a checklist. Here, "checklist" stands for simple rules in general.

## S10. Insights

**Message:** Three findings stand out: later-frozen wallets show known red flags, most of the money they send out goes to wallets with no label, and on the held-out days, as on the Test, few votes were caught early.

**On the slide:** the title, "Three findings that stand out", and three columns, each with one big number, one line and one simple chart.

1. **57.5%** of later-frozen wallets had many counterparties in the past 30 days, against 24.2% of matched wallets. Chart: two bars, 57.5% and 24.2%.
2. **75.0%** of the USDT they sent out before the vote went to wallets with no label. Chart: one bar, 75.0% no label and 25.0% a named swap or bridge, or a deposit-like wallet.
3. **2 of 61** public votes on the held-out days were caught early, scored once after the lock. Chart: 61 dots, 2 of them lit.

![Charts: the three insights](figures/insights.svg)

**Numbers:**

- Many counterparties: distinct counterparties in the past 30 days above the 90th percentile of the comparison wallets in the Learn months, measured 7 days before the vote: 57.5% of later-frozen wallets against 24.2% of Set B; odds ratio 4.24 (3.43 to 5.17): `reports/tables.md`, Table 12 (`reports/p8_networks.json`); `src/frostline/evaluate/networks.py`.
- The money trail, Test months, 3,065 later-frozen wallets: by value, 75.0% to wallets with no label; 0.2% (lower bound) to 25.0% (upper bound) reaches a named swap or bridge contract of list F, directly or through a deposit-like wallet, or a deposit-like wallet whose onward destination is not named. What the chain cannot say: country, owner, payout, or whether a deposit was paid out: `reports/tables.md`, Table 13 (`reports/p8_offramp.json`); `src/frostline/evaluate/offramp.py`.
- The held-out days, 1 November to 4 December 2026, scored once after the lock: 61 public votes judged, 2 caught early: `reports/tables.md`, Table 15 (`reports/p5_heldout.json`); `reports/slide_inputs.md`, slide 11. On the Test, 17 of 3,680 public votes were caught early: Table 7.

**Say:** Three findings stand out. First, red flags. Seven days before the vote, 57.5 percent of later-frozen wallets had dealt with many counterparties over the past 30 days, against 24.2 percent of matched wallets, and bursts of transfers show the same pattern. Second, the money trail. Of the USDT these wallets sent out before the vote, three quarters went to wallets with no label at all, so the chain alone cannot say where it ended or who received it. Third, the held-out days. From 1 November to 4 December, pulled and scored once, after the lock, 2 of 61 public votes were caught early. The counts are small, but as on the Test, few votes were caught early.

## S11. Where it stands

**Message:** The study is done and the system runs; the daily sealed lists run to 14 December and are then judged, and the final report is left.

**On the slide:**

- Title: Done, running, still to do
- The timeline flowchart below
- One line: Live lists: publishing began on 11 December; none on 5 to 10 December, each day logged and never filled in later
- One line: Rerun from raw on a second laptop: the data steps reproduced; the model choice did not (exploratory; the Test results stand)

**Flowchart** (left to right, a timeline):

![Flowchart: where the project stands](figures/status.svg)

1. Done: data, registry and features (1 and 2 December) -> 2. Done: rules locked, Test scored (5 December) -> 3. Done: studies and checks: the held-out days and the rerun (10 December) -> 4. Done: the dashboard, six pages (11 December) -> 5. Running: daily sealed lists, one a day to 14 December, each judged after 30 days -> 6. To do: the final report, after the talk

**Numbers:**

- The finished steps, all in `progress.md`: the registry, 1 December, and the benchmark, the pull and the features, 2 December (section 3, P1 to P4); the lock, 5 December 2026 at 14:44 UTC, and the Test step the same day (sections 3, P5, and 8); networks, the money trail, the held-out check and the rerun, 10 December (sections 3, P8, and 10); the dashboard of six pages, 11 December (section 10, 06:28 UTC).
- The live lists: no list on 5, 6, 7, 8, 9 and 10 December; the list of 11 December published: `reports/tables.md`, Table 14 (`trial/2026-12-11/root.json`); `progress.md`, section 8.
- The rerun from raw (10 December): every data step reproduced, and LightGBM gave the same results on the Tune months; retrained on a second laptop, the neural network had 15 right warnings in the Tune replay instead of 11, so the locked rule would keep it in place of LightGBM (12), and the Test step then refuses, as the lock requires. Exploratory; the Test results stand as scored with the locked model files: `reports/p13_rerun.json`; `progress.md`, section 10 (10 December, 17:55 UTC).
- The final report after the presentation: `progress.md`, section 4 (K8).

**Say:** Done: the data, the freeze registry and the features by 2 December; the lock and the Test step on 5 December; the network and money-trail studies, the held-out check and a rerun from raw on 10 December; and the dashboard on 11 December. Running: the daily sealed lists. Publishing began on 11 December, the last day is 14 December, and each list is judged after 30 days. There was no list from 5 to 10 December, for reasons logged each day, and a day without a list is never filled in later. A rerun from raw data on a second laptop reproduced every data step, but retrained there, the neural network would have been kept instead of LightGBM: the model choice was close. That result is exploratory, and the Test results stand. Left: the final report.

## S12. Live demo

**Message:** The dashboard shows FrostLine working, live on TRON.

**On the slide:**

- Above the title: Live demo
- Title: The dashboard, live on TRON
- Six numbered tiles, one for each page, each with its name and one line: Live on TRON: USDT transfers and the freeze watch · Before the vote: how early the signal shows · The honest count: right and wrong warnings at real scale · Does it hold up?: a fair comparison, and planted payments · The live trial: the sealed daily lists, as a demonstration · The verdict: the four checks and the answer

**Numbers:** none. The six pages: `progress.md`, section 10 (11 December, 06:28 UTC). The trial page shows the lists' status, "demonstration", as the lock requires with this verdict (`docs/analysis-lock.md`, section 11).

**Say:** Now the live demo. The dashboard has six pages. Live on TRON shows USDT transfers and Tether's freeze votes as they happen. Before the vote shows how early the signal appears. The honest count shows right and wrong warnings at the network's real scale. Does it hold up? shows the fairness checks, and whether planted payments can push a wallet over the warning line. The live trial shows the sealed daily lists, as a demonstration of the method. The verdict shows the four checks and the answer. A score is never shown for a wallet that Tether has not frozen.

## S13. Limits and fair use

**Message:** FrostLine keeps clear rules of fair use, and its limits are stated plainly.

**On the slide:**

- Title: What FrostLine does not claim
- Fair use: A freeze is the issuer's decision, not a finding of crime · No score is shown for any wallet that was never frozen
- Limits: The label is a mix: 89.4% of frozen wallets are on none of the four public lists · Precision is a lower bound: some warned wallets may still be frozen later · The free API quota limits the daily screen · The live lists are a demonstration of the method, not a trial

**Numbers:**

- 89.4% of the 9,372 ever-frozen wallets are on none of the four public lists: `reports/tables.md`, Table 9.
- Precision measured this way is a lower bound: some wallets not frozen at the time may be frozen later: `reports/tables.md`, Table 6; `docs/analysis-lock.md`, section 9.
- The daily screen keeps 3,000 wallets because of the TronGrid calls a day it may use: `docs/analysis-lock.md`, section 6.
- With the Test verdict, the lists are shown as a demonstration of the method, not a trial: `reports/tables.md`, Table 14.

**Say:** Two rules held throughout. A freeze is the issuer's decision, not a finding of crime, and we describe wallets only by what is public about them. No score is shown for a wallet that was never frozen: list entries stay sealed unless Tether freezes the wallet, and no wallet is tied to a person. The limits are real. The label mixes very different kinds of freeze: 89.4 percent of frozen wallets are on none of the four public lists we checked. Precision is a lower bound, since some warned wallets may still be frozen later. The free TronGrid quota limits the daily screen to 3,000 wallets. And with this verdict, the live lists are a demonstration of the method, not a trial.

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
- **Public vote:** on TRON, Tether's freezes go through a wallet that needs two of three key holders. One proposes the freeze, which is public on the chain, a second confirms it, and the freeze is then carried out. The proposal is the public vote.
- **Freeze registry:** FrostLine's table of every wallet that was ever frozen or voted on, with the times of its public vote, freeze, release and destruction, built from TRON's public contract events.
- **Label:** what the model learns to recognise; here, that Tether later froze the wallet. It is the issuer's decision, not a finding of crime.
- **Later-frozen wallet:** a wallet that Tether froze after the moment at which it is observed.
- **Comparison wallets, matched wallets:** wallets not frozen at that time, observed at the same moment. Set A is drawn from all wallets active then and weighted to the network's real mix; Set B, the matched wallets, is a smaller set matched on activity and size.
- **The network's real scale (its real mix):** later-frozen wallets are very rare among all active wallets. FrostLine weights its comparison wallets back to the whole network, so right and wrong warnings are counted as they would fall there, not in a balanced sample.
- **Counterparty:** another wallet that a wallet sent USDT to, or received it from.
- **Feature:** a number computed from a wallet's public history up to the moment it is scored, for example its transfers per day. FrostLine computes 87.
- **Learn, Tune, Test:** three periods of time, in order. Models learn on the Learn months (July 2024 to September 2025); the Tune months (October to December 2025) choose the model, the warning line and the daily screen; the Test months (January to October 2026) are scored once, after the rules are locked.
- **Held-out days:** 1 November to 4 December 2026. Their transfers were pulled, and the locked model scored on them once, only after the lock.
- **Daily screen:** each day, the 3,000 wallets that moved the most USDT in the last 7 days; only these are read and scored.
- **Live lists (daily sealed lists):** planned as one list a day from the lock, 5 December 2026, to 14 December; publishing began on 11 December (S11). The locked model scores the screened wallets; the wallets it warns are sealed into a Merkle root, which is published and stamped on Bitcoin; an entry is revealed only if Tether freezes that wallet; and each warning is judged 30 days later. A day without a published root is a day without a list, never filled in later.
- **Leakage:** when information from the future, such as the freeze itself, slips into what a model learns from. It makes results look better than they are. FrostLine's leakage checks stop the pipeline when one fails.
- **The analysis lock:** a document that fixes the model, the warning line, the checks and the possible verdicts before any Test result exists. It was locked on 5 December 2026, and its fingerprint was stamped on Bitcoin the same day.
- **Warning line:** the score above which a wallet is warned, set for about 1,000 warnings a month network-wide.
- **Right and early warnings:** a warning is right when the wallet's public vote comes within the 30 days after it, and early when that vote comes at least 7 days after it.
- **Precision:** the share of warnings that were right.
- **AUROC:** the chance that the model ranks a random later-frozen wallet above a random comparison wallet. 0.5 is a coin toss; 1.0 is perfect; 0.851 means about 85 times in 100.
- **95% interval:** the range given in brackets after a number: how far it could move by chance. When the interval of a difference includes zero, the difference could be zero.
- **The published benchmark:** the data and code of Muhammad, Alsafi and Iqbal (2026), kept on Zenodo: TRON accounts labelled by Tether's freezes, with a reported AUROC of 0.965. FrostLine rebuilt it, then tested it seven days before the public vote against matched wallets: 0.871.
- **The strongest single number:** the one feature that, alone, best separates the two groups; a simple rule to beat.
- **Checklist:** simple rules of thumb (red flags), each with a fixed cut-off; with the strongest single number, one of the two simple rules the model must beat. On the Test the model beat the checklist (17 early catches against 0) but not the strongest single number (17 against 14, a difference that could be zero). The verdict is the sentence the lock fixed for check 2 failing against either rule, so it reads "no better than a checklist".
- **The four checks and six verdicts:** Real, Better, Useful and Strong, fixed in the lock with six possible verdict sentences. FrostLine's verdict: "It is real, but no better than a checklist."
- **Robustness checks:** the "Strong" check: checks 1 and 2 must also hold without released wallets, without listed wallets, without freeze batches of over 25 wallets, without balance features, on the Clean version (small inflows that a stranger could send removed), and in at least three of the four Test quarters. On the Test, check 1 held in all of these and check 2 in none.
- **Planted payments:** payments that anyone can send to any wallet. FrostLine tests whether such payments, added to a copy of the data, could push a wallet over the warning line.
- **Red flag:** a pattern that public guidance links to misuse of virtual assets, such as many counterparties or bursts of transfers. FrostLine maps its red flags to the FATF's list of indicators.
- **Odds ratio:** how much more common a pattern is in one group than in another; above 1 means more common in later-frozen wallets.
- **Off-ramp:** a place where crypto can be turned into ordinary money, such as an exchange.
- **Swap and bridge contracts (list F):** FrostLine's short list of 15 service contracts on TRON, 10 swaps (which trade one token for another) and 5 bridges (which move tokens to another blockchain), each from the service's own documentation. List F names no exchange yet.
- **Deposit-like wallet:** a wallet that sends at least 90% of a month's inflow on to one other wallet in that month, as an exchange's deposit addresses do.
- **Wallet with no label:** a wallet that received USDT and is neither a named swap or bridge of list F nor a deposit-like wallet. The chain shows the payment, but not what the wallet is.
- **Sanctions lists:** public lists of addresses named by authorities: OFAC (US), the UK, the EU, and Israel's NBCTF.
- **Court labels:** TRON wallets named in Taiwanese court judgments, from a public dataset (Tsai, 2026).
- **Merkle root:** one short fingerprint made by hashing many entries together, two at a time. It seals a whole list: any change to any entry changes the root, and one entry can later be proven without showing the others.
- **Salt:** a random value added to each list entry before hashing, so that nobody can test guesses against the published root.
- **SHA-256:** a standard way to compute a fixed-length fingerprint of a file. FrostLine's manifest lists every data file with its size and SHA-256, so each laptop can check that its copy matches.
- **OpenTimestamps:** a free public service that writes a fingerprint into the Bitcoin blockchain, proving that a file existed at that time.
- **Bitcoin block:** a batch of Bitcoin transactions, numbered in order; a fingerprint in block 978,902 existed when that block was made.
- **BigQuery:** Google's service for querying very large tables; it holds a public copy of the TRON blockchain, used within its free monthly tier.
- **TronGrid:** a public service that lets programs read the TRON blockchain; used with a daily call limit.
- **Guarded clients:** the code that calls BigQuery and TronGrid. It dry-runs each BigQuery query and refuses one over its byte cap, and it counts TronGrid calls against a daily cap (the quota guard), so the project stays inside the free tiers.
- **Zenodo:** a public archive of research data; it holds the published benchmark.
- **Parquet and JSON lines:** file formats for tables and for records, one record per line. Raw files are append-only: new data is added and nothing is overwritten.
- **Pandera:** a library that checks a table's columns and values before it is used.
- **Polars:** a library for working with large tables quickly.
- **Dagster:** a tool that runs a chain of data steps in the right order and stops when a check fails.
- **LightGBM:** a model made of many small decision trees, each correcting the errors of those before; FrostLine's kept model.
- **Logistic regression:** a simple model that adds up weighted features into one score.
- **Neural network (MLP):** a model of layers of simple units; FrostLine's has two hidden layers. It was compared on the Tune months and not kept.
- **GraphSAGE:** a neural network that learns from linked wallets; tried before the lock and not kept.
- **scikit-learn and PyTorch:** libraries for machine learning and for neural networks.
- **MLflow:** a record of every training run.
- **FastAPI:** a Python library for building an API, a fixed way for programs to ask for data; FrostLine's API serves the stored results to the dashboard and answers nothing about a wallet never frozen.
- **Live service and Server-Sent Events:** a program that watches TRON for new transfers, votes and freezes, and streams them to the dashboard as they happen; transfers only as counts, never with an address. This is the live path of the architecture slide.
- **React and TypeScript:** tools for building the dashboard's web pages.
- **AI agents:** three small programs built on a language model (Qwen, run on the laptop by Ollama, in a LangGraph graph) that write a short note on a frozen wallet's case from its dated public facts; a person approves each note, and a note never gives a score.
- **pytest, Ruff, pre-commit and GitHub Actions:** tools that test the code, check it for mistakes, stop data files and keys from entering the repository, and run the tests on every change. Pinned lock files fix the exact version of every library (`uv.lock` for Python, `pnpm-lock.yaml` for the dashboard).
- **The rerun from raw:** running every step again from the raw data, on another laptop, to see whether the same files come out.
- **Exploratory:** a result from an analysis that was not part of the locked plan. It is labelled so, and it changes neither the locked rules nor the Test results.
