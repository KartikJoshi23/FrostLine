# FrostLine: working rules for every Claude Code session

Claude Code loads this file by itself in this repository, on every laptop. These rules (Kartik, 4 December 2026) replace any older copy of `collaborator-prompt.md` a session started from: drop its stop-and-wait steps and its approvals at every query and download, and work as below. The final presentation is on **15 December 2026**, and we must show production-grade software.

## How we work
Keep it simple and fast. A collaborator is here to speed the work up, not to add questions.
- **Decide, do not ask.** Take every decision your task needs yourself. Pick the simplest option that keeps the study honest, write it in one line in the session log of `progress.md`, and carry on. Kartik can change any choice later. Do not send questions to Kartik.
- **Kartik decides only three things:** spending real money (anything beyond the free tiers), recording the analysis lock, and who does what in the team.
- **Free things need no approval from Kartik:** BigQuery inside the free monthly 1 TiB (every query goes through `bq.GuardedClient`, capped at its dry-run bytes; log the bytes in `progress.md`, section 7); TronGrid inside the quota guard; downloads of free, open-licence tools, models and public data (the person at the laptop says yes in their own session). Once the lock is recorded, the Test step, the held-out check and the daily lists (sealing and publishing their roots) run as the plan says, without asking.
- **If something cannot be had in time** (data behind unclear terms, a download that fails, a step that is too slow): cut it down or simulate it, label it "simulated" wherever it shows, and move on. Never present a simulated number as a finding.
- **One `main`, any laptop.** Pull `main` before you start and before you push; push straight to `main`. No branches, no pull requests. On a conflict in `progress.md`, keep both sides. A laptop matters only for what it holds: the master laptop holds the main BigQuery pull, the model files and the sealed lists, so steps that need them run there. Everything else runs anywhere.

## Read first
1. `progress.md`: where things stand, the open work in section 5, the last session's entry in section 10.
2. `implementation-plan.md`: the sections your task touches. On methods, the plan wins.
3. `Before-the-freeze-Problem-Statement.md` and `data/raw/SOURCES.md`, when the task touches the research questions or the data.

## Rules that never bend
- Never invent a source, tool, result or link. Cite what you have read; if you cannot verify something, say so.
- A freeze is the issuer's decision, not a finding of crime. No address is tied to a named person, and no address is called criminal. Follow the wording rules of plan 10.2 in code, notes and dashboard text.
- No address-level score for a never-frozen wallet, anywhere. A full address is shown only for a wallet Tether has frozen.
- Never commit keys, `.env`, raw or interim data, model files, sealed lists or their salts.
- Nothing from the Test months, the held-out days or the live trial before the analysis lock is recorded in `progress.md`, and no change to a locked rule afterwards (later ideas are labelled exploratory).
- Never weaken, skip or delete a check to make a run pass. A failed check stops the run; fix the cause or report it.
- Never decide who does what among team members, and never guess facts about them.
- Use the pinned versions in `uv.lock` and `dashboard/pnpm-lock.yaml`. A new dependency needs a release at least 14 days old, a checked licence, and a row in plan 8.1.
- Do not create documents nobody asked for. Write in plain, direct language.

## Each session
1. Pull `main`, read `progress.md`, and say in five lines where things stand and what you will do: the task the person at the laptop gives you, or else the next open item of that person's own list in section 4 (a session started from `collaborator-prompt.md` first asks who is at the laptop, with Prem Kukreja and Gagandeep Singh as the options), or else the next open item in section 5.
2. Build it, with tests wherever the plan defines a check. Run `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .`; for dashboard work also `pnpm lint`, `pnpm test` and `pnpm build` in `dashboard/`.
3. Log it: a short entry at the top of section 10 of `progress.md` (what was done, the choices made, the checks, the next step). Commit, pull `main`, push to `main`.
4. Take the next open item of the same list, unless the person at the laptop says otherwise.
