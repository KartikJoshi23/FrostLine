# The script, slide by slide

What each slide means, in very simple words, and what to say. The words to say are not in this file: `build_script.py` takes them from the "Say" of each slide in `FrostLine-Presentation-Source.md`, so the PDF, the deck's speaker notes and the source always hold the same text.

## The whole talk in five lines

1. Tether can freeze a wallet. But by then, most of the money has left.
2. So we asked: can we see a freeze coming, using only public data?
3. Yes, there is a real signal. It is there 90 days before the vote.
4. But it is not a working alarm yet. Freezes are very rare, so most warnings are wrong.
5. We fixed our rules before the test. That is why people can trust both answers.

## How to use this

- **Understand, then speak.** Read "What this slide means" before the script. When you know what the slide means, the words come easily.
- **Say it aloud three times,** standing up. Don't learn it word for word. Small changes are fine, but keep the numbers exactly as they are.
- **If you forget a line,** look at the slide and say what it means in your own words.
- **Blue lines are for you.** They tell you where to point. Don't read them out.
- **Stop for a second after a number.** People need a moment to take it in.
- **When you hand over,** say the next person's name: "..., over to you."
- **If you run late,** skip pages 2 and 4 of the live demo. That saves about 25 seconds.
- **If someone asks what a score means,** say: "A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing."

## S1. Title

**Time:** 0:40

**In one line:** We say who we are and explain three words: USDT, TRON and freeze.

A crypto wallet is like a bank account that everyone can look into. You can see the money going in and out, but not whose it is.

Tether is the company that makes USDT. It can block a wallet, like a bank can block an account. That is a freeze.

Our program looks at the public payments and asks one thing: does this wallet look like the ones Tether froze before?

**Words:**

- **Stablecoin:** a crypto coin that tries to keep one price. One USDT is meant to be worth one US dollar.
- **Blockchain:** a public list of payments that anyone can read. TRON is one of them.
- **Issuer:** the company that makes the coin. Here it is Tether, so "issuer freezes" means freezes by Tether.

## S2. The problem

**Time:** 1:10

**In one line:** The freeze comes too late. Most of the money has already left.

It is like locking a room when it is almost empty. The 151 wallets had received 808 million dollars, and 721 million was gone before the freeze. That is about 9 dollars out of every 10.

**The picture** shows one wallet sending its money to other wallets. The snowflake is the same wallet later, when it is frozen.

**The line below it** shows the order: the money leaves, then comes the public vote, then the freeze. After the vote there is very little time left. So our warning has to come before the vote.

**Words:**

- **Public vote:** our name for the step where a freeze is proposed. There are three key holders, and two of them must agree. Everyone can see the proposal.
- **The two tools:** a published study by Muhammad and others (2026), and an online tool called FreezeCheck (2026).
- **US$721M:** say "721 million dollars".

## S3. Our solution

**Time:** 1:15

**In one line:** This is the whole project in five steps.

**1. Collect.** We get the public records of freezes, votes and payments.

**2. Compare.** We put each frozen wallet next to similar ones that were not frozen. It is like comparing two shops of the same size. If one looks different, size is not the reason.

**3. Learn.** The computer studies old months and finds what the frozen wallets had in common.

**4. Lock, then test.** We write down the rules, then take the exam once. A fair teacher also fixes the marking rules before the exam.

**5. Warn.** We list the wallets that look most like frozen ones, close the list, and check it 30 days later.

**Words:**

- **LightGBM** (say "light G-B-M"): our model. It is 400 small trees of yes-or-no questions, and their answers add up to one score.
- **Matched wallets:** the similar wallets that were not frozen. They are alike in activity, size and age.
- **The Test:** our final exam, on the months January to October 2026.

## S4. What is new

**Time:** 1:20

**In one line:** Every part existed before. Putting them together is new, and it changes the result.

**0.965 is not our score.** It belongs to a model that other people published. We built it again and got the same score. Then we gave it a harder exam: its data had to stop 7 days before the vote, and it had to tell frozen wallets from similar ones. The score fell to 0.871. So part of the high score came from an easy exam.

**The lock** is like fixing the rules before an exam.

**A sealed list** is like a guess in a closed envelope with a date on it: nobody can read it, and we can't swap it later.

**The six small boxes** show how we seal one list. **1.** Take the wallets that moved the most USDT in a week. **2.** Score them. **3.** Add a secret random number to each entry. **4.** Turn the list into one short code. **5.** Stamp the code on Bitcoin. **6.** Open an entry only if Tether freezes that wallet.

**Words:**

- **AUROC,** the score here: take one frozen wallet and one that was not frozen. How often does the model put the frozen one higher? 1 means always, 0.5 means guessing.
- **0.965:** say "zero point nine six five".
- **Salt:** the secret random number. It stops people from guessing what is in the list.
- **Merkle root:** the short code, our "fingerprint". Change one entry, and the code changes.
- **Stamped on Bitcoin:** the code is saved in Bitcoin's public record, which proves the date.

## S5. Tech architecture

