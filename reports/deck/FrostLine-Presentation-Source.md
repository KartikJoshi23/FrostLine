# FrostLine Presentation Source

**FrostLine: Early Warning of Issuer Freezes of USDT Wallets on TRON**

AI in Finance (MAIB AI 217) · Master of Artificial Intelligence in Business · Group 2 · Final presentation, 15 December 2026

This document is the one source for the slide deck of FrostLine's final presentation: a talk of 13 to 14 minutes with the live demo in it, for classmates and faculty who do not know the project. **Part A** is the slide plan: one section for each slide, S1 to S13, in the order of the talk. Each section gives the slide's message in one sentence, what goes on the slide, the numbers it uses with the file each comes from, its flowchart where it has one (drawn, and written as numbered steps), what the speaker says, word for word (a line in square brackets is a cue, not spoken), and, where a question is likely, a short answer under "If asked". **Part B** explains every term the slides use. Copy every number, name and label exactly as written here, and add no number, name or claim that is not here. A slide shows only what its "On the slide" list gives: few words, and only the most important numbers. What stands under "Numbers", "Say" and "If asked" is for the speakers and stays off the slide.

The talk has three parts: the problem and the system (S2 to S5); the study and its results (S6 to S9); where it stands, the live demo, the limits and what comes next (S10 to S12). The live demo has no slide of its own: it runs in the browser after S10.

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

**Say:** *[Say your own name last, with "and I'm".]* Hi everyone. We're Group 2: Kartik, Prem, Samuel and Gagandeep. And this is our project, FrostLine.

Before we start, there are three words you'll hear a lot.

USDT is a stablecoin, basically a digital dollar, and a company called Tether issues it.

TRON is one of the blockchains it moves on, and every transfer there is public.

And a freeze is when Tether blocks a wallet, so the USDT inside can't move any more.

We wanted to see if we can spot those wallets early, before Tether freezes them.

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

**Say:** Let me show you why this matters.

*[Point at US$721M.]* BlockSec, a security company, followed 151 wallets that were frozen in June 2025. Together, they had received 808 million dollars. And before the freeze, 721 million of that had already left.

So by the time the freeze came, most of the money was gone.

*[Point at the line on the right: public vote, then freeze.]* Now, on TRON, a freeze needs two approvals. One key holder proposes it, and a second one confirms it. That proposal is public, so we call it the public vote.

The freeze usually comes soon after that. So a warning only helps if it comes before the vote.

We found two tools that already try this. But the way they're tested can make a weak signal look strong, and that's the part we wanted to get right.

*[Point at "Our question".]* So our question is: can we tell these wallets apart earlier, using only public data?

## S3. Our solution

**Message:** FrostLine learns from past freezes and gives one sealed warning list a day, tested once under rules fixed in advance.

**On the slide:** the title, "From past freezes to a daily warning list"; under it one line: "The idea: score each wallet by how closely it resembles wallets Tether froze before"; and the five numbered cards of the flowchart below, with arrows between them. Each card shows its name, what the step does and, under a thin line with the word "Why", the reason for it, as the speaker's cue.

**Flowchart** (left to right):

![Flowchart: our solution in five steps, each with what it does and why](figures/solution.svg)

1. Collect: Freezes, public votes and USDT transfers -> 2. Compare: Later-frozen wallets beside matched wallets -> 3. Learn: Models compared on past months; LightGBM kept -> 4. Lock, then test: Every rule fixed, then the Test scored once -> 5. Warn: One sealed list a day, stamped on Bitcoin

Why, under each step: 1. Public data: anyone can check it. 2. Alike in activity and size, so behaviour stands out. 3. The choice is made before the Test. 4. No rule can change after the result. 5. Sealed first, then checked 30 days later.

**Numbers:**

- What the matched wallets (Set B) are matched on, at the same moment: days since the last transfer, transfers and USDT moved in the past 180 days, and the month first seen: interim report, section 3.5 ("Comparison wallets").
- LightGBM, the model kept on the Tune months: `reports/tables.md`, Table 3 (`reports/p5_tune.json`).
- A warning is right when the wallet's public vote comes within the 30 days after it: `docs/analysis-lock.md`, section 10.

**Say:** So, what did we build?

The idea is simple. We score each wallet by how much it looks like the wallets Tether froze before. And we do it in five steps.

*[Move along the five cards.]* One, we collect freezes, public votes and USDT transfers. It's all public, so anyone can check our work.

Two, we compare. We take a wallet that was frozen later, and next to it we put similar wallets that weren't. They were just as active, and about the same size. So if something stands out, it's how they behave.

Three, the model learns from past months. We tried several models and kept one called LightGBM. It's 400 small decision trees working together.

Four, we lock, and then we test. We wrote down every rule first, and ran the final test once, so we couldn't change our minds after seeing the result.

And five, we warn. We make one list a day, we seal it, and thirty days later we check it.

**If asked:**

- **What does a warning mean?** Only that the wallet resembles wallets Tether froze in the past. A freeze is the issuer's decision, not a finding of crime.
- **Why LightGBM?** On the Tune months it gave the most right warnings of the models we compared: 12, against 11 for the neural network. The lead is narrow (`reports/p5_tune.json`; `reports/p13_rerun.json`).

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

**Say:** No single part of this is new. What's new is the combination, and it changes the answer.

*[Card 1, then 0.965.]* First, an honest test. There's already a published model for this problem, and it reports a score of 0.965. One is perfect and 0.5 is a coin toss, so that looks great.

We rebuilt it and got the same number. Then we made the test harder: seven days before the vote, and only against similar wallets.

*[Point at 0.871.]* It dropped to 0.871. So how you test really matters.

*[Card 2.]* Second, the lock. We put all our rules in one file before we saw any test score. And we stamped it on Bitcoin the same day, so anyone can check the date.

*[Card 3, then along the six steps.]* Third, the sealed lists. Each day, the wallets that look most like frozen ones go on a list, and we stamp a short fingerprint of it on Bitcoin.

Nobody can read the list from the fingerprint. And if we changed the list later, it wouldn't match. We only open an entry if Tether freezes that wallet.

We found no published tool that does all of this.

## S5. Tech architecture

**Message:** FrostLine is working software: three paths take public data to one dashboard, with automated checks on every change.

**On the slide:** the title, "Three paths from public data to one dashboard", and the diagram below, with only parts that are built: eight numbered parts in the order the speaker tells them, the public data on the left, the dashboard on the right, three labelled paths between them, and a bar of checks along the bottom.

**Flowchart** (left to right; the numbers are the order of the talk):

![Architecture: the study path, the explain path and the live path, from public data to the dashboard](figures/architecture.svg)

