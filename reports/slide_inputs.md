# FrostLine: inputs for the slides

For NotebookLM (plan 13.1, row 10). Add this file and `reports/tables.md` as its sources, and no others. Each section below is one slide: its message and its numbers, each with the table it comes from. Use no number that is not in the tables, and keep the sentence at the end of each section on its slide.

The question (plan 12.1): can later-frozen wallets be told apart before the freeze, and how early?

Terms to use (plan 10.2):

- later-frozen wallet; wallet Tether froze on [date]
- resembles wallets that were later frozen
- resemblance score, percentile
- comparison wallet; not frozen at that time
- released by the issuer
- appears to reach a service labelled as an exchange
- on our sealed list since [date]
- a public vote to freeze started
- we found no published tool that does all of these
- not enough history to score

## Slide 1. The benchmark, rebuilt

- 4 of the 4 AUC figures the benchmark reports were rebuilt to three decimals. (Table 1)
- Without the features that rebuild the balance, AUROC changes by -0.017 (-0.022 to -0.013). (Table 1)
- From the anchor on our own pull to seven days before the vote against Set B, AUROC goes from 0.9471 to 0.8712. (Table 2)
- Figure for this slide: `reports/figures/waterfall.png` (Table 2)

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 2. What was fixed before the lock

- Before the lock, on the Tune months, the kept model was lightgbm, with its warning line at a score of 0.9585 (about 816 warnings a month network-wide). (Table 3)

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 3. The verdict

- The verdict, one of six sentences fixed before the Test: It is real, but no better than a checklist. (Table 4)
- Checks passed: 1. Real (of 1. Real, 2. Better, 3. Useful, 4. Strong). (Table 4)

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 4. How early

- At 7 days before the vote, AUROC against Set B is 0.851 (0.832 to 0.869) for our model and 0.753 (0.726 to 0.778) for the strongest single number. (Table 5)
- Figure for this slide: `reports/figures/lead_times.png` (Table 5)
- 17 of 3,680 public votes in the Test months were caught early: warned at least 7 days before. (Table 7)
- Of the 51 later-frozen wallets the replay warned in the 30 days before their vote, the live screen (usdt_7d, 3,000 wallets a day) would have kept 5. (Table 7)

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 5. The honest count

- Per 1,000 warnings at the line for 1,000 a month: 4.4 (2.5 to 8.3) right, 1.5 (0.6 to 3.3) early, 995.6 (991.7 to 997.5) wrong. (Table 6)
- Figure for this slide: `reports/figures/honest_count.png` (Table 6)

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 6. How the wallets differ

- 76 of 87 features differ from Set B at 7 days after false-discovery control at 5%. (Table 8)
- 3 of 11 red flags are more common in later-frozen wallets than in Set B, with the whole 95% interval of the odds ratio above 1. (Table 12)
- Figure for this slide: `reports/figures/red_flags.png` (Table 12)

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 7. How much is sanctions

- Between 7.5% and 10.6% of ever-frozen wallets were matched to dated public lists. (Table 9)
- Of 9,372 wallets ever frozen, 352 are on the OFAC list, 641 on another list and 8,379 on none of the four lists; 7,104 are still frozen. (Table 9)
- Figure for this slide: `reports/figures/rq4_range.png` (Table 9)
- Learned on every origin and tested on each, AUROC against Set A (the population sample) at 7 days before the vote ranges from 0.904 to 0.980 across the 3 origins in the Test months. (Table 10)
- Learned on every outcome and tested on each, AUROC against Set A (the population sample) at 7 days before the vote ranges from 0.963 to 0.979 across the 3 outcomes in the Test months. (Table 10)
- The court-label test makes no claim: 3 court-named wallets survive cleaning in the Test months, fewer than the plan asks. (Table 10)
- Figure for this slide: `reports/figures/type_grid.png` (Table 10)

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 8. Can it be tricked?

- In the simulation, planted payments of up to 10,000 USDT pushed none of the 200 comparison wallets drawn over the line, in any of the three versions. (Table 11)
- Plan 5.3's test of success, a cut of at least half at 100 USDT, is not reached: Full pushes no comparison wallet over at 100 USDT, so there is no share to cut, and the versions are compared by how far planted payments move their scores (lock, section 13). (Table 11)
- Scene 7's meter: with 8 planted payments of 10 USDT each, the median score of the comparison wallets drawn goes from 0.0006 to 0.0013 in Full (its line 0.9585), stays at 0.0006 in Clean (its line 0.9546) and stays at 0.0021 in Owner-only (its line 0.9726). (Table 11)
- Recall at each version's line: Full 0.8%, Clean 0.9%, Owner-only 0.0%. (Table 11)
- Figure for this slide: `reports/figures/cost_to_frame.png` (Table 11)

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 9. Where the money appears to go

- By value, between 0.2% and 25.0% of the USDT sent out before the vote appears to reach a service labelled as an exchange. (Table 13)
- Figure for this slide: `reports/figures/offramp.png` (Table 13)

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 10. Sealed and live

- 1 list published, on 11 December. (Table 14)
- No list on 5, 6, 7, 8, 9 and 10 December: a day without a published root is a day without a list, never filled in later. (Table 14)
- With the Test verdict "It is real, but no better than a checklist.", the lists are shown as a demonstration of the method, not a trial (6.9). (Table 14)

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 11. The days nobody had looked at

- The held-out days, 2026-11-01 to 2026-12-04, scored once after the lock: 0.6 (0.0 to 5.0) right per 1,000 judged warnings; 2 of 61 public votes caught early. (Table 15)
- Warnings still open at the census date, network-wide: 4 right so far and 1,200 pending; none is counted wrong. (Table 15)

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.