**Time:** 1:05

**In one line:** How the software is built: data on the left, the dashboard on the right, and three paths between them.

**Top path, the study:** get the data, check it, turn it into numbers, score it, make the daily list.

**Middle path, the notes:** three small AI helpers write about a frozen wallet. One picks the facts, one gives reasons to be careful, and one writes the note. Our code checks every number, and a person approves it.

**Bottom path, live:** it shows votes and freezes on TRON as they happen.

You don't need to remember every tool name. If someone asks, the list below tells you what each one does.

**Words:**

- **BigQuery:** Google's big database. The USDT transfers come from there.
- **TronGrid:** a service that reads TRON. The votes and freezes come from there.
- **Features:** numbers that describe a wallet, such as its largest payment in 180 days. We use 87.
- **Pandera, SHA-256:** check our data, and give every file a fingerprint.
- **Dagster, Polars:** run the steps in the right order, and work fast with big tables.
- **MLflow:** keeps a record of every time we trained a model.
- **OpenTimestamps:** the free service that stamps our lists on Bitcoin.
- **LangGraph, Qwen, Ollama:** the tools behind the three AI helpers.
- **React, FastAPI:** the tools the dashboard is built with.
- **Server-Sent Events:** sends new votes and freezes to the screen by itself.
- **pytest, Ruff, GitHub Actions:** check our code after every change.

## S6. Research questions and findings

**Time:** 1:15

**In one line:** Five questions, five answers, and one bottom line.

The big blue word or number in each row is the answer. Say the question, then the answer.

**85 in 100.** Put a wallet that was frozen later next to a similar one that was not. 85 times in 100, the model puts the frozen one higher. A coin toss would give 50.

**Yes, the red flags show.** Bursts of transfers, and many counterparties, were each more than twice as common in wallets that were frozen later.

**Yes, beyond sanctions.** We trained the model without any wallet from the four public lists, and it still ranked the freezes just as well. So it is not just learning the lists.

**Up to 25%.** Up to a quarter of the money they sent out reached a swap, a bridge or a deposit-like wallet before the vote. It is "up to" because we cannot yet name the exchanges.

**The bottom line.** "Real" is check 1 of the four we set before the test. It passed at every moment, from 90 days to 1 hour before the vote. **Ranking** means putting wallets in order, with the ones most like frozen wallets on top. Our model does this better than simple rules.

**Words:**

- **RQ1 to RQ5:** our research questions, 1 to 5.
- **Red flag:** a known warning sign, such as a sudden burst of payments. Ours come from the FATF, the world body for rules against money laundering.
- **Counterparty:** a wallet you sent money to, or got money from.
- **Sanctions list:** a government's public list of blocked names and wallets. We used four: US, UK, EU and Israel.
- **Off-ramp:** a place where crypto is changed into normal money, such as an exchange.
- **Deposit-like wallet:** it passes almost all its money on to one other wallet.

## S7. The literature review

**Time:** 1:05

**In one line:** What other people found, and what we do because of it.

Read each row from left to right: who wrote it, what they showed, what we took from it.

**Row 1.** When something is rare, most alarms are wrong. So we count our wrong ones too.

**Row 2.** Few people have studied TRON. So we made our own list of freezes.

**Row 3.** Freezes come late. So we start looking 90 days before the vote.

**Row 4.** Two tools learn from past freezes, but their data can run past the vote. So we rebuilt one and tested it before the vote.

**Row 5.** Some results look good because the model saw the future by mistake. So we run 14 checks.

**Row 6.** Anyone can send you a payment and change how your wallet looks. So we tested that. And a forecast can be sealed, so we seal our lists.

**The gap** is the test we could not find anywhere. So we did it.

**Words:**

- **37 works:** papers, reports and tools. If someone asks: we read 29 in full or in the parts that matter, 7 from their summaries, and one we could not open.
- **Data from the future leaks in:** the model sees something it could not have known at that time.
- **Planted transfer:** a payment that a stranger sends to change how a wallet looks.

## S8. Insights

**Time:** 1:00

**In one line:** Three numbers to remember.

**85 in 100.** Think of a guessing game with two wallets: one was frozen later, one was not. Our model picks the right one 85 times out of 100, already three months before the vote. The grey line (74) is what you get from one single number, the wallet's largest payment in 180 days.

**57.5% against 24.2%.** Wallets that got frozen had often dealt with many other wallets in one month. That was more than twice as common as in similar wallets.

**Up to 25%.** Up to one dollar in four that they sent out before the vote went to a swap, a bridge, or a wallet that works like an exchange's deposit wallet. So the money is moving before the vote. It is "up to" because we cannot yet name the exchanges; the rest went to wallets we can't put a name on.

**Words:**

- **Counterparty:** a wallet you sent money to, or got money from.
- **Wallet with no label:** we can see its address, but not what kind of wallet it is.
- **Swap and bridge:** services that trade one coin for another, or move coins to another blockchain.
- **Deposit-like wallet:** it passes almost all its money on to one other wallet.

## S9. Data and formulation