**Study path:** 1. Public data: BigQuery (USDT transfers); Sanctions lists (OFAC, UK, EU, NBCTF); Zenodo (Published benchmark); TronGrid (Votes and freezes) -> 2. Ingest: Raw files kept, checked and fingerprinted (Pandera, SHA-256) -> 3. Pipeline: Registry, matching, features; a failed check stops it (Dagster, Polars) -> 4. Model: LightGBM kept, then every rule locked (LightGBM, MLflow) -> 5. Daily list: Scored, sealed and stamped on Bitcoin (Merkle tree, OpenTimestamps) -> 8. Dashboard: Results and sealed lists

**Explain path:** 3. Pipeline -> "facts on frozen wallets" -> 6. AI case notes: Three agents draft a note on a frozen wallet; a person approves it (LangGraph, Qwen on Ollama) -> 8. Dashboard: Approved notes

**Live path** (dashed arrows; it skips the pipeline): 1. TronGrid -> 7. Live service: Votes, freezes and transfer counts, as they happen (Server-Sent Events) -> 8. Dashboard: Live feed

Under the Dashboard's name: "React, TypeScript; served by FastAPI". Along the bottom, one bar: "Checks on every change: pytest · Ruff · pre-commit hooks · GitHub Actions CI · pinned lock files".

**Numbers:** none. **Sources:** interim report, section 3.8 ("System architecture"): its layers, drawn here as the three paths that run through them; `pipelines/definitions.py`; `src/frostline/` (`trial`, `ai`, `live`, `serve`); `pyproject.toml`, `dashboard/package.json`, `.github/workflows/ci.yml`.

**Say:** Here's how it all fits together. And all of this is built and working.

There are a lot of names here, so just follow the three paths, from left to right.

*[Top path.]* The top one is the study. Data comes in and gets checked, and then we turn it into features, which are just numbers that describe how a wallet behaves. After that comes the model, and then the daily list. If any check fails on the way, everything stops.

*[Middle path.]* The middle one explains. Three AI agents write a short note about a frozen wallet. They run on our own laptop, and a person approves every note.

*[Bottom path.]* The bottom one is live, so it shows votes and freezes as they happen.

*[The dashboard, on the right.]* And all three end in one dashboard, which you'll see soon.

*[The bar at the bottom.]* Every time we change the code, our tests run on their own.

**If asked:**

- **Where is the AI?** In two places: LightGBM scores the wallets, and three AI agents draft notes on frozen ones. Code checks every number in a note, a person approves it, and a note never gives a score.
- **What does it cost to run?** It runs on our laptops and inside free quotas: the code that calls BigQuery and TronGrid stops before their limits.

## S6. Research questions and what we found

**Message:** Five questions, unchanged since the proposal and answered under rules locked in advance: later-frozen wallets stand apart from matched ones, the signal shows 90 days before the vote, known red flags are over twice as common, and the signal holds beyond sanctions; as a ranking, the model beats simple rules.

**On the slide:** the title, "Five questions, and what we found", and five rows, one for each research question, under three small labels: "The question", "What we did" and "What we found". Each row has its number and icon, the question in one line, what we did in one line, and the answer as one large word or number with one line after it. Each answer is the strongest finding the Test supports; the rest is under "If asked" (Kartik, 14 December 2026):

- RQ1. How different are later-frozen wallets before the freeze?
    - What we did: Compared their behaviour with matched wallets
    - What we found: "85 in 100", then: times the model ranks a later-frozen wallet above a matched one
- RQ2. How early do the differences show?
    - What we did: Scored them from 90 days to 1 hour before the vote
    - What we found: "90 days", then: before the vote, the signal is already there
- RQ3. Do they match documented red flags?
    - What we did: Checked red flags and transfer networks
    - What we found: "Yes", then: Bursts and many counterparties, over twice as common
- RQ4. Does it hold beyond sanctions?
    - What we did: Matched freezes to four public lists; trained without them
    - What we found: "Yes", then: Trained without listed wallets, the model ranks freezes just as well
- RQ5. How much value reaches an apparent off-ramp?
    - What we did: Followed the USDT they sent out before the vote
    - What we found: "Up to 25%", then: of the value reaches swaps, bridges or deposit-like wallets
- Under the rows, one wide card, "The bottom line": The signal is real, and it shows 90 days before the vote. As a ranking, the model beats simple rules. Beside it, in small print: Tested once, under rules locked in advance. Questions unchanged since the proposal.

**The five questions in full** (interim report, section 1.4, where they are "unchanged from the proposal"):

- RQ1. How different, before the freeze, is the observable activity of later-frozen wallets from that of comparable unfrozen wallets?
- RQ2. How early before a freeze, if at all, do those differences show up?
- RQ3. What groups or network structures do frozen wallets form, and do any of them match documented red flags?
- RQ4. How much of the "frozen" signal reflects sanctions-driven freezes rather than fraud or laundering, and how does that affect any conclusion?
- RQ5. What share of value reaches an apparent off-ramp before a freeze, and what can and cannot on-chain data reveal about the cross-border leg?

**Numbers** (behind the answers; they stay off the slide):

