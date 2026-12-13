# FrostLine: Questions and Answers for the Final Presentation

<p class="sub">AI in Finance (MAIB AI 217) · Group 2 · prepared on 13 December 2026 for the talk on 15 December 2026</p>

<div class="box" markdown="1">

**How to use this document**

- Every number here comes from a file in the repository, and the file is named in brackets. If someone doubts a number, open that file. The three main ones are `reports/tables.md` (all results, Tables 1 to 15), `docs/analysis-lock.md` (the rules fixed on 5 December) and `docs/data-dictionary.md` (every data file).
- Answer in three steps: the short answer, one reason, one number. Stop there unless they ask for more.
- If you do not know, say so: "We did not test that." Never guess a number.
- Use our words: "later-frozen wallet", "comparison wallet", "wrong warning", "resemblance score", "released by the issuer". The words we never use are in the "Do not say" column of plan 10.2 (`implementation-plan.md`). Read it once before the talk. If a questioner uses one of those words, answer in our words and do not repeat theirs.
- Whenever a score comes up, the standard sentence is: *"A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing."*
- Never show a full wallet address on screen unless Tether has frozen that wallet. Part F says which files are fine to open.

</div>

**Contents**

- Part A. FrostLine in two minutes
- Part B. Words you must be able to explain
- Part C. The five research questions in simple words
- Part D. Pattern recognition
- Part E. Data: sources, split, leakage, cleaning and quality
- Part F. "Open this file": what each data file holds
- Part G. Models and technology: why this and not that
- Part H. Results, the four checks and the verdict
- Part I. Existing tools and published research
- Part J. The daily lists and the seal
- Part K. Ethics, law and fair use
- Part L. Limits and what comes next
- Part M. The demo, the project and the team
- Part N. One-page number sheet

<div class="pb"></div>

## Part A. FrostLine in two minutes

**A1. What is FrostLine, in one sentence?**

A tool that looks at a TRON wallet's public USDT payments before Tether's public vote to freeze it, and scores how closely the wallet resembles wallets Tether froze in the past; we then tested, under rules fixed in advance, how early and how usefully this works.

**A2. What problem does it address?**

Tether can freeze the USDT in any TRON wallet. A freeze usually comes after most of the money has left. BlockSec followed 151 wallets frozen in June 2025: of the US$808 million they had received, US$721 million had already moved on before the freeze (BlockSec, 2025). So a warning helps only if it comes earlier. Tools that already try to warn are tested in ways that can make a weak signal look strong. FrostLine asks whether an early signal exists, and tests it honestly.

**A3. What did you find, in two sentences?**

As a ranking, the model works: seven days before the vote it puts a later-frozen wallet above a look-alike wallet 85 times in 100, against 75 for the strongest single number (Table 5). As an alarm at the network's real scale it is not yet useful: 4.4 in every 1,000 warnings were right (Table 6), and it caught 17 public votes early against 14 for the single number, a gap that could be chance (Table 4).

**A4. What is the verdict?**

"It is real, but no better than a checklist." This sentence was fixed before testing (`docs/analysis-lock.md`, section 9). It means: there is a real signal (check 1 passed), but on early catches the model did not beat a simple rule by a margin we can trust (check 2 failed). Part H explains it.

**A5. What is new about FrostLine?**

Predicting freezes is not new: two tools already do it. What we did not find in any tool or paper we read is all of the following together (plan 1.3; Part I):

1. The data stop at the **public vote**, not at the freeze.
2. Comparison wallets are chosen only from **what was known at that moment**.
3. **Wrong warnings are counted** at each lead time, under a fixed number of warnings a month.
4. **Batches** of wallets frozen together are never split.
5. The label is **tested by freeze type** and against independent court labels.
6. Numbers that **a stranger can write** into a wallet's history are kept apart, and the cost of pushing a wallet over the line is measured.
7. Wallets with too little history are not scored (not new, but done).
8. The rules were **locked first**, then tested once, and each day's list after the lock was sealed on Bitcoin.

Say "we found no published tool that does all of these". Never claim to be first.

**A6. The numbers to remember**

| What | Number | Source |
|---|---|---|
| USDT transfers pulled, January 2024 to October 2026 | 22,186,484 | `progress.md`, section 1 |
| Wallets Tether ever froze (registry) | 9,372 | Table 9 |
| Numbers (features) that describe a wallet | 87, in 8 groups | Lock, section 4 |
| Kept model | LightGBM: 400 small trees, 15 leaves each | Lock, section 5 |
| Ranking at 7 days (AUROC against look-alike wallets) | 0.851; single number 0.753; checklist 0.510 | Table 5 |
| Ranking at 90 days | 0.849; single number 0.740 | Table 5 |
| Right warnings per 1,000, at real scale | 4.4 (2.5 to 8.3) | Table 6 |
| Test public votes; caught; caught early | 3,680; 50; 17 | Table 7 |
| Median lead time on Test | 3.7 days | Table 7 |
| Held-out days: votes caught early | 2 of 61 | Table 15 |
| Published benchmark, judged by our rules | 0.965 falls to 0.871 | Tables 1 and 2 |
| Frozen wallets on none of four public lists | 89.4% | Table 9 |
| Analysis lock recorded | 5 December 2026, 14:44 UTC | `progress.md`, section 8 |


## Part B. Words you must be able to explain

**B1. The basic words**

- **USDT:** a stablecoin, a token meant to be worth one US dollar, issued by the company Tether.
- **TRON:** a public blockchain on which USDT is widely used. Every transfer is public.
- **Wallet:** an address on the chain that holds and sends tokens. We never know who owns it.
- **Freeze:** Tether puts the wallet on a blacklist inside the USDT contract, and its USDT can no longer move. It is the issuer's decision, not a court's.
- **Release:** Tether takes the wallet off the blacklist. **Destroy:** Tether removes the frozen USDT for good.
- **Public vote (S):** on TRON a freeze needs two of Tether's three keys. One key holder proposes the freeze on the chain, in public; a second confirms it. S is the time of the earliest proposal to freeze the wallet, carried out or not. The median gap from vote to freeze, per batch, is 68 minutes (plan 1.4).
- **Later-frozen wallet:** a wallet Tether froze after the moment we look at it.
- **Comparison wallet:** a wallet that was neither frozen nor voted on at that moment.

**B2. The words of the method**

- **Moment (t):** the point in time we stand on. There are eight: 1 hour, and 1, 3, 7, 14, 30, 60 and 90 days before the vote. All numbers use only the 180 days before t.
- **Feature:** one number that describes a wallet's behaviour before t, for example "the largest transfer in the last 30 days". FrostLine uses 87.
- **Observation:** one wallet at one moment, with its 87 numbers. There are 1,355,424.
- **Set A:** about 20 comparison wallets for each later-frozen wallet, drawn by chance from a fixed 1-in-200 sample of all wallets, weighted to stand for the whole network.
- **Set B:** about 5 of those, matched to look like the later-frozen wallet in activity and size. It is the fair, like-for-like comparison.
- **Learn, Tune, Test, held-out:** periods of time. Models learn on Learn, are chosen on Tune and tested once on Test. The held-out days were scored once after the lock.
- **Analysis lock:** the file that fixed every rule on 5 December 2026, before any Test score. Its fingerprint was stamped into Bitcoin.
- **Leakage:** the model seeing information it could not have had at that moment, such as anything from after the vote. It is a mistake in the data, not a security leak.
- **Batch:** wallets whose votes came 10 minutes apart or less. They are frozen together and are never split between periods.
- **Score:** the model's output, between 0 and 1. A higher score means a closer resemblance to past later-frozen wallets. It is a ranking, not a probability of wrongdoing.
- **Warning line:** the score above which a wallet is warned: 0.9585, set on Tune to give about 1,000 warnings a month across the whole network.
- **Right warning:** the public vote on that wallet started within 30 days after the warning. **Early:** right, with the vote at least 7 days after the warning. **Wrong:** no vote within 30 days.
- **Checklist:** 7 red-flag rules taken from FATF's list of risk indicators. One of them can never fire, so it works on six.
- **Strongest single number:** the one feature that ranks wallets best on its own on Learn: the largest transfer in 180 days.
- **FATF:** the Financial Action Task Force, the international body that sets the standards against money laundering. Its March 2026 report on stablecoins lists 40 risk indicators in its Annex A.

**B3. The words of the results**

- **AUROC:** take one later-frozen wallet and one comparison wallet at random. AUROC is how often the model gives the later-frozen one the higher score. 0.5 is a coin toss; 1.0 is always right. Our 0.851 means 85 times in 100.
- **AUPRC:** how clean the top of the ranked list is. Its "no skill" value is the share of later-frozen rows in the sample (0.038 on Tune).
- **Precision at real scale:** of the warnings, how many were right, once the comparison wallets are weighted back to the whole network: 4.4 in 1,000.
- **Interval (2.5 to 8.3):** the range in which the true value probably lies (95%). We get it by resampling whole freeze batches 1,000 times.


## Part C. The five research questions in simple words

**C1. What are the five questions, in one line each?**

1. Do wallets that Tether later freezes behave differently from similar wallets beforehand?
2. How many days before the vote can that difference be seen?
3. Do these wallets form groups in the payment network, and do they show FATF's red flags?
4. Is the "frozen" label mostly about sanctions lists, and does that change the answers?
5. How much of the money reaches something like an exchange before the freeze, and what can the blockchain not tell us?

**C2. RQ1: "How different, before the freeze, is the observable activity of later-frozen wallets from that of comparable unfrozen wallets?"**

- **In plain words:** before Tether freezes a wallet, does it already behave differently from similar wallets that are not frozen?
- **How we answered it:** for each of the 87 numbers, we compared later-frozen wallets with their look-alike wallets (Set B) seven days before the vote. The gap is measured in standard units: the difference between the two averages divided by the usual spread. Because we test 87 numbers at once, some would look different by luck, so we use a correction for that (false-discovery control at 5%).
- **What we found:** yes, modestly. Later-frozen wallets have a higher share of new counterparties (0.40 standard units, over 30 days), larger biggest transfers in the last 7 days (0.31), more senders (0.31), more transfers in round hundreds (0.30), keep money longer before sending it on (0.28) and have more counterparties (0.28). All ten largest gaps pass the correction (Table 8).
- **What "0.3 standard units" means:** a modest gap. The two groups overlap a lot; no single number separates them.
- **Say:** "Yes. Even against look-alike wallets, they differ in who they deal with and how they pay, by about a third of a standard deviation."

**C3. RQ2: "How early before a freeze, if at all, do those differences show up?"**

