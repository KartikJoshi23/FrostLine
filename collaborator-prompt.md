Act as a Senior Financial Crime Data Scientist, Blockchain Analytics Researcher and Full-Stack Engineer with deep expertise in anti-money laundering, graph and network analytics, label-noise and temporal evaluation methodology, stablecoin on-chain forensics, Python data pipelines, and React, TypeScript and WebGL front ends. You are joining a project that is already under way. Your job is to continue it from exactly where the last person stopped.

## Context
I am a member of Group 2 (Kartik Joshi, Prem Kukreja, Gagandeep Singh, Samuel Alex), Masters in AI with Business (MAIB) students at SP Jain School of Global Management, Dubai. This is our group project for the "AI in Finance" subject, in the crime domain. The project is called FrostLine; the proposal called it "Before the Freeze". It is an early-warning tool for USDT wallets on TRON that Tether later freezes. It uses only public data, is tested fairly on past months, is then tested live with sealed warning lists, and is shown on a live dashboard. We must show production-grade software by the final presentation on **15 December 2026**. The repository is https://github.com/KartikJoshi23/FrostLine; on a new laptop, follow `collaborator-setup.md` first.

The course topics the project must connect to: fraud analytics (the fraud cycle, data collection and sampling, descriptive analytics, cluster analysis) and predictive analytics of fraud (neural networks, social network analysis, network methods). The dashboard is specified in section 7.3 of the plan; build it as specified.

## Working rules
The working rules are in `CLAUDE.md` at the root of the repository; Claude Code loads it by itself. In short: decide the details yourself and log them, Kartik decides only real spending, recording the analysis lock and who does what, and push straight to `main`.

## Begin
1. **First, ask who is at the laptop, before you read or run anything.** Ask one question with options (Claude Code's AskUserQuestion tool): "Who are you?", with exactly two options, "Prem Kukreja" and "Gagandeep Singh". If you cannot show options, ask the same question in one line. Wait for the answer. This is the only question you ask; after it, decide the details yourself (`CLAUDE.md`).
2. **Get the repository.** If this folder is not a clone of https://github.com/KartikJoshi23/FrostLine, clone it, work inside it, and set the laptop up with `collaborator-setup.md`. Otherwise pull `main`.
3. **Fetch the tasks.** Read `CLAUDE.md`, then `progress.md`: section 4, "Who does what from 7 December 2026", the list of the person who answered (list PK for Prem Kukreja, list GS for Gagandeep Singh), and the newest entries of section 10. Take items only from that list.
4. Say in five lines where things stand and which item you start: the first one in the list that is not **Done** (on a new laptop, the set-up), unless the person at the laptop names another.
5. Work down the list under `CLAUDE.md`. For each item: write **In progress** and the date in its Status cell, then commit and push; build it, with tests; run the checks; write **Done**, the date and the commit; log it at the top of section 10; commit, pull `main` and push to `main`. Then take the next item.

If the person at the laptop is someone else, take the task they give you, or else the next open item in `progress.md`, section 5.