- How each question is answered: interim report, section 3.10 ("Analysis plan for the research questions"), whose table gives each question's measures and its state on 9 December: for RQ1, "AUROC 0.851 against Set B at seven days"; for RQ4, "not a sanctions signal".
- RQ1: 85 in 100 is the AUROC against Set B at 7 days before the vote, 0.851 (0.832 to 0.869): `reports/tables.md`, Table 5 (`reports/p5_test.json`). One by one, the gaps are modest: the largest is 0.396 standard deviations (the share of new counterparties over 30 days), and 76 of the 87 features pass false-discovery control at 5%: Table 8; `reports/slide_inputs.md`, slide 6.
- RQ2: the eight moments are 90, 60, 30, 14, 7, 3 and 1 days and 1 hour before the public vote: `docs/analysis-lock.md`, section 3, rule 2. AUROC against Set B 0.849 (0.828 to 0.869) at 90 days and 0.851 (0.832 to 0.869) at 7 days before the vote: `reports/tables.md`, Table 5 (`reports/p5_test.json`).
- RQ3: three of the 11 red flags are more common in later-frozen wallets than in Set B, with the whole 95% interval of the odds ratio above 1, and each is more than twice as common: many counterparties in the last 30 days, 57.5% against 24.2% (odds ratio 4.24); many transfers a day in the last 7 days, 47.5% against 22.4% (3.13); and many transfers in one hour in the last 7 days, 37.3% against 15.4% (3.27). The slide's "bursts" are the last two. Of the others, two "transit" flags are less common, one shows no clear difference, and five fire in neither group, four of them bridge flags; the exchange flag cannot be tested, since list F names no exchange: `reports/tables.md`, Table 12 (`reports/p8_networks.json`). The networks: wallets frozen in one batch fall into the same group of linked wallets more often than chance would give, but weakly: adjusted Rand index 0.121, p 0.001 (Table 12).
- RQ4: trained only on wallets on none of the four public lists (1,827 wallets), the model's AUROC on all Test freezes is 0.969, against 0.970 when trained on all of them (7 days before the vote, against Set A, the population sample): `reports/tables.md`, Table 10 (`reports/p6_freeze_types.json`). The four lists are OFAC, the UK, the EU and Israel's NBCTF; 7.5% to 10.6% of the 9,372 ever-frozen wallets are matched to them, counting every freeze, not only the Test months: Table 9.
- RQ5: by value, 25.0% of the USDT sent out before the vote reaches a named swap or bridge contract of list F or a deposit-like wallet (the upper bound); 0.2% reaches a named one, directly or through a deposit-like wallet (the lower bound); 75.0% goes to wallets with no label: `reports/tables.md`, Table 13 (`reports/p8_offramp.json`). List F names no exchange yet (Table 12, the note on A3). What the chain cannot say: country, owner, payout, or whether a deposit was paid out.
- The bottom line: "real" is check 1 of the analysis lock: against Set B, the model's AUROC beats the strongest single number's, with the lower 95% bound of the difference above zero. It passed at all eight moments, 90 days before the vote included: 0.849 against 0.740 at 90 days and 0.851 against 0.753 at 7 days, with the checklist at 0.510: `reports/tables.md`, Tables 4 and 5; `reports/p5_test.json`, check_1_real_by_moment. The interim report, section 4.5: "As a ranking, the model stays well ahead of both simple rules."
- For questions, the alarm: 17 public votes caught early in the Test months, against 14 for the strongest single number, a difference of 3.0 (-13.0 to 19.0) that could be zero, and 0 for the checklist: Table 4. Of every 1,000 warnings, 4.4 (2.5 to 8.3) were right: Table 6; more than 40 were needed (`docs/analysis-lock.md`, section 8, check 3).
- For questions, the verdict: rule 10 of the analysis lock says that what we may say at the end is one of six sentences fixed before the Test. Ours is "It is real, but no better than a checklist.", where the checklist stands for simple rules in general: `docs/analysis-lock.md`, sections 3 and 9; `reports/tables.md`, Table 4; interim report, section 4.5. The bottom line says its first half in plain words; the dashboard's sixth page shows the whole sentence in the demo.
- How rare the event is: about 370 wallets frozen a month, against more than 10 million active stablecoin users on TRON, or roughly 1 in 27,000: interim report, section 1.3 (Invezz, 2026, a sponsored report).

**Say:** Now, what did we find? We had five questions, the same ones as in our proposal.

*[Go down the rows.]* Are these wallets different before the freeze? Yes. Against similar wallets, the model ranks them higher 85 times out of 100.

How early does it show? Ninety days before the vote, it's already there.

Do they show the known red flags? Yes. Bursts of transfers, and dealing with many other wallets, are both more than twice as common.

Does it hold beyond sanctions? Yes. We trained the model without a single wallet from the four public lists, and it ranked the freezes just as well.

And how much of the money reaches an off-ramp, where crypto becomes normal money? Up to a quarter of it, through swaps, bridges and deposit-like wallets.

*[Point at the bottom line.]* So, the bottom line. The signal is real, and it shows ninety days before the vote. As a ranking, the model beats simple rules. And we tested it once, under rules we fixed before we looked.

**If asked:**

- **How big are the differences, one by one?** Modest. The largest is about 0.4 of a standard deviation, a higher share of new counterparties, and 76 of the 87 clues pass a false-discovery check at 5%. No single clue separates the two groups; together they do, 85 times in 100. That is why we use a model and not one rule.
- **So does it work?** As a ranking, yes: seven days before the vote it puts a later-frozen wallet above a matched one 85 times in 100, against 75 for the strongest single number and 51 for the checklist. As an alarm, not yet: it caught 17 public votes early, against 14 for the strongest single number, a gap that could be chance. We can say both because the rules were fixed before the Test.
- **What was the verdict?** Before the Test, we wrote down six possible verdicts and agreed to accept whichever came out. Ours is "It is real, but no better than a checklist." Real: as a ranking, it beats the strongest single number at all eight moments. No better: as an alarm, its lead of 3 early catches could be chance, so our own rule does not let us claim more.
- **How many warnings are right?** At the network's real scale, 4.4 in every 1,000; the bar we set ourselves was more than 40. Only about 1 in 27,000 active users is frozen in a month, so even a good ranking gives mostly wrong warnings.
- **Then what is it worth?** The signal is there three months before the vote, from public data alone. And the test itself is the contribution: judged the same way, a published benchmark falls from 0.965 to 0.871.
- **Did it hold on new days?** On the held-out days, 1 November to 4 December, 2 of 61 public votes were caught early; on the Test, 17 of 3,680. Few in both, and the counts are small (`reports/tables.md`, Tables 7 and 15).
- **Which red flags, and how many?** Of the 11 we could test, three are clearly more common: many counterparties (57.5% against 24.2%), many transfers a day (47.5% against 22.4%) and many transfers in one hour (37.3% against 15.4%). Two "transit" flags are less common, one shows no clear difference, and five fire in neither group, most of them bridge flags. The exchange flag cannot be tested: our list of named services has no exchange yet.
- **What networks do they form?** Wallets frozen together partly show up as groups of linked wallets before the vote: more than chance would give, but weakly (adjusted Rand index 0.121, p 0.001).
- **How many frozen wallets are on a sanctions list?** About one in ten: 7.5% to 10.6% of the 9,372 ever frozen are on one of the four public lists. So the model cannot just be learning the lists: trained without them, it ranks the Test freezes as well, AUROC 0.969 against 0.970 (against the population sample).
- **Why "up to" 25%?** 0.2% of the value reaches a named swap or bridge, directly or through a deposit-like wallet; with deposit-like wallets whose next stop has no name, it is 25.0%. Our list of named services has no exchange yet, so we give both bounds rather than guess. The other 75% goes to wallets that no public list names. The chain shows the route, not the owner, the country or the payout, so we make no cross-border claim.
- **Can planted payments push a wallet over the line?** Not in our simulation: none of 200 comparison wallets crossed it, with planted payments of up to 10,000 USDT, simulated on a copy of the data (`reports/tables.md`, Table 11; interim report, section 4.8).

## S7. The literature review

**Message:** Our review of 37 works in six strands shows what others have established and what FrostLine builds on from each; what is missing is a test, more than a model.

**On the slide:**