- **In plain words:** how many days ahead can the difference be seen, and how many wrong warnings come with it?
- **How:** we scored the wallets at the eight moments, from 90 days to 1 hour before the vote. Then we replayed the Test months day by day, as if live, with a fixed number of warnings a month.
- **What we found:** the ranking signal is already there 90 days before the vote (AUROC 0.849) and grows only a little toward the vote (0.876 at 1 hour) (Table 5). In the day-by-day replay, 50 of 3,680 Test votes were caught and 17 of them early; the median lead was 3.7 days (Table 7).
- **Say:** "The signal is there three months ahead, but as a daily alarm it catches few freezes early."

**C4. RQ3: "What groups or network structures do frozen wallets form, and do any match documented red flags?"**

- **In plain words:** are later-frozen wallets linked to each other, and do they show the red flags FATF lists?
- **How:** for each red-flag rule we compared how often it fires in later-frozen wallets and in Set B (an odds ratio: above 1 means more common in later-frozen wallets). For the network, we found groups of linked wallets (Louvain communities) and checked whether wallets frozen together fall into the same groups more than chance would give.
- **What we found:** three red flags are much more common in later-frozen wallets: many counterparties in 30 days (57.5% against 24.2%; odds ratio 4.24), bursts of transfers in one hour (37.3% against 15.4%; 3.27) and many transfers a day (47.5% against 22.4%; 3.13). Two "transit account" flags are less common: very short holding time (1.3% against 4.5%) and sending out about what came in (21.5% against 35.5%). Wallets frozen together partly form network groups: adjusted Rand index 0.121, p 0.001 (Table 12).
- **What the adjusted Rand index means:** 0 is no more agreement than chance, 1 is perfect agreement. 0.121 is weak, but clearly above chance.
- **Say:** "Some FATF red flags show up clearly, especially many counterparties and bursts; batches partly form network groups, but weakly."

**C5. RQ4: "How much of the 'frozen' signal reflects sanctions-driven freezes rather than fraud or laundering, and what does that do to any conclusion?"**

