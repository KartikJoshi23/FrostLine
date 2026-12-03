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
- Table 2, The AUC waterfall, steps 2 to 7: Not run yet: it waits for the analysis lock (plan 6.6).

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 2. What was fixed before the lock

- Before the lock, on the Tune months, the kept model was lightgbm, with its warning line at a score of 0.9585 (about 816 warnings a month network-wide). (Table 3)

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 3. The verdict

- Table 4, The four checks and the verdict: Not run yet: it waits for the analysis lock (plan 6.6).

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 4. How early

- Table 5, How early: AUROC against Set B at the eight moments: Not run yet: it waits for the analysis lock (plan 6.6).
- Table 7, The calendar replay of the Test months: Not run yet: it waits for the analysis lock (plan 6.6).

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 5. The honest count

- Table 6, The honest count: right, early and wrong per 1,000 warnings: Not run yet: it waits for the analysis lock (plan 6.6).

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 6. How the wallets differ

- Table 8, RQ1: the 10 largest differences from Set B at 7 days: Not run yet: it waits for the analysis lock (plan 6.6).
- Table 12, RQ3: red flags in later-frozen wallets and in Set B (Test months): Not run yet: it waits for the analysis lock (plan 6.6).

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 7. How much is sanctions

- Between 7.5% and 10.6% of ever-frozen wallets were matched to dated public lists. (Table 9)
- Figure for this slide: `reports/figures/rq4_range.png` (Table 9)
- Table 10, D2: learn on one freeze origin, test on another (Test months): Not run yet: it waits for the analysis lock (plan 6.6).

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 8. Can it be tricked?

- Table 11, D3: the cost to push a comparison wallet over the line (Test months): Not run yet: it waits for the analysis lock (plan 6.6).

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 9. Where the money appears to go

- Table 13, RQ5: where USDT sent out before the vote appears to go (Test months): Not run yet: it needs list F (plan 2.1), and the Test months wait for the analysis lock (6.6).

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.

## Slide 10. Sealed and live

- Table 14, The live lists so far: No live list yet: lists begin at the analysis lock, one a day to 14 December (6.9).

> A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.