- Title: What others have shown, and what we build on
- Six rows, one for each strand, under three small labels: "37 works, six strands", "What it showed" and "What FrostLine takes from it". Each row has its number, the strand's name with two of its works in small letters under it, what the strand showed in one line, an arrow, and what FrostLine takes from it in one line:
    1. Monitoring and blockchain forensics (Axelsson, 2000; Bank Policy Institute, 2018): When the event is rare, most alarms are wrong → Right and wrong warnings counted at the network's real scale
    2. TRON and stablecoins (Mao et al., 2025; Li et al., 2025): TRON is little studied, and its labels are tags or mixed lists → A freeze registry built from Tether's own contract events
    3. Freezes as enforcement (BlockSec, 2025; Wu et al., 2026): Freezes come late: most of the money has already left → Warn early: from 90 days to 1 hour before the public vote
    4. Early warning of frozen wallets (Muhammad et al., 2026; FreezeCheck, 2026): Freeze labels can be learned, with data up to the freeze → Their benchmark rebuilt, then re-tested before the vote
    5. Honest evaluation of machine learning (Kapoor & Narayanan, 2023; Hofman et al., 2023): Leaked future data and after-the-fact choices inflate results → 14 leakage checks; rules locked before any Test score
    6. Planted transfers and sealing (Tsuchiya et al., 2025; Gracia, 2026): Anyone can write into a wallet's history; a forecast can be sealed → A planted-payment test; daily lists sealed on Bitcoin
- The gap, in one line under the rows: The gap: no test, under rules fixed in advance, of whether a warning before the public vote is useful at the network's real scale

**The six strands in full** (interim report, sections 2.1 to 2.6): from transaction monitoring to blockchain forensics; TRON and stablecoins in the literature; stablecoin freezes as an enforcement instrument; early warning of frozen and flagged wallets; honest evaluation of machine learning; planted transfers, manipulation, AI assistance and sealing. The slide shortens the last one to "Planted transfers and sealing".

**What each named work showed** (as the interim report, section 2, describes it):

- Axelsson (2000): when the condition is rare, the false-alarm rate, not the detection rate, limits how useful a detector is.
- Bank Policy Institute (2018): in 2017, nineteen US banks reported about 16 million alerts and a little over 640,000 reports to the authorities, about one report for every 25 alerts.
- Mao et al. (2025): research on TRON data is scarce; they built a framework that extracts it at scale and saw freeze events, but left their study to future work.
- Li et al. (2025): an F1 score of 0.95 in detecting crowdsourced laundering, USDT on TRON included, with an explorer's public tags as labels, not freezes. In this strand, labels come from tags, flags or mixed lists, and freezes are at most one source among several.
- BlockSec (2025): of what 151 wallets frozen in June 2025 had received, 89%, US$721 million of US$808 million, had moved on before the freeze.
- Wu et al. (2026): on Ethereum, at least 7.3% of blacklisted USDT wallets were already empty when frozen, and the public wait between proposal and execution had a median of 5.3 hours across 116 larger cases.
- Muhammad et al. (2026), the Early Detection benchmark: models trained on issuer-freeze labels, each frozen wallet observed up to its freeze; reported AUCs of 0.969 for the full model, 0.965 for the behavioural model and 0.850 for logistic regression.
- FreezeCheck (2026): one hour before the freeze it flagged 95 of 123 frozen wallets, a result that its own method page calls neither an accuracy figure nor a live forecast. Neither TRON tool cuts the data before the public vote, and neither counts its false warnings at each lead time.
- Kapoor and Narayanan (2023): leakage affected 294 papers in 17 fields.
- Hofman et al. (2023): fixing the evaluation rules before seeing results guards against choices biased by the results.
- Tsuchiya et al. (2025): address poisoning, planted transfers from look-alike addresses, was measured at 270 million attempts on Ethereum and BNB Smart Chain.
- Gracia (2026): seals forecasts with OpenTimestamps on Bitcoin, the protocol FrostLine adopts; such a seal proves that a list existed at a given time, not that it is right.

**What FrostLine takes from each**, and where it is in `main`:

- Right and wrong warnings at the network's real scale: comparison wallets weighted to the network's real mix, and check 3 made at that mix: `docs/analysis-lock.md`, sections 7 and 8; `reports/tables.md`, Table 6.
- A freeze registry built from the USDT contract's own events: interim report, section 3.2 ("Labels: the freeze registry as built").
- Warnings from 90 days to 1 hour before the public vote: `docs/analysis-lock.md`, section 3, rule 2.
- The benchmark rebuilt, then re-tested before the vote: `reports/tables.md`, Tables 1 and 2.
- Fourteen leakage checks, L1 to L14, and every rule locked before any Test score: `docs/analysis-lock.md`, sections 1 and 4.
- The planted-payment test, simulated on a copy of the data: `reports/tables.md`, Table 11. The daily lists, sealed and stamped with OpenTimestamps: `docs/analysis-lock.md`, section 11.

**Numbers:** 37 works in six strands: interim report, section 2 ("Literature Survey"): 29 read in full or in the parts that matter, 7 from their summaries, and one industry report that could not be read. The gap: interim report, section 2.8 ("Synthesis and research gap").

**Say:** We didn't start from zero, of course. Our review covers 37 works in six groups, and each group gave us something.

*[Go down the rows.]* When something is rare, most alarms are wrong. That's why we count the wrong warnings too.

TRON hasn't been studied much, so we built our own record of freezes, straight from the blockchain.

Freezes come late, so we look much earlier.

Two tools already learn from past freezes, but their data can run past the public vote. So we rebuilt one of them, and tested it before the vote.

Results look too good when data from the future leaks in. We run fourteen checks for that.

And anyone can send money to any wallet and change how it looks, so we tested that too.

*[Point at the gap.]* What we didn't find was anyone who fixed the rules first, and then tested if an early warning really helps on the whole network. That's the gap we worked on.

**If asked:**

- **Why a tree model, not a neural network?** Tree models are hard to beat on tabular features of blockchain activity (Weber et al., 2019; Grinsztajn et al., 2022). We still tested a neural network and GraphSAGE against LightGBM on the Tune months; GraphSAGE did not beat it and was dropped under its rule (`docs/analysis-lock.md`, section 5).
- **Where does the AI assistance come from?** Language models now help compliance staff, with a person keeping the final say (Naik et al., 2025). Our agents draft notes only on wallets Tether has frozen, code checks every number, and a person approves each note.
- **Are you sure no tool does all of this?** Fairly sure for the cut before the vote, the false warnings at each lead time and the freeze batches; less so for the rest. The search was broad but not exhaustive, and a vendor's private system could do it without publishing how (interim report, section 2.8).

## S8. Insights