**Time:** 0:55

**In one line:** Where our data comes from, and in which order we used it.

**Think of school.** Learn is studying. Tune is the practice test. The lock means the rules can't change any more. Test is the final exam, taken once. The held-out days are a second small exam on newer days. The live lists are real life.

**A question you may get:** the test months (January to October 2026) are older than the lock (5 December 2026). Is that a problem? No. We did not score them before the rules were locked. It is like an exam paper that stays in a closed envelope.

**Words:**

- **Formulation:** how we turn our question into a task for the computer.
- **Label:** what the model learns to spot, "Tether froze this wallet later". That is Tether's decision, not proof of a crime.
- **The published benchmark:** the data and model of the study we rebuilt on slide 4.
- **Court labels:** TRON wallets named in court cases in Taiwan.
- **Swap and bridge contracts:** the addresses of known services, taken from their own documents.

## S10. Where it stands

**Time:** 0:55

**In one line:** What is finished, what is still running, and what is left.

Boxes 1 to 4 are finished. Box 5 is the daily lists. Each one is checked after 30 days, so those results come in January 2027. Box 6, the final report, comes after the talk.

**Lists went out on 11 and 14 December.** Each was sealed on the day, so nobody can change it unnoticed. Days without a list are logged and never filled in later.

**The second laptop:** we did the data work again and got the same data. Only the choice between two models changed, because they are almost equal. Before, it was 12 right warnings for LightGBM and 11 for the neural network. On the second laptop, it was 12 and 15. Our test result stays the same.

**Words:**

- **Registry:** our own list of every freeze by Tether on TRON.
- **Neural network:** the other model, the one that came close to LightGBM.
- **Exploratory:** extra work outside our fixed plan. It does not change the results.

## Live demo. The dashboard

**Time:** 1:30

**In one line:** We open the real dashboard and show its six pages. Keys 1 to 6 change the page.

**Before the talk:** open the dashboard in the browser and leave it on page 1. The top right corner should say "Live".

**Pages:**

1. One dot is one payment, and a bigger dot is a bigger payment. The right side stays empty until there is a vote or a freeze.
2. The typical wait between the vote and the freeze. It was 103 minutes in 2024 and 2025. Now it is only 23.
3. 1,000 dots are 1,000 warnings, at the network's real scale. The 4 bright ones were voted on within 30 days.
4. The trick test. We added pretend payments to 200 wallets, only on a copy of our data. The answer is 0% at every amount.
5. Each row is one day. "No list" means that nothing was published that day.
6. The four checks, fixed before the test, and their verdict. Passed: real, every time. Not passed: the three for a working alarm.

## S11. Limits and fair use

**Time:** 0:50

**In one line:** We say our limits ourselves, before someone asks.

**Two rules of fairness.** A freeze is not proof of a crime. And we never show a score for a wallet that was not frozen: most warnings are wrong, so a score could harm ordinary people.

**Limit 1.** Most warnings are wrong. Only 4.4 out of 1,000 were right. An alarm has to find the right wallets in the whole network, and that is like finding one person in a crowd of 27,000. Even a good model points at many wrong ones.

**Limit 2.** The free service lets us check only 3,000 wallets a day.

**Limit 3.** The daily lists show how the method works. They are not proof that it works.

**Words:**

- **A lower bound:** "at least this many". Some wallets may be frozen later, so the real number can be higher.
- **API quota:** how much a free service lets us read in one day.
- **"No better than a checklist":** the sentence on the dashboard's last page, in the demo. Here, "checklist" means simple rules in general. As a ranking, our model beats them (slide 6). As an alarm, it caught 17 votes early, and the strongest single number caught 14. That small gap could be luck, so we don't claim to be better. The red-flag checklist itself caught none. The sentence was fixed before the test.

## S12. What comes next

**Time:** 0:40

**In one line:** Next, the same honest test on more stablecoins, in one system, with a research paper along the way.

**Step 1, done.** Everything in this talk is about USDT on TRON: one stablecoin on one blockchain.

**Step 2, next.** The same test on other stablecoins. USDT on Ethereum comes first, because there too Tether proposes a freeze in public before it happens. Then other stablecoins whose issuer can freeze wallets. Bitcoin is not on the list: nobody can freeze it, so there is nothing to predict.

**Step 3, then.** One system for all of them: one data plug-in for each blockchain, every active wallet checked every day, and one dashboard.

**The bar at the bottom.** A research paper, written along the way. Its question: does the early signal hold on other blockchains and for other issuers? Our final report is its first draft.

**Words:**

- **Plug-in:** a part that connects the system to the data of one more blockchain.
- **Preprint, peer review:** a preprint is a paper shared openly first; in peer review, other researchers check it before it is published.

## S13. Thank You

**Time:** 0:05

**In one line:** The talk ends and the questions start.

Leave this slide on the screen. For each question, give a short answer, one reason and one number. Then stop.

If you don't know, say: "We did not test that." Never guess a number.

To practise, use the 158 questions and answers in `FrostLine-QA-Prep.pdf`.