- **In plain words:** are most freezes simply wallets on sanctions lists? If so, the model would only be learning "sanctions".
- **How:** we matched every frozen wallet to four public lists (the US OFAC list, the UK list, the EU list and Israel's NBCTF orders), with dates. We trained on one freeze type and tested on another. We also tried independent court labels from Taiwan.
- **What we found:** only 7.5% to 10.6% of the 9,372 frozen wallets are on any of the four lists; 89.4% are on none (Table 9). A model trained only on wallets on none of the lists ranks all Test freezes almost as well: AUROC 0.969, against 0.970 when trained on all types (Table 10). The court-label test was too small: only 3 wallets were left after our rules, so we make no claim from it.
- **Say:** "Mostly not sanctions: nine in ten frozen wallets are on no public list, and the signal holds without the listed ones."

**C6. RQ5: "What share of value reaches an apparent off-ramp before a freeze, and what can and cannot on-chain data say about the cross-border leg?"**

- **In plain words:** an off-ramp is a place where USDT can be turned into ordinary money. Before the vote, how much of the money goes somewhere like that? And what can the blockchain not show?
- **How:** we followed the USDT each later-frozen wallet sent out before the vote, one step, and two steps through "deposit-like" wallets (a wallet that passes at least 90% of a month's inflow to one wallet). The services we can name come from list F: 15 contracts (10 swap, 5 bridge) named in the protocols' own documents.
- **What we found:** by value, between 0.2% (lower bound: reaches a named service) and 25.0% (upper bound: adds deposit-like wallets whose next stop is not named); 75.0% goes where we cannot label it (Table 13).
- **What the chain cannot say:** the country, the owner, whether a deposit was paid out, or anything about a bank transfer after it. So we make no cross-border claim.
- **Say:** "Somewhere between 0.2% and 25% by value; most of the money goes where public data cannot label it, and the cross-border step is invisible on-chain."

**C7. Why these five questions?**

They come from the project brief, unchanged in meaning (plan 1.2). Together they go from "is there a difference?" (RQ1), to "how early?" (RQ2), to "what kind of pattern?" (RQ3), to "what does the label really mean?" (RQ4), to "where does the money go?" (RQ5).


## Part D. Pattern recognition

This is where most questions will come. The short version: FrostLine turns each wallet's recent payments into 87 numbers, and a model learns from past freezes which combinations of those numbers came before a freeze. It recognises resemblance to the past. It cannot recognise something it has never seen.

**D1. What do you mean by a "pattern"?**

A pattern is a combination of numbers that describes how a wallet behaved in the days before the moment we look at it. For example: "large payments, many new counterparties, sudden bursts of activity, and the money stays in the wallet". No single number makes a pattern; the model learns which combinations were common in wallets Tether later froze and rare in comparison wallets.

**D2. What are the 87 numbers exactly?**

Each is computed from the wallet's non-zero USDT transfers in the 180 days before the moment t, mostly over four windows: the last 7, 30, 90 and 180 days. Exact definitions: `src/frostline/features/columns.py`.

| Group | How many | What it measures, in plain words | FATF Annex A link |
|---|---|---|---|
| Size | 16 | Money received and sent, the median transfer, the largest transfer | none |
| Tempo | 21 | Transfers received and sent, transfers a day, active days, most transfers in one clock hour (bursts), longest quiet spell | T2, T15 |
| Counterparties | 19 | How many senders and receivers, share of money with the largest one, share of counterparties that are new | T2, T3 |
| Local network | 12 | Share of counterparties already frozen by t, share paid both ways, share of senders that also paid a frozen wallet | none |
| Pass-through | 8 | Money sent out divided by money received; money received minus money sent (net flow) | T4 |
| Dwell | 4 | Median hours between money arriving and money leaving | T4 |
| Round amounts | 4 | Share of transfers in whole hundreds of USDT | none |
| Life cycle | 3 | Days since its first transfer and since its last; sudden activation (activity in 7 days against the 180-day rate) | T16, A2 in part |

**D3. Why these 87, and not others?**

- They follow FATF's red flags where public payments can show them (Annex A of the March 2026 report), and the kinds of numbers earlier studies used (size, tempo, counterparties, pass-through, round amounts).
- Each can be computed from public TRON transfers alone, using only data from before t.
- They were fixed before any Test result and are rule 4 of the lock. Adding numbers after seeing results would be tuning on the test.

**D4. Why the windows of 7, 30, 90 and 180 days?**

To see both recent change (7 and 30 days) and long habits (90 and 180 days). 180 days is the limit because the live system reads exactly 180 days of history for each wallet, so it computes the same numbers the model learned from (plan 3.1).

**D5. How does the model find the patterns?**

The model is LightGBM, a set of 400 small decision trees. Each tree asks a few yes-or-no questions about the 87 numbers and ends in at most 15 "leaves". Here are the top questions of the kept model's first tree (read from the locked model file):

- Was the largest transfer in the last 90 days at most about 144,000 USDT?
  - If yes: was the net flow over 180 days (received minus sent) at most about 22,600 USDT? ...
  - If no: was the net flow over 180 days at most about 35,000 USDT? ...

Each new tree is built to correct the mistakes of the trees before it. A wallet's score is the sum of what all 400 trees say. The model learned from examples in the Learn months: later-frozen wallets (answer "yes") and comparison wallets (answer "no"), each with a weight.

**D6. Who decides what a pattern is: you or the model?**

The model. We chose the 87 numbers and gave it the answers (frozen later or not). We never wrote rules like "if X then warn". The red-flag checklist is the opposite: hand-written rules from FATF. We built it on purpose, to see whether learned patterns beat hand-written ones.

**D7. What patterns has the model learned so far?**

LightGBM records how much each number helped its trees, called "gain": each time a tree splits on a number, the split makes the trees' mistakes smaller, and gain adds up those improvements. We read it from the locked model file on 13 December 2026. It describes the locked model; it is not a test result.

| Group | Share of the model's gain |
|---|---|
| Size | 66.8% |
| Pass-through | 11.0% |
| Counterparties | 6.1% |
| Tempo | 4.5% |
| Local network | 3.9% |
| Dwell | 3.8% |
| Round amounts | 2.2% |
| Life cycle | 1.7% |

The ten numbers it leans on most: the largest transfer in 180 days (41.2%), the largest transfer in 90 days (18.9%), net flow over 180 days (7.1%), the largest transfer in 30 days (2.5%), the median holding time over 180 days (2.2%), net flow over 90 days (1.9%), the median holding time over 90 days (1.2%), the share of round-hundred transfers in 7 days (1.1%), pass-through over 180 days (1.0%) and the number of receivers in 180 days (0.9%). These ten give 77.9% of the gain; the 180-day windows give 60.1% and the 90-day windows 27.7%.

**In plain words:** the model mostly asks "how big were this wallet's biggest payments over the last six and three months?", then "does money stay in the wallet or pass straight through?", then "who does it deal with, and how fast?"

**D8. Then what does a later-frozen wallet look like, in plain words?**

Compared with look-alike wallets, seven days before the vote (Tables 8 and 12), later-frozen wallets tend to:

- make bigger payments;
- deal with more counterparties, and with a higher share of new ones;
- send in bursts and make more transfers a day;
- use more round-hundred amounts;
- keep money longer rather than passing it straight on.

These are tendencies, with large overlap. Many comparison wallets look like this too, which is why most warnings are wrong at real scale.

**D9. So is your model just "big transfers"?**

It leans on size, but it is much more than one number. The largest transfer in 180 days alone gives AUROC 0.753 seven days before the vote; the model gives 0.851. The difference, 0.098 (0.086 to 0.111), passed check 1 with p 0.001 (Table 4). On Tune, AUPRC was 0.490 for that one number against 0.743 for LightGBM (lock, section 5). As an alarm, though, the gap is small: 17 early catches against 14, and that is why check 2 failed.

**D10. Why does size matter so much? Is that a shortcut?**

It may partly reflect how wallets are chosen for freezing: a freeze is worth more when the wallet still holds money, so balance-like numbers can describe the issuer's choice as much as the wallet's behaviour (plan 3.2). That is why we built a second set of numbers without balance and net flow, and tested the model without them in check 4. Without balance features, check 1 still held: AUROC 0.846 against 0.753 (`reports/p5_test.json`, check 4).

**D11. How do you know the patterns are real and not luck?**

- Check 1 used a shuffle test: we shuffled the "frozen or not" answers within matched sets 1,000 times, keeping batches together. The real result beat every shuffle: p 0.001, the smallest a 1,000-shuffle test can give (Table 4).
- The RQ1 gaps pass false-discovery control at 5%: every q value is 0.0014 (Table 8).
- The model was chosen on Tune and tested once on Test, months later, under locked rules.

**D12. Does the pattern hold in harder settings?**

The ranking held in every one: without released wallets (AUROC 0.847), without wallets on the four lists (0.854), without batches of over 25 wallets (0.853), without balance features (0.846) and on the Clean version (0.849), each time above the single number (`reports/p5_test.json`, check 4). What failed every time was beating the single number on early catches, as in the main test.

**D13. FATF calls a "transit account" a red flag. Why does it point the other way in your data?**

FATF's indicator T4 describes an account used to pass large sums through. Our two rules for it (very short holding time; money out about equal to money in) fire less often in later-frozen wallets than in look-alike wallets: 1.3% against 4.5%, and 21.5% against 35.5% (Table 12). Many later-frozen wallets still hold money at the vote. We report it as we found it; the checklist kept FATF's direction, because the rules were fixed before testing.

**D14. What if a new pattern appears and the model cannot detect it?**

Then it will probably miss it at first, and we say so openly.

- **Why:** FrostLine gives a resemblance score. It recognises what looks like wallets Tether froze before. A new way of moving money that resembles no past freeze will not score high.
- **Evidence that models age:** in the Elliptic Bitcoin study, no model kept working after a dark market closed, not even one retrained at every step (Weber et al., 2019). That is why check 4 repeats the test quarter by quarter; checks 1 and 2 did not hold together in any single Test quarter (Table 4).
- **What softens it:** the 87 numbers describe general behaviour (size, speed, counterparties, holding time, links to frozen wallets), not one scheme. A new scheme that still moves money in bursts or through many new counterparties will still show in them. Every miss is counted openly (Table 7: 2,462 votes scored and missed).
- **What we would add next (not built):** retrain on a fixed schedule, for example every quarter, on the newest freezes. Each retrain would follow the same discipline: learn on older months, choose on the next months, lock, then test once on later months. We would also watch the daily lists' hit rate and the spread of scores, and retrain early if they move.

**D15. FATF publishes a new red flag. How does FrostLine learn it?**

The model does not read FATF reports; it learns from examples. A new red flag enters FrostLine in five steps:

1. **Can public payments show it?** Many FATF indicators need data we do not have: customer profiles, cash, devices, IP addresses. Of Annex A's 40 indicators, our checklist uses T2, T3, T4, T15 and T16, and our service flags use A2, A8, A9 and A10 in part. A3 needs exchange labels, which list F does not have.
2. **Write it as a number** with a written definition, computed only from data before t, with a test, as the 87 are.
3. **Add it to the checklist** as a rule, to see whether the red flag on its own helps.
4. **Run the whole test again:** rebuild the features, run the 14 leakage checks, retrain on Learn, choose on Tune, write a new lock, and test once on later months.
5. **Report it as a new version.** The results of the 5 December lock never change; any later change is labelled exploratory (lock, section 13).

The model learns a new red flag only once enough frozen wallets show it. A rule that was never tested could add many wrong warnings, and at real scale even good rules give mostly wrong ones (4.4 right in 1,000).

**D16. How would you notice that the patterns have changed?**

Today: the results by quarter (check 4), the freeze counts by quarter beside known changes in how freezes happen (Table 9: OFAC auto-freezing from late 2023, the 779-wallet batch of 12 July 2025, the March to April 2026 wave and its release, the reported end of the T3 unit in 2026), and the daily lists, judged 30 days after each one. Not built yet: an automatic alarm when the scores or the hit rate drift.

**D17. Could the model learn a wrong pattern, a shortcut?**

Yes, and four shortcuts were blocked on purpose:

- **Address format:** in the published benchmark's table, every frozen wallet is written in one format (T...) and every normal one in another (0x...). A model could learn the format. We use one format for all (leakage check L10).
- **Unlike comparison wallets:** frozen wallets are much bigger than random ones, so "big" alone separates them. Set B compares like with like. Replacing the benchmark's comparison wallets with Set B alone moves its AUROC from 0.947 to 0.880 (Table 2, step 5b).
- **Batch siblings:** wallets frozen together look alike; batches are never split.
- **Balance:** reported with and without (D10).

**D18. Can someone trick the model by sending money into a wallet?**

We tested it in a simulation on a copy of the data (nothing was sent on-chain). With planted payments of up to 10,000 USDT, no comparison wallet was pushed over the warning line (Table 11). Zero-value transfers, which anyone can write into anyone's history, are removed everywhere, and small payments from strangers are removed in the Clean version.

**D19. Can a wallet owner change behaviour to avoid the model?**

Possibly. Money sent out is the owner's own choice, so a careful owner could change it. Two things make it harder: the scores are never published, and the daily lists are sealed, so nobody can test their wallet against the model. We did not test a determined adversary; it is a limit.

**D20. Can you explain why one wallet got its score?**

Yes. LightGBM splits each score into the part each number added (its built-in feature contributions; `zoo.py`, `contributions`). For a wallet Tether has frozen, three AI agents also draft a short note from public facts, a code check compares every number in it with stored facts, and a person approves it. We never show this for a wallet that was not frozen.

**D21. Can the model say which kind of scheme a wallet belongs to?**

No. The label is only "Tether froze it"; we do not know the reason. RQ4 shows the label mixes very different freezes. Our cluster analysis describes behaviour groups and never gives a crime label.

**D22. Did you group the later-frozen wallets by behaviour?**

Yes (k-means and HDBSCAN, plan 3.5). On Test, k-means splits the 2,033 later-frozen wallets into two groups: a busy group (895, with more counterparties and more transfers received) and a quiet group (1,138). The split repeats under resampling (stability 0.98) but the groups blend into each other (silhouette 0.213, weak), and HDBSCAN finds no dense groups (`reports/p8_clusters.json`). In plain words: later-frozen wallets are not one type.

**D23. Why does the FATF checklist do so badly?**

Its AUROC is about 0.51, a coin toss, and it made 0 early catches (Tables 4 and 5). Three reasons, stated in the lock (section 12, P5 choice 7): FATF's indicators speak of large values, and no rule uses an amount; T2 and T3 each look at one direction of payments, while the rules count both; and one rule (a high share of new counterparties) can never fire, because 42% of comparison rows are already at its maximum. We kept the rules as planned, because changing a baseline after seeing the Tune months could look like tuning it.

**D24. Do you use the payment network in the patterns?**

Yes, in two ways. Twelve of the 87 numbers describe the wallet's neighbours (for example, the share of its counterparties already frozen by t). And we tested GraphSAGE, a model that learns directly from neighbours; it did not beat LightGBM on Tune and was dropped under its rule (Part G).

**D25. Why one model for all eight moments, not one per moment?**

One model keeps all the examples together and makes the moments comparable (lock, section 12, P5 choice 1). Eight separate models would each learn from an eighth of the data and give eight different stories.

**D26. Does a high score mean the wallet will be frozen?**

No. It means the wallet resembles wallets that were later frozen. At the warning line, 4.4 in 1,000 warnings were right. A freeze is the issuer's decision.


## Part E. Data: sources, split, leakage, cleaning and quality

**E1. What data do you use, and where does it come from?**

Only public data (plan 2.1; `data/raw/SOURCES.md`):

| Source | What we take | Size |
|---|---|---|
| Google BigQuery, public TRON dataset (`goog_blockchain_tron_mainnet_us`, table `decoded_events`) | Every USDT transfer touching our chosen wallets, January 2024 to October 2026 | 22,186,484 transfers in 34 monthly files |
| TronGrid API (TRON's public data service) | Tether's freeze, release and destroy events; the votes in Tether's multisig wallet; live events; each listed wallet's history for the daily lists | 11,728 freeze, release and destroy events; 12,052 vote proposals; 11,918 executions (to 26 November 2026) |
| OFAC, UK, EU sanctions lists; Israel's NBCTF orders (via OpenSanctions) | Wallets on public lists, with dates | 352, 49, 3 and 688 wallets |
| Taiwanese court labels (Mendeley dataset) | An independent label test | 640 TRON wallets |
| Zenodo record of the Early Detection study | The published benchmark we rebuilt | 16,461 wallets |
| List F, built by hand from protocols' own documents | Named swap and bridge contracts | 15 contracts |

**E2. Why public data only?**

Anyone can check every number, no private data is needed, and no person is identified. The same rule is a limit: we cannot see owners, countries or bank payouts.

**E3. How do you know when Tether froze a wallet, and when the vote was?**

From Tether's own contracts. A freeze is an `AddedBlackList` event of the USDT contract. The vote is a `Submission` event in Tether's multisig wallet. A freeze and the confirmation that caused it share one transaction, which links each freeze to its vote (`docs/data-dictionary.md`, section 1). Our registry reproduces outside counts: 8,017 events and 7,987 wallets to 12 August 2026 (Bitquery), 8,206 still frozen on 8 November (FreezeCheck) and 447 releases on 14 May 2026 (plan 2.2).

**E4. Why cut the data at the public vote and not at the freeze?**

Because on TRON the vote is public before the freeze: a proposal sits on the chain, visible to anyone, until a second key holder confirms it. Data after the vote may reflect the vote itself, for example an owner moving money after seeing it. So the nearest moment we use is 1 hour before the vote, and nothing at or after that time enters any number (lock, rule 2). The published tools cut at the freeze or one hour before it.

**E5. How is the data split?**

By time, never at random (lock, rule 6; plan 2.7):

| Period | Votes from | Later-frozen wallets | What happens there |
|---|---|---|---|
| Description only | before 1 July 2024 | 1,046 | Only described: it gives the history behind Learn's earliest moments |
| Learn | 1 July 2024 to 30 September 2025 | 3,701 | The models learn here |
| Tune | 1 October to 31 December 2025 | 573 | The model, its settings, the warning line and the live screen are chosen here |
| Test | 1 January to 31 October 2026 | 3,794 (3,680 votes judged in the replay) | Scored once, after the lock |
| Held out | 1 November to 4 December 2026 | 61 votes judged | Pulled and scored once, after the lock |
| Daily lists | 5 to 14 December 2026 | – | One sealed list a day |

**E6. Why split by time and not at random, or with cross-validation?**

1. Real use is always on the future, so the test must be on later months.
2. Wallets frozen together look alike. In a random split, a batch's siblings land on both sides, and the model recognises the sibling, not the pattern.
3. Freezing habits change over time (Table 9). A random split hides that.
4. Random splits flatter results: a re-test of the Elliptic++ data found the F1 score fell from 0.846 to 0.291 once future information was removed (plan 1.4). StableAML split its wallets at random.

Ordinary cross-validation mixes months in the same way, so we use one later period (Tune) to choose and a still later one (Test) to judge.

**E7. What is a batch, and why is it never split?**

Wallets whose votes came 10 minutes apart or less. 78% of frozen wallets sit in batches of five or more, and one batch held 779 wallets (plan 1.4). Batches never cross a period edge (check L11). Each batch's weight in learning is capped at that of 25 wallets, so one huge batch cannot dominate, and every interval is computed by resampling whole batches.

**E8. How do you make sure the model never sees the hidden answer during training?**

This is the leakage question. The answer in one line: **every number is computed "as of" its moment, the comparison wallets are chosen "as of" that moment, and the Test months were locked away until the rules were fixed.** Fourteen automatic checks guard it. They run in the pipeline, a failure stops the run, and all fourteen passed on 2 December and again in the rerun of 10 December (`data/interim/features/p4_leakage.json`; plan 2.6):

| Check | The risk, in plain words | What we do, and what the check found |
|---|---|---|
| L1 | Using activity from after the vote was public | Cut at 1 hour before the vote. Found: 0 observations used a transfer at or after their moment; 200 recounted by hand, 0 differences |
| L2 | Money arriving after the freeze | Excluded by L1. Found: 0 such transfers used |
| L3 | Picking comparison wallets by their later activity | Drawn only from the fixed hash sample, active in the 30 days before t. Checked on all 1,290,880 Set A rows |
| L4 | Calling a wallet "never frozen" with today's knowledge | Judged at the moment t. 192 comparison rows are wallets voted on later: correct, since nobody knew then |
| L5 | Neighbours' freezes that happened later | A neighbour counts as frozen only if its freeze was public by t. 200 recomputed, 0 differences |
| L6 | Release or destroy facts as features | Never a feature. Found: none among the columns |
| L7 | List or tag facts added later | A dated fact is used only after its date; undated facts never pass. Found: 0 undated facts let through |
| L8 | Future links in the network | The network is rebuilt at each t through one "as of" filter. 200 recomputed, 0 differences |
| L9 | Fitting or tuning on test data | Fitted on Learn, tuned on Tune. No Test moment falls before Learn ends |
| L10 | Address format giving the answer away | One format for every wallet. 0 wallets in another format |
| L11 | Batch siblings in two periods | Batches never split. Found: 0 batches in two periods |
| L12 | Wallets voted on, never frozen, used as normal ones | They leave the comparison pool at their vote. 0 such rows after a vote |
| L13 | Balance as a shortcut | Every headline also shown without balance features |
| L14 | Choosing the analysis after seeing the Test | The analysis lock. The code refused to read the Test features until the lock was recorded |

**E9. You say the time before the vote is hidden. What exactly is hidden?**

Nothing before the vote is hidden; everything from the vote onward is. For each later-frozen wallet the model sees up to 180 days of payments that end at the moment t, which is 1 hour to 90 days before the vote. It never sees the vote, the freeze, a release, a destruction, or any later payment. It also never sees the answer itself: whether a wallet was frozen is only the label it learns from, never one of its inputs.

**E10. How do you know the code really did this?**

The checks count, not assume: for example, 200 observations were recounted from the raw transfers with no difference (L1). Unit tests run every rule on made-up data (472 tests pass). And the rerun from raw data on 10 December rebuilt the cleaned transfers exactly and passed all fourteen checks again (`progress.md`, section 10).

**E11. Is it a leak that a comparison wallet can be frozen later?**

No, it is the correct design (risk-set sampling, plan 2.5). At the moment we look, nobody knew that wallet would be frozen, so it is a fair comparison wallet then. Removing it would use knowledge from the future. It happens rarely: 192 rows (L4).

**E12. How did you clean the data?**

In this order (plan 2.3 to 2.5; `data/interim/transfers/summary.json`):

1. **Only the real USDT contract.** Counterfeit tokens never enter.
2. **Zero-value transfers removed** everywhere and counted apart: 261,388. Anyone can write one into anyone's history for free.
3. **Small payments from strangers marked.** An inflow of up to 10 USDT counts as "planted" when its sender, by t, has never sent more than 10 USDT and was never paid by the wallet. They are removed in the Clean version and kept in the Full version. There were 2,219,056 small inflows; 483,382 came from look-alike senders, whose address copies the start and end of a real counterparty's (a known trick).
4. **One address format.** BigQuery's form (0x...) converted to TRON's (T...), 4,334,378 addresses.
5. **Duplicates:** none found.
6. **Very busy wallets left out** of both groups, since they behave like services: over 1,000 counterparties in 90 days, or over 5,000 transfers in 30 days.
7. **Output guard.** A wallet-month with over 5,000 transfers came back as totals only (316 wallet-months), so an exchange's hot wallet could not flood the pull.
8. **Not enough history.** A wallet with fewer than 3 real payments since January 2024, or none in the 30 days before t, is set aside and counted; a set-aside later-frozen wallet counts as a miss.
9. **First freeze only;** the USDT contract's own address and 29 early freezes without a vote removed.

After cleaning, 21,925,096 transfers remain.

**E13. Why 10 USDT for the small-payment line?**

The usual lures in address poisoning are 1 to 5 USDT (FreezeCheck), and a 0.01 USDT filter caught only 413 of 1,880 small deposits in our samples (plan 2.4). The line is a choice, so the plan repeats results at 1 and 100 USDT.

**E14. How did you check the data's quality?**

Eight checks, all passed (`data/interim/bigquery/p3_quality.json`):

1. **Schema:** all 34 monthly files have the right columns and types.
2. **Months:** 34 of 34 present, each from the fixed seed list.
3. **Window:** no transfer outside its month or in the held-out period.
4. **Row counts:** each month's counts agree with the query's own totals.
5. **Duplicates:** 0.
6. **Balances:** of 979 destructions of frozen USDT in the pull, our rebuilt balance matched the destroyed amount for 836 (86.8%), and was never higher. A lower figure is expected when part of a wallet's history lies before our data start (1 January 2024).
7. **TronGrid spot check:** 200 of 200 transfers matched TronGrid.
8. **The benchmark's gap:** the 1,061 frozen wallets missing from the Zenodo table are all explained: 718 are the 12 July 2025 batch and 343 had no USDT transfer.

**E15. How did you choose the comparison wallets?**

From a fixed 1-in-200 sample of all wallets: a wallet is in the sample when the SHA-256 fingerprint of its address, cut to its leading four bytes and read as a number, divides exactly by 200. So the choice cannot depend on activity or on time. At each moment of a later-frozen wallet we draw about 20 wallets that were active in the 30 days before and not voted on yet (Set A). From those, about 5 are matched to it on days since the last transfer, transfers and USDT moved in 180 days, and first-seen month (Set B).

**E16. Why a 1-in-200 sample, and not all wallets?**

Size and cost. Between 9.4 and 12.5 million wallets used USDT on TRON each month of our pull (`p3_quality.json`). The sample gives 47,000 to 63,000 a month, which fits inside BigQuery's free tier, while still giving enough wallets to estimate the real number of wrong warnings.

**E17. Why weights?**

Each sampled wallet stands for many real ones, so Set A rows are weighted by 200 × 3 × the pool size ÷ the wallets drawn, to rebuild the true mix of the network. Later-frozen rows weigh min(1, 25 ÷ batch size), so a big batch counts as at most 25 wallets (lock, section 12).

**E18. The classes are very unbalanced. How do you handle it?**

In the real network about 1 in 27,000 active wallets is frozen in a month (plan 6.7). We do not train on that mix: we compare each later-frozen wallet with about 20 comparison wallets, and use weights. We evaluate at the real mix: the weights restore it, which is why precision falls to 4.4 in 1,000. We never use accuracy: a model that says "never frozen" to everyone would be right 99.99% of the time and useless.

**E19. How many observations do you have?**

1,355,424 wallet-moments: Learn 621,768, Tune 96,264, Test 637,392 (`docs/data-dictionary.md`). Each has two versions, Full and Clean, so the feature files hold twice as many rows.

**E20. What do you do with missing values and extreme values?**

LightGBM handles missing values itself and is not upset by extreme values, since trees only ask "above or below". For logistic regression and the neural network, each number is first compressed with sign(x) × log(1 + |x|), missing values are set to the Learn median, and numbers are standardised on Learn rows only, so nothing from Tune or Test leaks into the scaling (`zoo.py`).

**E21. What about wallets with no activity before their freeze?**

They cannot be warned from payments, so we count them openly as "not warnable" and as misses. In Learn, 908 of 3,701 later-frozen wallets were not warnable; 718 of them are wallets of the 779-wallet batch of 12 July 2025 that had no USDT transfer at all in our data (`p4_summary.json`; plan 2.7). On Test, 342 votes were missed because of too little history and 826 because the wallet was not active (Table 7).

**E22. Are released wallets a problem for the labels?**

They show the label is noisy: 1,004 frozen wallets were later released, 447 of them on one day, 14 May 2026 (Table 9). We keep a wallet's first freeze as the label, and check 4 repeats the test without released wallets (ranking AUROC 0.847, `p5_test.json`).

**E23. Why do the data start on 1 January 2024?**

That is the window of our BigQuery pull, set by size and by the free tier (plan 2.3). January to June 2024 serve only as history, so the moment nearest the vote always has 180 days behind it.

**E24. How much did the data cost?**

Nothing. The main pull billed 666.3 GB, inside BigQuery's free 1 TiB a month, and every query was sized by a dry run first and capped at that size (`bq.GuardedClient`). TronGrid's free key has a daily quota, guarded in the code.

**E25. Is the data reproducible?**

The steps are. The rerun from raw data on 10 December rebuilt the registry, the lists, the seed list and the cleaned transfers exactly, and passed every check. The model files came out with other bytes, and the neural network trained to a different network on another laptop (Part G, G6).


## Part F. "Open this file": what each data file holds

**F1. "Open this Excel file": before opening any file**

There are no Excel files in the project. The tables are Parquet files, a compact format for large tables that is read with code (the command in F4), and a few CSV files, which Excel can open. Excel also holds at most 1,048,576 rows on a sheet, while the cleaned transfer table has 21,925,096. Of the CSV files, show only `data/MANIFEST.csv`; the others come from outside sources, and most hold wallet addresses or names.

Many data files hold full addresses of wallets that were never frozen. Our rules forbid showing those on screen. If asked to open one, say: *"This file holds addresses of wallets that were never frozen, and our rules say we never show those. Here is the same file in our data dictionary, with its columns and row count."* Then open `docs/data-dictionary.md`, or run the command in F4, which shows only the columns and the number of rows.

**F2. Files that are fine to open on screen**

| File | What one row is, and what to say |
|---|---|
| `reports/tables.md` | All results, Tables 1 to 15, each read from a report file, never typed in |
| `docs/data-dictionary.md` | Every data file: what one row is, each column, which step writes and reads it |
| `docs/analysis-lock.md` | The ten rules, models, line and checks fixed on 5 December |
| `data/MANIFEST.csv` | One row per data file on the master laptop: path, bytes, SHA-256 fingerprint, rows (164 files) |
| `data/raw/SOURCES.md` | Each source with its link and licence |
| `data/interim/features/p4_leakage.json` | The fourteen leakage checks with their counts; all passed |
| `data/interim/bigquery/p3_quality.json` | The eight data quality checks; all passed |
| `data/interim/features/p4_summary.json` | Observations by period, group and status; Set B pairs |
| `data/interim/transfers/summary.json` | Transfer counts: kept, zero-value, small inflows, look-alike senders |
| `data/interim/features/features-{learn,tune,test}.parquet` | One observation in one version (Full or Clean): an id and the 87 numbers. No address. Learn has 1,243,536 rows, Tune 192,528, Test 1,274,784 |
| `data/interim/features/set_b.parquet` | One matched pair: a later-frozen observation's id, its Set B partner's id, and the hours between them. No address |
| `data/interim/features/diagnostics-*.parquet` | Counts of planted and zero-value transfers per observation, for the planting study only; never model inputs |
| `data/interim/registry/events.parquet` | One freeze, release or destroy event: kind, wallet, time, transaction, block, amount destroyed (frozen wallets only) |
| `data/final/models/*.joblib` | The 21 fitted models (7 kinds × 3 feature sets). The kept one is `lightgbm-with_balance.joblib`: 400 trees, 87 inputs |
| `reports/*.json` | Each step's results, counts only |
| `trial/YYYY-MM-DD/root.json` | A sealed list's date, data cut-off, size and Merkle root. It names no wallet |

**F3. Files not to open on screen**

| File | Why not, and what it holds |
|---|---|
| `data/raw/bigquery/pull/YYYY-MM.parquet` | Raw transfers between all kinds of wallets: sender, receiver, amount, time; 34 monthly files |
| `data/interim/transfers/transfers.parquet` | The 21,925,096 cleaned transfers, with the planted-payment marks |
| `data/interim/features/observations.parquet` | One wallet at one moment, including the comparison wallets' addresses |
| `data/final/seed_wallets.csv` | The 19,348 wallets fixed before the pull, most never frozen |
| `data/interim/registry/wallets.parquet` and `proposals.parquet` | The freeze registry; it also holds 44 wallets that were voted on but never frozen |
| `data/interim/lists/*`, sanctions files, court labels | Listed wallets, many never frozen; the UK and EU files also hold names, which our code drops when it loads them |
| `data/raw/zenodo_24031003/model_data.parquet` | The benchmark's 16,461 wallets, 9,249 of them its never-frozen "normal" wallets |
| `data/interim/kg/*` | The evidence graph: dated facts and payments between wallets |
| `data/raw/list_f.csv` | Contract addresses of named services; describe it instead |
| `trial_store/` | The sealed lists and their salts. Never opened, never shown |

**F4. A command that shows a file's columns and rows, and no content**

```
uv run --all-extras python -c "import polars as pl; f='data/interim/features/set_b.parquet'; print(pl.read_parquet_schema(f)); print(pl.scan_parquet(f).select(pl.len()).collect().item(), 'rows')"
```

Change the path in `f='...'` to any Parquet file. For a file with no address (the features, Set B, diagnostics), five rows can be shown with `print(pl.read_parquet(f, n_rows=5))`.

**F5. "Look at this row of the features file. What does it say?"**

Each row is one wallet at one moment, in one version. `obs_id` links it to its observation; `version` says Full (every non-zero transfer) or Clean (planted payments removed). Then 87 numbers, named by what they measure and their window: `max_usdt_30d` is the largest transfer in the 30 days before the moment, `new_share_7d` is the share of the last week's counterparties not seen in the 180 days before, `per_day_7d` is transfers a day in the last week, `dwell_median_hours_90d` is the median hours money stayed before leaving, over 90 days. An empty value means it cannot be computed, for example a holding time for a wallet that sent nothing.

**F6. "What is in the freeze registry?"**

One row per wallet Tether froze or voted to freeze (9,416 as locked): the time of the earliest vote (S), whether that vote was carried out, the earliest freeze, how many freezes, the minutes from vote to freeze, any release, any destruction and its amount, the batch and its size, and the period it falls in (`docs/data-dictionary.md`, section 2). The registry today holds more wallets, as each daily run adds new votes and freezes; the Test step always reads the locked copy.

**F7. "What is in the raw TronGrid files?"**

Each line is one event exactly as TronGrid returned it: block number and time, the transaction, and the event's arguments (for a freeze, the frozen wallet; for a destroy, the wallet and the amount). The files only grow; a pull adds the events not yet held. Freeze, release and destroy events name only frozen wallets; the file of votes never carried out names their target wallets, some of them never frozen, so do not open it on screen.


## Part G. Models and technology: why this and not that

**G1. Describe the architecture in simple words.**

Eight parts on three paths, from public data on the left to one dashboard on the right, as on the architecture slide:

- **Study path:** (1) public data: BigQuery's USDT transfers, the sanctions lists, the Zenodo benchmark, TronGrid's votes and freezes; (2) ingest: raw files kept, checked and fingerprinted (Pandera, SHA-256); (3) pipeline: registry, matching and the 87 numbers, and a failed check stops it (Dagster, Polars); (4) model: LightGBM kept, then every rule locked (LightGBM, MLflow); (5) daily list: scored, sealed and stamped on Bitcoin (Merkle tree, OpenTimestamps); then (8) the dashboard.
- **Explain path:** facts on frozen wallets go from the pipeline to (6) the AI case notes: three agents draft a note, a person approves it (LangGraph, Qwen on Ollama); then to the dashboard.
- **Live path:** TronGrid goes straight to (7) the live service: votes, freezes and transfer counts as they happen (Server-Sent Events); then to the dashboard.
- **Under all of it:** checks on every change: pytest, Ruff, pre-commit hooks, GitHub Actions and pinned lock files. The dashboard is React and TypeScript, served by FastAPI.

**G2. Where is the AI?**

In two places. Machine learning (LightGBM) makes every score. Three AI agents, using a language model that runs on the laptop, draft short notes on wallets Tether has frozen. The agents explain results; they never produce one, never give a score, and a person approves every note.

**G3. Why LightGBM?**

1. **Evidence:** on tables of numbers, tree models are hard to beat. On 45 datasets, tree models outperformed deep learning on medium-sized tabular data (Grinsztajn et al., 2022). On blockchain data, a random forest beat a graph network (Weber et al., 2019), and trees beat graph models on Ethereum stablecoins (StableAML, Juvinski et al., 2026).
2. **Our own test:** on Tune it found the most right warnings (12) and had the highest AUPRC at 7 days (0.743) of the models we compared (lock, section 5).
3. **Practical:** it is fast, handles missing values itself, needs no scaling, and splits each score into the part each number added, so it can be explained.
4. **Fair comparison:** the published benchmark also uses gradient-boosted trees (scikit-learn's `HistGradientBoostingClassifier`), so we compare like with like.

**G4. Which models did you compare, and how did they do?**

All fitted on Learn and compared on Tune, seven days before the vote (lock, section 5):

| Model | What it is | Tune AUPRC | Right warnings in the Tune replay |
|---|---|---|---|
| **LightGBM, 15 leaves (kept)** | 400 small decision trees | 0.743 | 12 |
| GraphSAGE | A neural network that learns from a wallet's neighbours | 0.734 | dropped under its rule |
| Neural network (MLP) | Two hidden layers, 64 and 32 units | 0.729 | 11 |
| Logistic regression | One weighted sum of the numbers | 0.684 | 4 |
| Strongest single number | Largest transfer in 180 days | 0.490 | 2 |
| Activity only | Transfers a day over 30 days | 0.264 | 0 |
| FATF checklist | Count of red-flag rules that fire | 0.179 | 0 |
| Random | A coin toss | 0.038 | 0 |

The rule, fixed before Test: keep the model with the most right warnings on Tune at 1,000 warnings a month.

**G5. LightGBM won on Tune. Isn't it too early to say GraphSAGE or a neural network would not do better on Test?**

Yes, it is possible that they would do as well or better on Test, and we do not claim otherwise. We claim something narrower: we chose one model by a rule fixed in advance, then tested it once. That is what makes the Test result believable.

- **Why Test did not choose the model:** if we had run every model on Test and kept the winner, Test would have become a second Tune period. With several models tried on the same months, one looks good partly by luck, and its score is inflated (the multiple-comparisons problem; "data snooping" in Arp et al., 2022). So the lock says: choose on Tune, test once.
- **How close it was:** Tune AUPRC 0.743 for LightGBM, 0.734 for GraphSAGE, 0.729 for the neural network; right warnings 12 against 11. We say openly that the lead was narrow.
- **What the literature expects:** trees usually beat neural networks on tables of numbers (Grinsztajn et al., 2022), and graph models have not beaten trees on blockchain data (Weber et al., 2019; StableAML; a Bitcoin re-test found graph structure can hurt as the data change over time, Maganti, 2026).
- **What a better model would still face:** check 2 asks to beat simple rules on early catches, and the base rate (about 1 in 27,000) limits any model's share of right warnings.
- **What we can still do:** score the other models on Test as exploratory results, clearly labelled, without changing the locked verdict. We have not done this.

**G6. In the rerun, the neural network won 15 to 12. Doesn't that undo your choice?**

No, but it shows the choice was close. On 10 December the models were retrained from raw data on another laptop. LightGBM gave the same 12 right warnings; the neural network gave 15 instead of 11, so the Tune rule would then have kept it. The cause: PyTorch trained a slightly different network on that laptop, from the same data and the same five seeds. The Test results stand, because they were scored once with the locked model files, whose fingerprints were checked. We report the rerun as exploratory (`reports/p13_rerun.json`; `progress.md`, section 10).

**G7. Why not combine the models into an ensemble?**

A mix would have been one more candidate to fix before the Tune months, and building one after the Test results would let the test choose the model. LightGBM is already an ensemble: a sum of 400 trees (interim report, section on the Tune results). Keeping one model also keeps each score explainable.

**G8. Why not XGBoost, CatBoost or a random forest?**

XGBoost and CatBoost are the same family as LightGBM (gradient-boosted trees); there was no reason for a second tree library (plan 8.2). A random forest is another tree model; we kept the ladder to one model of each kind (linear, trees, neural network, graph network), because every extra candidate chosen on Tune makes the choice less trustworthy. The studies that found random forests strong (Weber et al., 2019; Elmougy and Liu, 2023) support tree models in general.

**G9. What is GraphSAGE, and why did you try it?**

A neural network that learns about a wallet from its neighbours: it samples the wallets it paid or was paid by, and combines their numbers with its own (Hamilton et al., 2017). It can score wallets it never saw in training, which matters because new wallets appear every day. Ours respected time: neighbours only from payments before t. Settings: one step of neighbours over 90 days, at most 25 neighbours (6.4 on average), one layer, mean aggregation, 32 hidden units, five seeds (`reports/p5_graphsage.json`).

**G10. Why did GraphSAGE not help?**

It reached AUPRC 0.734 against LightGBM's 0.743; the difference, −0.009 (−0.037 to 0.018), did not have its lower bound above zero, so under its rule it was tested and dropped (lock, section 5). Our best reading, which we did not test: twelve of the 87 numbers already describe the neighbourhood (for example, the share of counterparties already frozen), and the wallets had few visible neighbours, 6.4 on average.

**G11. Why GraphSAGE and not another graph network, such as GCN or GAT?**

A GCN learns over one fixed graph, while our graph changes every day and new wallets keep arriving. GraphSAGE samples neighbours and can score unseen wallets. We tried one graph model, as we tried one model of each kind.

**G12. Why a small neural network (MLP), and how is it built?**

Neural networks are a course topic, and the fair way to ask "would deep learning do better?" is to test one on equal terms. Two hidden layers (64 and 32 units), dropout 0.1, the Adam optimiser, 15 passes over the data (at least 1,500 steps), and five seeds averaged, since a single run depends on its random start (lock, section 12).

**G13. Why logistic regression, and why the floors?**

Logistic regression is simple and explainable, and it is FreezeCheck's choice, so it compares us with what an existing tool uses. The random and activity-only floors show what no skill looks like. The strongest single number and the checklist show what a supervisor could do today without machine learning.

**G14. How were the settings tuned?**

Only on Tune, by AUPRC seven days before the vote, over small grids fixed in the code: LightGBM 15, 31 or 63 leaves; logistic regression C of 0.1, 1 or 10; the neural network's weight decay 0.0001 or 0.001 (lock, section 5). LightGBM's other settings were fixed in advance: 400 trees, learning rate 0.05, at least 50 rows per leaf, 80% of rows and of numbers per tree.

**G15. Why tune by AUPRC but choose by right warnings?**

AUPRC is a smooth measure on the sample, fine for choosing settings. The real job is a daily alarm with a fixed number of warnings, so the final choice used the measure closest to that job: right warnings in a day-by-day replay of Tune at 1,000 warnings a month.

**G16. Why these tools, and not others?**

| Tool | What it does for us | Why it, and what we did not choose |
|---|---|---|
| Python | Pipeline, models and services | One language for all of it |
| Polars and Parquet | Read, clean and compute 87 numbers over 22 million transfers | Fast on large tables on a laptop; Parquet is compact |
| Pandera | Checks each month's columns and values | Simple; Great Expectations was heavier than needed |
| Dagster | Runs the 20 steps in order, with 24 blocking checks | Its blocking checks match our rule "a failed check stops everything", and its view of what depends on what helps four people. Prefect, Kedro and Hamilton are good tools; Dagster stayed for those two reasons |
| LightGBM | Every score | G3. XGBoost and CatBoost: no reason for a second tree library |
| scikit-learn | Logistic regression, k-means, HDBSCAN, AUROC, AUPRC | The standard toolbox |
| PyTorch and PyTorch Geometric | The neural network and GraphSAGE | The standard libraries for both |
| NetworkX | Network measures and Louvain communities | Open licence; igraph and leidenalg are GPL (copyleft) |
| MLflow | Records every training run, its settings and results | Lets anyone trace a model |
| DuckDB | The evidence graph's tables and the live messages | A small database inside the program. A graph database (Neo4j, Kuzu) was not needed: our graph fits in tables, Neo4j needs its own server, and Kuzu's repository was archived in October 2025 |
| FastAPI and Server-Sent Events | Read-only API and the live stream | One-way pushing from server to page is all we need |
| React, TypeScript, Vite; D3, sigma.js, three.js | The dashboard | Widely used; draw charts, networks and 3D |
| Ollama with a Qwen model | Runs the AI agents' language model on the laptop | Free, and no data leaves the laptop; a paid API would cost money and send data out |
| LangGraph | Runs the agents in a fixed order, with two tries and a stop for a person | The loop is a small graph; Pydantic AI was considered |
| Merkle tree (RFC 6962) and OpenTimestamps | Seal the lock and each daily list | Free and public; a stamp on Bitcoin cannot be back-dated |
| uv, Ruff, pytest, pre-commit, GitHub Actions | Pinned versions, code checks, tests, blocked commits | DVC was more setup than a checksum manifest for four people |

**G17. Why BigQuery and TronGrid, and not your own TRON node?**

BigQuery holds a public copy of TRON, so 34 months of USDT transfers came from one query a month, inside the free tier. TronGrid gives Tether's events, live data and a wallet's recent history with a free key. Running our own node would have taken much more storage and time. A smaller free source (the SQD portal, about 50 MB a month) was too small (plan 2.1).

**G18. Is this production-grade software?**

It is built like it:

- 472 automated tests, run on every push by GitHub Actions; code style checks (Ruff).
- 24 blocking checks in the pipeline, among them the leakage and data quality checks; a failure stops the run.
- Pre-commit checks block data files, keys and sealed lists from entering the repository.
- Every data file is fingerprinted (164 files in `data/MANIFEST.csv`); the lock fingerprints the model files, and the Test step refused any other file.
- Pinned versions of every library (`uv.lock`, `dashboard/pnpm-lock.yaml`).
- A read-only API that gives a wallet's evidence only if Tether has frozen it; checks that scan every report for addresses of never-frozen wallets (`qa.never_frozen`) and for banned words (`qa.wording`).
- Quota guards on BigQuery and TronGrid. The live service ran 24 hours with "no problems" on 8 December.

Honest gaps: it runs on laptops, not a server, and the daily lists depended on one laptop being awake; days were missed (Part J).

**G19. How does the live part work?**

A live service listens to TronGrid for new transfers, votes and freezes as they happen, stores each message in DuckDB and pushes it to the dashboard with Server-Sent Events. A recorded mode replays a saved recording, and it is always labelled with its date and time, never shown as live.

**G20. Why does the daily list screen only 3,000 wallets?**

Because of TronGrid's free quota. Reading a wallet's history took about 4.7 calls, and TronGrid refused our key after about 15,000 calls in one day. So a run has a budget of 13,000 calls, about four hours, which reaches the top 3,000 wallets by USDT moved in the last 7 days (lock, sections 6 and 11).

**G21. What does it cost to run?**

Nothing beyond our laptops: BigQuery's free tier, TronGrid's free key, open-source tools and a language model that runs locally.

**G22. Could it work for Ethereum or other stablecoins?**

The method could, the data step would change. The method needs a public moment before the freeze; on Ethereum, Wu et al. (2026) measured a median public wait of 5.3 hours between proposal and execution in 116 larger cases. It would need a new pull, a new registry and a new lock. We have not built it.

**G23. What do the AI notes do, and can the AI make up numbers?**

Three agents work in order. The fact finder reads only facts that were public at the moment t. The doubter argues against the score (planted payments, thin history, busy wallet, batch effect). The writer writes 80 to 150 words with both sides, under the wording rules. Then plain code compares every number and date in the note with the stored facts; a mismatch sends it back, and after two failed tries a fixed template is used. A person approves every note. In the 20-note test of 4 December, 16 notes passed the number check at once, 2 on the second try and 2 fell back to the template (`reports/p9_helpers.json`). Notes exist only for wallets Tether has frozen.


## Part H. Results, the four checks and the verdict

**H1. What is AUROC, in simple words?**

Pick one later-frozen wallet and one look-alike comparison wallet at random. AUROC is how often the model gives the later-frozen one the higher score. 0.5 is a coin toss; 1.0 is always right. Seven days before the vote ours is 0.851: 85 times in 100.

**H2. What is AUPRC, and why also use it?**

It measures how clean the top of the ranked list is, which matters more than the middle when you only look at the top. Its "no skill" level is the share of later-frozen rows, 0.038 on the Tune sample. We used it on Tune to compare models.

**H3. Why not accuracy?**

Freezes are very rare: about 370 wallets a month in 2026 against a reported 10 million or more monthly active stablecoin users on TRON, roughly 1 in 27,000 (plan 6.7). A model that never warns would be right 99.99% of the time and useless.

**H4. What is the warning line, and why 1,000 warnings a month?**

The score above which a wallet is warned: 0.9585. It was set on Tune so that, scoring every day and warning a wallet again only after 30 days, about 1,000 new warnings come out a month across the network: about 33 a day, which a small team can read (plan 6.7). Results are also shown at 100 and 500 a month.

**H5. When is a warning right, early or wrong? Why 30 days and 7 days?**

Right: the public vote on that wallet started within 30 days after the warning. Early: right, and the vote came at least 7 days after it. Wrong: no vote within 30 days (lock, section 10). Seven days, because timing decides how much money a freeze holds: on Ethereum, a freeze within an address's first week kept 59 cents per dollar received, against 12 cents after 180 days (Bitquery; plan 6.7). A week's warning is when it could matter.

**H6. Why are only 4.4 in 1,000 warnings right?**

Because the event is so rare. Even a good ranking, applied to millions of wallets to find a few hundred, gives mostly wrong warnings. This is the base-rate problem. 4.4 is a lower bound: some warned wallets may still be frozen later, and they count as wrong today.

**H7. What were the four checks, and how did each go?**

All four were fixed before testing and made seven days before the vote (Table 4):

| Check | The question | Result | Passed |
|---|---|---|---|
| 1. Real | Does the model rank better than the strongest single number, against look-alike wallets? | 0.851 against 0.753; difference 0.098 (0.086 to 0.111); p 0.001 | Yes |
| 2. Better | Does it catch more votes early than the checklist and the single number, at the same workload? | 17 against 0 for the checklist (difference 8 to 28: passed); 17 against 14 for the single number (difference −13 to 19: not passed) | No |
| 3. Useful | Would a reviewer gain from it, at a 4% yield line? | Net benefit just below zero | No |
| 4. Strong | Do checks 1 and 2 hold in harder settings and in three of four quarters? | Check 1 held in every setting; check 2 in none | No |

**H8. You beat the checklist 17 to 0. Why does the verdict say "no better than a checklist"?**

Check 2 needs the model to beat both simple baselines, the checklist and the strongest single number, with the lower end of each interval above zero. It beat the checklist clearly (17 against 0). It did not beat the single number with confidence: 17 against 14, interval −13 to 19, which includes zero. So check 2 failed, and the lock's sentence for "check 1 passes at seven days, check 2 fails" is "It is real, but no better than a checklist." We say the sentence exactly as fixed, and then explain it.

**H9. What is net benefit (check 3), and why 4%?**

A warning is worth acting on only if enough warnings are right to pay for checking the wrong ones. At a 4% line, a warning must be right at least once in 25 (40 in 1,000). Ours were right 4.4 times in 1,000, so the net benefit is just below zero. The 4% comes from outside: nineteen US banks reported about 16 million alerts and over 640,000 reports to the authorities in 2017, which is 4% (Bank Policy Institute; plan 6.7). Known before the lock: on Tune it was already 6.5 in 1,000.

**H10. Why did check 4 fail?**

Check 4 asks that checks 1 and 2 hold again in each harder setting. Check 1 held in all of them (for example 0.846 without balance features, 0.849 on the Clean version). Check 2 failed in all of them, for the same reason as in the main test: the single number came close on early catches (`p5_test.json`).

**H11. So did the project fail?**

No. The question was whether an early signal exists and whether it is useful at the network's real scale, and we answered both under rules fixed in advance. The signal is real and present three months ahead; as an alarm it is not yet useful. The test itself is a contribution: judged the same way, a published benchmark falls from 0.965 to 0.871.

**H12. What is the AUC waterfall?**

We started from the published benchmark and changed one thing at a time, to see where its high score comes from (Tables 1 and 2):

| Step | AUROC |
|---|---|
| 1. The benchmark rebuilt from its own files (behavioural model) | 0.965 |
| 2. Without the numbers that rebuild the balance | 0.948 |
| 2. On our own pull (the anchor) | 0.947 |
| 3. Data cut at the public vote | 0.946 |
| 4. Our cleaning of planted payments | 0.947 |
| 5a. Comparison wallets from Set A | 0.960 |
| 5b. Comparison wallets from Set B, the look-alikes | 0.882 |
| 6. Each batch's weight capped | 0.883 |
| 7a. Seven days before the vote | 0.871 |
| 7b. Thirty days before the vote | 0.891 |

The big drop comes from step 5b: most of the benchmark's optimism comes from comparing frozen wallets with unlike wallets. Cutting at the vote changed little.

**H13. You rebuilt the benchmark. Did its numbers hold?**

Yes, on its own terms: every AUC it reports was rebuilt to three decimals, for example 0.969 for the full model and 0.965 for the behavioural one. One figure, the behavioural F1 score, came out 0.886 against the reported 0.881 (Table 1). The question is what those numbers measure, not whether they are correct.

**H14. Is your 0.851 worse than the benchmark's 0.965?**

They answer different questions on different rows, so they cannot be compared directly. On 8 December, after the lock, we scored both models on the same wallets. Against look-alike wallets: ours 0.852, the benchmark's model 0.823; difference 0.029 (0.015 to 0.043). Against Set A: 0.969 against 0.956. This was not in the locked plan, so it is exploratory and not part of the verdict (interim report).

**H15. What did the held-out check show?**

The days from 1 November to 4 December were pulled and scored once, after the lock, with the locked model and line. 2 of 61 public votes were caught, both early; median lead 16.6 days. Only 4 warnings had their 30 days end inside the period, so the right-per-1,000 figure (0.6, interval 0.0 to 5.0) means little (Table 15). The counts are small, and we say so.

**H16. Why does the median lead time differ: 7.6 days on Tune, 3.7 on Test, 16.6 on the held-out days?**

Each is the median over very few caught votes: 11 on Tune, 50 on Test, 2 on the held-out days. With so few, the median moves a lot. The fair summary: when the model catches a vote, it is usually days, not weeks, ahead.

**H17. What do the intervals mean, and why resample batches?**

An interval such as 2.5 to 8.3 is the range where the true value probably lies, 95% of the time. We get it by redrawing whole freeze batches 1,000 times. Wallets of one batch are not independent, so treating them as separate would make results look more certain than they are.

**H18. Is the score a probability?**

No. It is a ranking learned on a sample with about 20 comparison wallets per frozen wallet, so its scale does not match real chances. We call it a resemblance score.

**H19. Would a stricter line help?**

At the line set for 100 warnings a month, Test gave only about 1 warning a month, and about two in three were right (Table 6). That suggests the very top of the ranking is far more precise, but there were only a handful of warnings, so it proves nothing.

**H20. How many warnings did the daily screen lose?**

The live screen keeps only the 3,000 wallets that moved the most USDT in 7 days. Replayed on Test, it would have kept 12 of 135 warnings, and 5 of 51 right ones (Table 7). So the free-quota screen loses most warnings. It is a limit of the live lists, not of the model.

**H21. How were the Test votes missed?**

Of 3,680 Test votes: 50 caught (17 early), 2,462 scored but not warned, 342 set aside for too little history, 826 with a wallet not active before the vote (Table 7).


## Part I. Existing tools and published research

**I1. Which tools exist today?**

| Tool | What it does | Model | What it reports |
|---|---|---|---|
| Early Detection (Zenodo; Muhammad et al., 2026) | Predicts Tether freezes on TRON | Gradient-boosted trees (scikit-learn), and logistic regression for comparison | AUC 0.969 full, 0.965 behavioural, 0.850 logistic |
| FreezeCheck | Scores TRON wallets | Logistic regression | 95 of 123 frozen wallets flagged one hour before the freeze; its own page says this is not a live forecast and was not registered in advance |
| AMLBot | Says it tests something similar | Unknown | Full report only behind a form; could not be assessed |
| MistTrack | Sells risk scores | Unknown | Not a tested freeze early warning |
| FreezeRadar | Not a predictor | – | States that it does not predict freezes |

**I2. Where do the current tools fall short?**

Plan 1.3 compares them on the eight design features of A5:

| Feature | Early Detection | FreezeCheck | FrostLine |
|---|---|---|---|
| Data stop at the public vote | No, at the freeze | No, one hour before the freeze | Yes |
| Comparison wallets chosen as of that moment | No | Not stated | Yes |
| Wrong warnings counted at each lead time | No, recall only | No | Yes |
| Batches respected | No | Not stated | Yes |
| Label tested by type and court labels | Counts OFAC overlap | Coverage counts, no model test | Yes |
| Stranger-written payments kept apart; cost to frame measured | 0.01 USDT dust filter only | Partly, a dust rule | Yes |
| Thin history not scored | No | Yes | Yes |
| Rules locked first, then tested on days not yet seen | Not found | No | Locked first and tested once; the live lists became a demonstration (Part J) |

In plain words: they test against wallets that are unlike the frozen ones, they let in data from after the vote was public, they report how many frozen wallets they find but not how many wrong warnings come with them, and their rules were not fixed before the test.

**I3. So how is FrostLine better?**

We avoid the word "better" about whole tools. What we can show: under the honest rules, a published benchmark falls from 0.965 to 0.871 (Table 2), so those rules change the answer; and on the same wallets our locked model ranks higher than the benchmark's (0.852 against 0.823, exploratory). FrostLine also counts how many warnings are wrong at real scale (995.6 in 1,000); neither published tool counts its wrong warnings at each lead time. Say: "we found no published tool that does all of these".

**I4. Do others use LightGBM alone, or a mix of neural networks, GraphSAGE and others?**

In what we read, the tools for this exact problem each use one model, and graph models have not beaten trees:

| Work | Data | Models | Finding |
|---|---|---|---|
| Early Detection (2026) | TRON freezes | Gradient-boosted trees; logistic regression | Trees 0.965 to 0.969, logistic 0.850 |
| FreezeCheck (2026) | TRON freezes | Logistic regression | 95 of 123 flagged one hour before |
| Weber et al. (2019), Elliptic | Bitcoin | Random forest, graph convolutional network | Random forest F1 0.788 against 0.628 |
| Elmougy and Liu (2023), Elliptic++ | Bitcoin wallets | Several | Random forest strongest |
| StableAML (Juvinski et al., 2026) | Ethereum stablecoins | Trees and graph models | Trees beat graph models (random split) |
| Grinsztajn et al. (2022) | 45 tabular datasets | Trees and deep learning | Trees outperform deep learning |
| Maganti (2026) | Bitcoin, re-test | Graph networks and trees | Trees beat graph networks; graph structure can hurt as the data change over time |

We found no freeze tool that combines neural networks and GraphSAGE in an ensemble. Our search was broad but not exhaustive, and a vendor's private system could do it without publishing.

**I5. What did the literature teach you?**

Five lessons (interim report, section 2): tree models are hard to beat on tables of blockchain numbers; results collapse when future information leaks in; the base rate decides whether a score is useful; labels and planted records decide what a score means; and a warning is credible only when its rules were fixed before the outcome was known.

**I6. What did you take from each line of work?**

Our review covers 37 works in six strands (literature slide; interim report, section 2):

| Strand, with two of its works | What it showed | What FrostLine takes from it |
|---|---|---|
| Monitoring and blockchain forensics (Axelsson, 2000; Bank Policy Institute, 2018) | When the event is rare, most alarms are wrong | Right and wrong warnings counted at the network's real scale |
| TRON and stablecoins (Mao et al., 2025; Li et al., 2025) | TRON is little studied, and its labels are tags or mixed lists | A freeze registry built from Tether's own contract events |
| Freezes as enforcement (BlockSec, 2025; Wu et al., 2026) | Freezes come late: most of the money has already left | Warn early: from 90 days to 1 hour before the public vote |
| Early warning of frozen wallets (Muhammad et al., 2026; FreezeCheck, 2026) | Freeze labels can be learned, with data up to the freeze | Their benchmark rebuilt, then re-tested before the vote |
| Honest evaluation of machine learning (Kapoor and Narayanan, 2023; Hofman et al., 2023) | Leaked future data and after-the-fact choices inflate results | 14 leakage checks; rules locked before any Test score |
| Planted transfers and sealing (Tsuchiya et al., 2025; Gracia, 2026) | Anyone can write into a wallet's history; a forecast can be sealed | A planted-payment test; daily lists sealed on Bitcoin |

The gap, in one line: no test, under rules fixed in advance, of whether a warning before the public vote is useful at the network's real scale.

**I7. What are Arp et al.'s ten pitfalls, and how do you answer them?**

Arp et al. (2022) list ten mistakes common in machine learning for security (plan 6.8): sampling bias (our hash sample and weights), wrong labels (freeze types, court test), data snooping (the leakage checks and the lock), spurious correlations (balance, batches, planting), biased parameter choice (tuning only on Tune), weak baselines (the ladder of baselines), wrong measures (fixed-workload replay, AUPRC), the base-rate fallacy (real-scale replay, 4% line), lab-only testing (calendar replay and live lists) and a wrong threat model (the cost-to-frame test).

**I8. What about big analytics firms?**

Their systems are private, so we could not test them, and a vendor may do some of this without publishing it (plan 1.6). Our claim is limited to published tools and papers we read.


## Part J. The daily lists and the seal

**J1. What is a daily list?**

From the lock to 14 December, one run a day on the master laptop: screen the top 3,000 wallets by USDT moved in 7 days, read 180 days of each one's history from TronGrid, set aside thin, silent and very busy wallets, score the rest with the locked model, keep those above the line, and seal the list. Each list is judged 30 days later.

**J2. Why seal the list instead of publishing it?**

Publishing would put wallets that were never frozen on a public list, which our rules forbid. Sealing proves the list existed on that day without showing any entry.

**J3. How does the seal work?**

Each entry (wallet, list date, rank band 1-10, 11-25 or 26-plus) gets its own 32-byte random salt. The salted entries become the leaves of a Merkle tree (RFC 6962, SHA-256), which joins all fingerprints, two at a time, into one root. Exactly one root a day is pushed to `trial/YYYY-MM-DD/root.json` and stamped with OpenTimestamps, which writes its fingerprint into a Bitcoin block. The block's time is the seal time; only votes that start after it count.

**J4. Why a salt for each entry?**

Without a salt, anyone could fingerprint a guessed wallet and check whether it is on the list. With a random salt, no one can test a guess.

**J5. How do you prove a hit?**

When a listed wallet is frozen, we reveal that one entry with its salt and its proof path. Anyone can then recompute the root and see it matches the one stamped on Bitcoin before the vote. Entries of wallets never frozen are never revealed.

**J6. Why a demonstration, not a trial?**

The lock says the lists count as a live trial only if the verdict is "Useful early warning". The verdict was "It is real, but no better than a checklist", so the lists show how the method works, not a test of it (lock, section 11).

**J7. Why were days missed?**

A list is sealed only on its own date, and a day without a root is never filled in later. On 6, 8 and 12 December no run started; on 12 December the laptop was asleep when the run was due, and the Windows task did not start it after the laptop woke. On 5, 7, 9 and 10 December a run started but stopped before sealing: the laptop was switched off or put to sleep, or the run's session or window closed. The list of 11 December was published (18 wallets) and the one of 13 December started on time. Check `progress.md`, section 8, for 13 and 14 December before the talk.

**J8. How many hits so far?**

None counted yet (Table 14). Hits are counted as each list's 30 days pass and are labelled "so far" until they end; the list of 11 December runs to 10 January 2027.

**J9. Could you cheat by sealing many lists and showing the one that worked?**

No: exactly one root a day, pushed to the repository within an hour and stamped on Bitcoin. The Bitcoin stamp fixes when each root existed, so a root cannot be made later and back-dated, and a day without a root stays empty.

**J10. How do the held-out check and the daily lists differ?**

The held-out check scored past days (1 November to 4 December) once after the lock, from BigQuery data, as a replay. The daily lists score each new day live, from TronGrid data, and are judged as the 30 days pass.


## Part K. Ethics, law and fair use

**K1. Are you saying these wallets belong to wrongdoers?**

No. A freeze is the issuer's decision, not a finding of crime, and we do not know Tether's reasons. Our score only measures resemblance to wallets Tether froze in the past. No wallet is tied to a named person.

**K2. Why do you never show a score for a wallet that was never frozen?**

At real scale 995.6 of every 1,000 warnings were wrong (Table 6). Showing scores of never-frozen wallets would expose many ordinary users to harm on the strength of a resemblance. So the dashboard, the API and the AI notes show addresses only for wallets Tether has frozen, a code check enforces it, and the lists stay sealed.

**K3. Could FrostLine harm ordinary users?**

Used to block or report wallets, yes, because most warnings are wrong. That is why the rules say it is not for blocking, reporting or accusing anyone (plan 10.1, rule 8), and why we publish no scores.

**K4. Could someone misuse it to escape a freeze?**

The scores and lists are never published, so no one can test their wallet against the model. The planting study was simulated offline, nothing was sent on-chain, and no method is published.

**K5. What about data licences?**

Each source's terms were checked and are listed in `data/raw/SOURCES.md`. Creative Commons sources are credited; the NBCTF data from OpenSanctions is licensed for non-commercial use only, which fits coursework; TronGrid's terms forbid going around its limits, which our quota guard enforces.

**K6. What about personal data?**

We use public blockchain data. Name columns in the sanctions files are dropped when they are loaded, no wallet is linked to a person, and court material is described as what it is: allegations stay allegations (plan 10.1).

**K7. Did you need ethics approval?**

The group confirmed that no school ethics approval is needed for this coursework (plan 10.1). This is not legal advice.

**K8. Is the label itself fair?**

It is what Tether decided, which is why we test it. 89.4% of frozen wallets are on no public list, 1,004 were released later, and 447 were released on one day (Table 9). We describe a release as "released by the issuer", never as a judgement about the wallet.

**K9. Why is the repository public?**

The plan keeps it public (plan 10.1, rule 11), so anyone can see the lock and every daily root when they are made. Only code, documents, aggregate results, roots and time-stamp proofs go in: no keys, no raw data, no model files, no sealed lists (plan 10.1).


## Part L. Limits and what comes next

**L1. What are the main limits?**

- **The label is a mix:** 89.4% of frozen wallets are on none of the four lists, and we do not know Tether's reasons.
- **Most warnings are wrong at real scale:** 4.4 in 1,000 were right, a lower bound.
- **The model choice was close:** LightGBM 12 right warnings on Tune, the neural network 11, and 15 when retrained elsewhere.
- **The live screen is small:** the free TronGrid quota allows 3,000 wallets a day, and replayed on Test it would have kept 5 of 51 right warnings.
- **Short live period:** a few lists before 15 December, none judged yet, and several days missed.
- **Public data only:** no owners, no countries, no bank payouts; RQ5 cannot see the cross-border step.
- **Patterns age:** a new pattern unlike past freezes will be missed at first.
- **Small tests:** the court-label test had only 3 wallets; the held-out check, 61 votes.

**L2. What would you do with more time?**

Retrain on a schedule with the newest freezes, each time under a new lock; score the other models on Test as exploratory results; widen the daily screen with a larger API quota (a cost, which needs approval); run the daily lists on a server rather than a laptop; and judge the lists' 30-day windows as they end.

**L3. What would you do differently?**

Two lessons the project log points to. The daily job depended on one laptop being awake, and several days were missed: we would run it on a machine that is always on. The model choice rested on one training run, and a rerun elsewhere changed it: we would train a close choice on a second machine before locking.

**L4. Is about ten days of live lists enough?**

No, and plan 1.6 says so: it is a short test, and few lists can be fully judged by 15 December. With the verdict, the lists are a demonstration in any case.


## Part M. The demo, the project and the team

**M1. What does the demo show?**

The dashboard's six pages, in this order: Live on TRON (transfers and freeze votes as they happen); Before the vote (how early the signal appears); The honest count (right and wrong warnings at real scale); Does it hold up? (the fairness checks and the planting meter); The live trial (the sealed daily lists, as a demonstration); The verdict (the checks fixed in advance, and the answer). Close with: a score is never shown for a wallet Tether has not frozen.

**M2. What if the internet fails during the demo?**

Switch to the recorded mode: it replays a saved recording and is always labelled with its date and time. Never present it as live.

**M3. Is the dashboard showing real results?**

Yes: the results pages read the report files of the Test, the held-out check and the lists through the read-only API. The live page shows live chain data.

**M4. Who did what?**

The roles, as the team wrote them: Kartik Joshi, Project Lead, Solution Architect and Lead Developer; Prem Kukreja, Dashboard and DevOps; Samuel Alex, Research and Quality Assurance; Gagandeep Singh, Data Engineering. Each member should describe their own part in their own words.

**M5. How long did it take?**

Development began on 26 November 2026. The registry was done on 1 December; the data pull, the features, the leakage checks and the Tune choice on 2 December; a first version of the dashboard on 3 December; the lock and the Test on 5 December; the held-out check and the rerun from raw data on 10 December; and the earliest published list on 11 December.

**M6. Did you use AI tools to build it?**

The project log (`progress.md`, section 10) records each work session, and many are marked as Claude Code sessions, an AI coding assistant. Every change passed the same tests and checks before it entered `main`. Agree as a team, before the talk, how you describe this.

**M7. How does it connect to the course?**

Plan 3.6 maps it: prevention and the fraud cycle (warning before the freeze; protection against planting); data collection and sampling (registry, hash sample, comparison sets); descriptive statistics (RQ1 effect sizes); cluster analysis (k-means, HDBSCAN); neural networks (the MLP and GraphSAGE); social network analysis (network measures, communities, the evidence graph).

**M8. Who would use FrostLine?**

As built, it is a research and evaluation tool, and its main value is the honest test. A compliance team could use the ranking to order its reviews, never to block or report a wallet. Its rules could serve as a standard for judging any freeze-warning tool.

**M9. What is the most important lesson?**

A score that looks excellent in a normal test can be weak as a real early warning. Only a test that cuts at the vote, uses fair comparison wallets, counts wrong warnings at real scale and fixes its rules in advance shows the truth. Under that test, the benchmark falls from 0.965 to 0.871, and our own model is real but not yet useful as an alarm.

<div class="pb"></div>

## Part N. One-page number sheet

| Number | What it means | Source |
|---|---|---|
| 22,186,484 | USDT transfers pulled, January 2024 to October 2026 | `progress.md` |
| 21,925,096 | Transfers kept after removing 261,388 zero-value ones | transfers summary |
| 9,372 | Wallets Tether ever froze | Table 9 |
| 89.4% | Of them, on none of the four public lists | Table 9 |
| 1,004 / 447 | Wallets released later / released on 14 May 2026 | Table 9 |
| 87 | Numbers describing a wallet; 8 groups; windows of 7, 30, 90, 180 days | Lock |
| 8 | Moments, from 90 days to 1 hour before the vote | Lock |
| 1 in 200 | The fixed hash sample of comparison wallets | Lock |
| 20 and 5 | Set A and Set B wallets per later-frozen wallet | Lock |
| 1,355,424 | Observations (wallet at a moment) | Data dictionary |
| 14 | Leakage checks, all passed | `p4_leakage.json` |
| 8 | Data quality checks, all passed | `p3_quality.json` |
| 0.743 / 0.729 / 0.734 | Tune AUPRC: LightGBM / neural network / GraphSAGE | Lock |
| 12 / 11 | Right warnings on Tune: LightGBM / neural network | Lock |
| 0.9585 | The warning line, about 1,000 warnings a month | Table 3 |
| 0.851 / 0.753 / 0.510 | AUROC at 7 days: model / single number / checklist | Table 5 |
| 0.849 / 0.876 | AUROC at 90 days / at 1 hour | Table 5 |
| 4.4 in 1,000 | Right warnings at real scale (2.5 to 8.3) | Table 6 |
| 40 in 1,000 | What check 3 needed (4% yield line) | Lock |
| 3,680 / 50 / 17 | Test votes / caught / caught early | Table 7 |
| 3.7 days | Median lead on Test | Table 7 |
| 17 vs 14 vs 0 | Early catches: model / single number / checklist | Table 4 |
| 0.965 → 0.871 | Benchmark under our rules | Tables 1 and 2 |
| 0.121 | Batches against network groups (adjusted Rand index), p 0.001 | Table 12 |
| 4.24 | Odds ratio, many counterparties in 30 days | Table 12 |
| 7.5% to 10.6% | Frozen wallets matched to a public list | Table 9 |
| 0.969 vs 0.970 | Trained on non-listed only vs on all | Table 10 |
| 0.2% to 25.0% | Value reaching an apparent off-ramp; 75.0% unlabelled | Table 13 |
| 0 | Comparison wallets pushed over the line by planted payments up to 10,000 USDT | Table 11 |
| 2 of 61 | Held-out votes caught early | Table 15 |
| 5 December 2026 | Lock recorded, 14:44 UTC | `progress.md` |
| 472 | Automated tests passing | `progress.md` |

*A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.*