**Message:** Three findings stand out: the signal is there 90 days before the vote, later-frozen wallets show known red flags, and up to a quarter of the money they send out before the vote reaches a swap, a bridge or a deposit-like wallet.

**On the slide:** the title, "Three findings that stand out", and three columns, each with one big number, one line and one simple chart.

1. **85 in 100** times, already 90 days before the vote, the model ranks a later-frozen wallet above a matched one. Chart: two lines over the eight moments before the public vote, from 90 days to 1 hour: FrostLine, which starts at 85, and the strongest single number, which starts at 74, both above a dashed line, "a coin toss: 50".
2. **57.5%** of later-frozen wallets had many counterparties in the past 30 days, against 24.2% of matched wallets. Chart: two bars, 57.5% and 24.2%.
3. **Up to 25%** of the USDT they sent out before the vote reached a swap, a bridge or a deposit-like wallet. Chart: one bar, with 25.0% a named swap or bridge, or a deposit-like wallet, lit, and 75.0% wallets with no label, dimmed.

![Charts: the three insights](figures/insights.svg)

**Numbers:**

- How early: AUROC against Set B at the eight moments, our model and the strongest single number: 90 days 0.849 and 0.740; 60 days 0.834 and 0.738; 30 days 0.845 and 0.745; 14 days 0.846 and 0.750; 7 days 0.851 and 0.753; 3 days 0.852 and 0.758; 1 day 0.872 and 0.782; 1 hour 0.876 and 0.789: `reports/tables.md`, Table 5 (`reports/p5_test.json`). In plain words, an AUROC of 0.849 is 85 times in 100.
- Many counterparties: distinct counterparties in the past 30 days above the 90th percentile of the comparison wallets in the Learn months, measured 7 days before the vote: 57.5% of later-frozen wallets against 24.2% of Set B; odds ratio 4.24 (3.43 to 5.17): `reports/tables.md`, Table 12 (`reports/p8_networks.json`); `src/frostline/evaluate/networks.py`.
- The money trail, Test months, 3,065 later-frozen wallets: by value, 0.2% (lower bound) to 25.0% (upper bound) reaches a named swap or bridge contract of list F, directly or through a deposit-like wallet, or a deposit-like wallet whose onward destination is not named; 75.0% goes to wallets with no label. What the chain cannot say: country, owner, payout, or whether a deposit was paid out: `reports/tables.md`, Table 13 (`reports/p8_offramp.json`); `src/frostline/evaluate/offramp.py`.

**Say:** Back to our own results. Three numbers stood out.

*[Left.]* 85 out of 100. Take one wallet that was frozen later, and a similar one that wasn't. Ninety days before the vote, the model ranks the right one higher 85 times out of 100. A coin toss gives you 50. And the line is almost flat, so this doesn't just show up at the last minute.

*[Middle.]* 57.5 percent. More than half of the wallets that got frozen had dealt with a lot of other wallets in the past month. For similar wallets, it was about one in four.

*[Right.]* And up to 25 percent. That much of the money they sent out before the vote reached a swap, a bridge or a deposit-like wallet. The money moves before the vote, and that's why a warning has to come early.

**If asked:**

- **Why "up to"?** 0.2% of the value reaches a named swap or bridge, directly or through a deposit-like wallet; with deposit-like wallets whose next stop has no name, it is 25.0%. Our list of named services has no exchange yet, so we give both bounds rather than guess.
- **And the other 75%?** It goes to wallets with no label in our data. The chain shows the route, not the owner, the country or the payout, so we make no cross-border claim.

## S9. Data and formulation

**Message:** Public data only, a label that is the issuer's decision, and time kept strictly in order, with the rules locked before the Test was scored.

**On the slide:**

- Title: Public data, and time kept in order
- Five small cards: Freeze and vote events (TronGrid) · 22.2 million USDT transfers (BigQuery, Jan 2024 to Oct 2026) · Sanctions lists and court labels (OFAC, UK, EU, NBCTF; Taiwanese courts) · The published benchmark (Zenodo) · Swap and bridge contracts (The services' own documents)
- The timeline below, as one bar, with the lock marked on it ("Rules locked on 5 Dec 2026", "before any Test score; stamped on Bitcoin") and two brackets under it: "Used to build and tune the model" (Learn and Tune) and "Scored once, after the lock" (Test and the held-out days)
- One line: The label is a freeze: the issuer's decision. Only data public before the vote are used, under automated leakage checks.

**Flowchart** (a timeline, left to right):

![Timeline: Learn, Tune, Test, the held-out days and the live lists, with the lock](figures/timeline.svg)

1. Learn: July 2024 to September 2025 -> 2. Tune: October to December 2025 -> 3. Test: January to October 2026 -> 4. Held-out days: 1 November to 4 December 2026 -> 5. Live lists: to 14 December 2026. The rules were locked on 5 December 2026, before any Test score, and the lock file is stamped on Bitcoin; the Test months and the held-out days were each scored once, after the lock.

**Numbers:**

- 22.2 million USDT transfers (22,186,484, in 34 monthly files, January 2024 to October 2026): interim report, abstract and sections 3.1 and 3.3; `progress.md`, section 3 (P3).
- The split dates: interim report, section 3.7 ("Time design, data splits and leakage control"); the held-out days: `reports/tables.md`, Table 15.
- The swap and bridge contracts: list F, 15 contracts, each from the service's own documentation: `data/raw/SOURCES.md`; `reports/tables.md`, Table 12.
- The lock, 5 December 2026, and its Bitcoin stamp: `progress.md`, section 8; the times are in S4. The live lists run to 14 December: `progress.md`, section 4 (K1); S10 names the days without one.

**Say:** All of this comes from five kinds of public data. The two big ones are Tether's own freezes and votes, and 22 million USDT transfers. The other three help us check and compare.

This bar shows time, from left to right.

*[Learn, then Tune.]* The model learned on these months, and we tuned it on these three.

*[Jump to the lock, on the right.]* Then, on the 5th of December, we locked the rules.

*[Back to Test, then Held-out days.]* After that, we scored the test months, just once. And then about five more weeks that we'd kept aside.

*[Live lists.]* The last part is our daily lists.

So the model never saw the test while we were building it. And for every wallet, we only use what was public before the vote.

## S10. Where it stands

**Message:** The study is done and the system runs; the daily sealed lists ran to 14 December and are judged after 30 days, and the final report is left.

**On the slide:**

- Title: Done, running, still to do; under it, the timeline flowchart below
- One line: Live lists: published on 11 and 14 December, each sealed on the day; every day logged, none filled in later
- One line: Rerun from raw on a second laptop: every data step reproduced; the close model choice came out differently (exploratory)

**Flowchart** (left to right, a timeline):

![Flowchart: where the project stands](figures/status.svg)

1. Done: data, registry and features (1 and 2 December) -> 2. Done: rules locked, Test scored (5 December) -> 3. Done: studies and checks: the held-out days and the rerun (10 December) -> 4. Done: the dashboard, six pages (11 December) -> 5. Running: daily sealed lists, to 14 December, each judged after 30 days -> 6. To do: the final report, after the talk

**Numbers:**

- The steps, all in `progress.md`: the registry, 1 December, and the features, 2 December (section 3); the lock, 14:44 UTC, and the Test, 5 December (section 8); the last studies, the held-out check and the rerun, 10 December, and the dashboard, 11 December (section 10); the final report, after the talk (section 4, K8).
- The live lists: the lists of 11 December (18 wallets; `reports/tables.md`, Table 14; `trial/2026-12-11/root.json`) and 14 December (2 wallets; `trial/2026-12-14/root.json`) published; no list on 5 to 10, 12 or 13 December; `progress.md`, section 8.
- The dashboard's six pages, shown in the live demo after this slide: `progress.md`, section 10 (11 December, 06:28 UTC). Its trial page shows the lists' status, "demonstration", as the lock requires with this verdict (`docs/analysis-lock.md`, section 11).
- The rerun (10 December): every data step reproduced, and LightGBM gave the same 12 right warnings; the neural network, retrained, gave 15, not 11, so the locked rule would keep it. Exploratory: `reports/p13_rerun.json`; `progress.md`, section 10.

**Say:** So this is where we are today. The study is done, and so is the dashboard.

*[Card 5, then the "Live lists" line.]* Yesterday was the last day for our daily lists. The lists of the 11th and the 14th were sealed on the day, so nobody can change them unnoticed, and we check them after thirty days. Every day is logged, and none is filled in later.

*[The "Rerun" line.]* We also repeated the work on a second laptop, from the raw data. Every data step came out the same. Only the choice of model was different, because two models were very close. That was just a side check, so our test result stays as it is.

What's left is the final report.

Okay, enough slides for a moment. Let's look at the real thing.

**Then the live demo** (about a minute and a half, in the browser, with no slide of its own; keys 1 to 6 change the page):

- *[Go to the browser with Alt + Tab. Press 1 · Live. If the top right corner says "Recorded", say "This is a recording from TRON" instead. If it says "offline", go straight to page 2.]* This is TRON right now. Every dot is one USDT transfer. On the right, it waits for votes and freezes by Tether. If it's empty, that's normal. Freezes don't happen every minute.
- *[Press 2 · Timing. Point at "23 minutes", on the left.]* This is why we stop before the vote. This year, the typical gap between the vote and the freeze is just 23 minutes.
- *[Press 3 · Accuracy.]* The honest count, at the network's real scale, where about one active user in 27,000 is frozen a month. The four bright ones were voted on within a month.
- *[Press 4 · Robustness. Point at the right half.]* Can someone trick the model by sending money to a wallet? We simulated it on 200 wallets, with up to 10,000 USDT, and not one crossed the warning line.
- *[Press 5 · Trial.]* Here are the sealed lists, one row a day. The days without a list are here too. We don't hide those.
- *[Press 6 · Verdict.]* Our four checks, fixed before the test. The signal passed the one for being real, at every moment and under every harder condition. The other three ask for a working alarm, and we're not there yet.
- *[Go back to PowerPoint with Alt + Tab.]* Okay, back to the slides.

**If asked:**

- **Why no list on the other days?** On 6, 8 and 12 December no run was started (on 12 December the laptop was asleep when the run was due, and the Windows task did not start it after the laptop woke); on 5, 7, 9, 10 and 13 December it stopped before sealing: its session or window ended, or the laptop was switched off or put to sleep.
- **And with a stricter warning line?** On the line for 100 warnings a month, the ten Test months brought only nine warnings, and six were right (`reports/tables.md`, Table 6). Too few to lean on; the main line, fixed before the test, gives about 1,000 new warnings a month.
- **Does the rerun change the result?** No. The Test results stand as scored with the locked model files. It shows that the two models are close: LightGBM had 12 right warnings on the Tune months, the neural network 11, then 15 when retrained.

## S11. Limits and fair use

**Message:** FrostLine keeps clear rules of fair use, and its limits are stated plainly.

**On the slide:**

- Title: What FrostLine does not claim
- Fair use: A freeze is the issuer's decision, not a finding of crime · No score is shown for any wallet that was never frozen
- Limits: Most warnings are wrong at real scale: 4.4 in 1,000 were right, a lower bound · The free API quota limits the daily screen to 3,000 wallets · The live lists are a demonstration of the method, not a trial

**Numbers:**

- 4.4 (2.5 to 8.3) of every 1,000 warnings were right, at the line for 1,000 warnings a month. It is a lower bound: some wallets not frozen at the time may be frozen later: `reports/tables.md`, Table 6; `docs/analysis-lock.md`, section 9.
- The daily screen keeps 3,000 wallets because of the TronGrid calls a day it may use: `docs/analysis-lock.md`, section 6.
- With the Test verdict, the lists are shown as a demonstration of the method, not a trial: `reports/tables.md`, Table 14.

**Say:** Let me finish with what we're not claiming.

A freeze is Tether's decision. It doesn't mean there was a crime, and neither does our score. That's also why we never show a score for a wallet that hasn't been frozen.

There are limits too. As you saw, only about four warnings in a thousand were right. That's a minimum, because some of those wallets might get frozen later.

We use a free data service, so each daily list only looks at 3,000 wallets. And the lists only show how it works. They don't prove that it works.

If you take one thing away, let it be this. The signal is real, and it's there three months before the vote. It isn't a working alarm yet. And we can say both, because we fixed the rules before we looked.

## S12. What comes next

**Message:** Next, FrostLine's honest test goes to other stablecoins that an issuer can freeze, starting with USDT on Ethereum, and then into one system for all of them, with a research paper written alongside.

**On the slide:**

- Title: From USDT on TRON to many stablecoins
- Under the flowchart, one bar: Alongside: one research paper · Does the signal hold across chains and issuers? · Starts from our final report · A preprint, then peer review

**Flowchart** (left to right):

1. Done: USDT on TRON: built and tested in this project; data cut before the vote, matched wallets; rules locked first, sealed daily lists -> 2. Next: More stablecoins: USDT on Ethereum, where a freeze also waits in public first; other stablecoins whose issuer can freeze; the same honest test on each -> 3. Then: One system for all of them: a data plug-in for each chain and issuer; every active wallet, every day; one dashboard for every coin

These are plans for after the course, not results. Nothing is built or tested beyond USDT on TRON, and any new analysis would be labelled exploratory until it is locked in its own right.

**Numbers:**

- On Ethereum, the public wait between a freeze's proposal and its execution had a median of 5.3 hours across 116 larger cases: Wu et al. (2026), arXiv:2603.27739, as in S7's numbers.
- Other blockchains and tokens were out of this study's scope: `Before-the-freeze-Problem-Statement.md`, section 11.
- Each new chain needs its own data pull, its own registry of freezes and its own lock; nothing beyond TRON is built: `reports/qa/FrostLine-QA-Prep.md`, G22.
- StableAML (Juvinski et al., 2026) studies stablecoin wallets on Ethereum with a random split of its wallets: interim report, section 2; `reports/qa/FrostLine-QA-Prep.md`, Parts E and I.
- The final totals of the live lists come once the last list is judged, in January 2027: `implementation-plan.md`, section 6.9 ("After 15 December").

**Say:** So where does this go next? We built and tested it on one stablecoin, on one chain.

*[Card 2.]* Next, we'd take the same honest test to other stablecoins. USDT on Ethereum comes first, because there too a freeze is proposed in public before it happens. Then other stablecoins whose issuer can freeze a wallet.

*[Card 3.]* Then we'd see if one system can cover all of them: a plug-in for each chain, every active wallet, every day, and one dashboard.

*[The bar below.]* And alongside, a research paper that asks one question: does the signal hold across chains and issuers?

**If asked:**

- **Which other coins?** Only coins whose issuer can freeze a wallet, so stablecoins. Bitcoin and Ether have no issuer, so there is no freeze to predict. On Ethereum, Tether's freezes also wait in public between proposal and execution: a median of 5.3 hours across 116 larger cases (Wu et al., 2026).
- **Hasn't Ethereum been studied already?** StableAML (Juvinski et al., 2026) studies stablecoin wallets on Ethereum, but it split its wallets at random. What we would add is the honest test: data cut before the vote, and matched wallets. On TRON, that test took a published score from 0.965 to 0.871.
- **Can one system really cover several chains?** That is what step 3 would find out. Each chain needs its own data pull, its own registry of freezes and its own lock; the features, the models, the sealing and the dashboard could mostly be shared. We have not built it yet.
- **What would the paper add?** The method, the results on TRON, the benchmark's fall from 0.965 to 0.871, and whether the signal carries over to another chain and issuer. The final totals of the live lists come in January 2027.
- **Could it become a product?** Perhaps later, as a review aid for compliance teams, with people making every decision. First the wider test has to show that the warnings are precise enough: at the network's real scale, 4.4 in 1,000 were right (Table 6).
- **Could Tether use it?** Tether already works with TRON and Chainalysis in a task force announced on 12 November 2026. What would help the research most is the reason behind each freeze, which Tether does not publish.

## S13. Thank You

**Message:** The talk ends.

**On the slide:** only the words "Thank You". Nothing else.

**Numbers:** none.

**Say:** Thank you for listening. We're happy to take your questions.

# Part B. Background for NotebookLM

Every term the slides use, in plain words.

- **USDT (Tether USD):** a stablecoin, a crypto token whose issuer aims to keep it worth one US dollar.
- **Tether:** the company that issues USDT. It is the issuer, so it decides which wallets to freeze.
- **Issuer:** the company that creates a token and controls its contract; for USDT, Tether.
- **TRON:** a public blockchain. USDT is one of the tokens that move on it, and every transfer is recorded on a ledger anyone can read. The ledger shows how USDT moves between wallets, not who controls them.
- **Wallet:** an address on the blockchain that holds and sends tokens. This deck shows no wallet address.
- **Freeze:** Tether adds a wallet to the blacklist of its USDT contract, so the wallet's USDT can no longer move. A freeze is the issuer's decision, not a finding of crime. A frozen wallet can later be released, or its balance destroyed.
- **Public vote:** on TRON, Tether's freezes go through a wallet that needs two of three key holders. One proposes the freeze, which is public on the chain, a second confirms it, and the freeze is then carried out. The proposal is the public vote.
- **Freeze registry:** FrostLine's table of every wallet that was ever frozen or voted on, with the times of its public vote, freeze, release and destruction, built from TRON's public contract events.
- **Label:** what the model learns to recognise; here, that Tether later froze the wallet. It is the issuer's decision, not a finding of crime.
- **Later-frozen wallet:** a wallet that Tether froze after the moment at which it is observed.
- **Comparison wallets, matched wallets:** wallets not frozen at that time, observed at the same moment. Set A is drawn from all wallets active then and weighted to the network's real mix; Set B, the matched wallets, is a smaller set matched on activity, size and age.
- **Signal:** a difference between later-frozen wallets and matched wallets that shows before the public vote.
- **Feature:** a number computed from a wallet's public history up to the moment it is scored, for example its transfers per day. FrostLine computes 87.
- **Counterparty:** another wallet that a wallet sent USDT to, or received it from.
- **Transfer network, groups:** wallets joined by the USDT they sent one another. FrostLine finds groups of linked wallets in it and compares them with the wallets Tether froze together. The adjusted Rand index says how well the two match: 0 is chance, 1 is a perfect match.
- **Learn, Tune, Test:** three periods of time, in order. Models learn on the Learn months (July 2024 to September 2025); the Tune months (October to December 2025) choose the model, the warning line and the daily screen; the Test months (January to October 2026) are scored once, after the rules are locked.
- **Held-out days:** 1 November to 4 December 2026. Their transfers were pulled, and the locked model scored on them once, only after the lock.
- **The analysis lock:** a document that fixes the model, the warning line, the checks and the possible verdicts before any Test result exists. It was locked on 5 December 2026, and its fingerprint was stamped on Bitcoin the same day.
- **Leakage:** when information from the future, such as the freeze itself, slips into what a model learns from. It makes results look better than they are. FrostLine's leakage checks stop the pipeline when one fails.
- **AUROC:** the chance that the model ranks a random later-frozen wallet above a random comparison wallet. 0.5 is a coin toss; 1.0 is perfect; 0.851 means about 85 times in 100.
- **95% interval:** the range given in brackets after a number: how far it could move by chance. When the interval of a difference includes zero, the difference could be zero.
- **Simple rules:** the two rules the model must beat. The strongest single number is the one feature that, alone, best separates the two groups. The checklist is a set of rules of thumb (red flags), each with a fixed cut-off.
- **A ranking, an alarm:** two ways to use a score. A ranking orders wallets, and is good when later-frozen wallets stand above matched ones. An alarm warns about every wallet above one fixed line, across the whole network, and is good when enough of its warnings are right. When the event is rare, a good ranking can still give mostly wrong warnings.
- **The network's real scale:** later-frozen wallets are very rare: about 370 are frozen a month, against more than 10 million active stablecoin users on TRON, roughly 1 in 27,000 (interim report, section 1.3). FrostLine weights its comparison wallets back to the whole network, so right and wrong warnings are counted as they would fall there, not in a balanced sample.
- **Warning line:** the score above which a wallet is warned, set for about 1,000 warnings a month network-wide.
- **Right and early warnings:** a warning is right when the wallet's public vote comes within the 30 days after it, and early when that vote comes at least 7 days after it. Counted this way, the share of right warnings is a lower bound, because some warned wallets may still be frozen later.
- **The four checks and the verdict:** Real, Better, Useful and Strong, fixed in the lock together with six possible verdict sentences. On the Test, Real passed at all eight moments. Better did not: 17 early catches against 14 for the strongest single number, a difference that could be zero. Useful did not: 4.4 right in 1,000 warnings, where more than 40 were needed. Strong did not, because it needs Better to hold too. For this result the lock's table gives the sentence "It is real, but no better than a checklist.", where the checklist stands for simple rules in general (`docs/analysis-lock.md`, sections 8 and 9; `reports/tables.md`, Table 4).
- **The published benchmark:** the data and code of Muhammad, Alsafi and Iqbal (2026), kept on Zenodo: TRON accounts labelled by Tether's freezes, with a reported AUROC of 0.965. FrostLine rebuilt it, then tested it seven days before the public vote against matched wallets: 0.871.
- **Blockchain forensics:** following payments on a public ledger to see how money moved.
- **Planted transfers, planted payments:** payments that anyone can send to any wallet, so anyone can write into its history. FrostLine tests whether such payments, added to a copy of the data, could push a wallet over the warning line.
- **Red flag:** a pattern that public guidance links to misuse of virtual assets, such as many counterparties or bursts of transfers. FrostLine maps its red flags to the FATF's list of indicators.
- **Odds ratio:** how much more common a pattern is in one group than in another; above 1 means more common in later-frozen wallets.
- **Off-ramp:** a place where crypto can be turned into ordinary money, such as an exchange.
- **Swap and bridge contracts (list F):** FrostLine's short list of 15 service contracts on TRON, 10 swaps (which trade one token for another) and 5 bridges (which move tokens to another blockchain), each from the service's own documentation. List F names no exchange yet.
- **Deposit-like wallet:** a wallet that sends at least 90% of a month's inflow on to one other wallet in that month, as an exchange's deposit addresses do.
- **Wallet with no label:** a wallet that received USDT and is neither a named swap or bridge of list F nor a deposit-like wallet. The chain shows the payment, but not what the wallet is.
- **Sanctions lists:** public lists of addresses named by authorities: OFAC (US), the UK, the EU, and Israel's NBCTF.
- **Court labels:** TRON wallets named in Taiwanese court judgments, from a public dataset (Tsai, 2026).
- **Study path, explain path, live path:** the three ways data travel on the architecture slide. The study path runs the research, from raw files to the sealed daily list. The explain path turns facts on frozen wallets into approved notes. The live path takes votes, freezes and transfer counts straight to the dashboard.
- **BigQuery:** Google's service for querying very large tables; it holds a public copy of the TRON blockchain, used within its free monthly tier.
- **TronGrid:** a public service that lets programs read the TRON blockchain; used with a daily call limit.
- **Zenodo:** a public archive of research data; it holds the published benchmark.
- **Free quotas:** before each BigQuery query the code works out its size and refuses one over a set limit, and it counts TronGrid calls against a daily limit, so the project stays inside the free tiers.
- **Ingest:** bringing the raw data in. Raw files are only ever added to, never overwritten; their columns and values are checked, and each file's fingerprint is recorded.
- **Pandera:** a library that checks a table's columns and values before it is used.
- **SHA-256:** a standard way to compute a fixed-length fingerprint of a file. FrostLine's manifest lists every data file with its size and SHA-256, so each laptop can check that its copy matches.
- **Pipeline, Dagster:** the pipeline is the chain of steps from raw files to features and models; Dagster runs the steps in the right order and stops when a check fails.
- **Polars:** a library for working with large tables quickly.
- **LightGBM:** a model made of many small decision trees, each correcting the errors of those before; FrostLine's kept model.
- **Neural network:** a model of layers of simple units; FrostLine's has two hidden layers. It was compared on the Tune months and not kept.
- **MLflow:** a record of every training run.
- **Daily screen:** each day, the 3,000 wallets that moved the most USDT in the last 7 days; only these are read and scored.
- **Live lists (daily sealed lists):** planned as one list a day from the lock, 5 December 2026, to 14 December; publishing began on 11 December (S10). The locked model scores the screened wallets; the wallets it warns are sealed into a Merkle root, which is published and stamped on Bitcoin; an entry is revealed only if Tether freezes that wallet; and each warning is judged 30 days later. A day without a published root is a day without a list, never filled in later.
- **Merkle tree, Merkle root:** a way to seal a whole list. Its entries are hashed together, two at a time, until one short fingerprint is left, the root. Any change to any entry changes the root, and one entry can later be proven without showing the others.
- **Salt:** a random value added to each list entry before hashing, so that nobody can test guesses against the published root.
- **OpenTimestamps:** a free public service that writes a fingerprint into the Bitcoin blockchain, proving that a file existed at that time.
- **Bitcoin block:** a batch of Bitcoin transactions, numbered in order; a fingerprint in block 978,902 existed when that block was made.
- **AI agents:** three small programs built on a language model (Qwen, run on the laptop by Ollama, in a LangGraph graph). One picks the facts, one gives reasons for caution and one writes a short note on a frozen wallet's case. Code checks every number in the note, a person approves it, and a note never gives a score.
- **Live service, Server-Sent Events:** a program that watches TRON for new transfers, votes and freezes, and streams them to the dashboard as they happen; transfers only as counts, never with an address.
- **FastAPI:** a Python library for building an API, a fixed way for programs to ask for data; FrostLine's API serves the dashboard and the stored results, and answers nothing about a wallet never frozen.
- **React and TypeScript:** tools for building the dashboard's web pages.
- **pytest, Ruff, pre-commit hooks, GitHub Actions CI:** tools that test the code, check it for mistakes, stop data files and keys from entering the repository, and run the tests on every change.
- **Pinned lock files:** files that fix the exact version of every library (`uv.lock` for Python, `pnpm-lock.yaml` for the dashboard).
- **The rerun from raw:** running every step again from the raw data, on another laptop, to see whether the same files come out.
- **Exploratory:** a result from an analysis that was not part of the locked plan. It is labelled so, and it changes neither the locked rules nor the Test results.
