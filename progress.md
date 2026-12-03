# FrostLine: Progress

This is the handover file. Read it first. Update it at the end of every session, even if nothing worked. The newest log entry goes at the top of section 10.

- **Repository:** https://github.com/KartikJoshi23/FrostLine (public).
- **Master laptop:** the laptop this repository was set up on. It holds the official data copy and alone runs the official steps (main BigQuery pull, analysis lock, Test scoring, daily live lists, sealing). See plan 9.5. Confirmed on 1 December 2026 (Kartik): the master laptop is the official laptop for all runs and steps.
- **From 1 December 2026, development continues on a collaborator's laptop** (Kartik's decision). That laptop downloads its own copy of the public data with `collaborator-setup.md`; data never goes through git, and its runs are for development and checks only. The BigQuery sandbox step of P0 may be completed there; the main pull runs on the master laptop. Hand-over steps: section 5.
- **Plan:** `implementation-plan.md`, version 2.3 (26 November 2026). The plan wins over this file, unless this file records a later group decision.
- **Do not build from the explainer page.** `Before-the-Freeze.html` shows the design as presented on 26 November 2026, before plan versions 2.1 to 2.3, and has not been updated since. Where it differs from the plan, the plan wins. The known differences are listed in section 5, "Explainer page against the plan".
- **Brief:** `Before-the-freeze-Problem-Statement.md`. **Audit:** `audit-log.md`. **Data sources:** `data/raw/SOURCES.md`.
- **Prompt for every new Claude Code session:** `collaborator-prompt.md`.
- **Final presentation: Tuesday 15 December 2026.** Day-by-day schedule: plan 9.2.
- **Decisions are Kartik's alone** (2 December 2026): who does what, every row of section 9, and the OPEN items of the analysis lock draft. The team, and the collaborator laptop, do development only: keep each open choice as a setting, do not decide it, and list any choice the plan does not fix in the session log for Kartik. Claude never assigns who does what.

---

## 1. Snapshot

| Item | Now |
|---|---|
| Stage | Development, started 26 November 2026. Submission 1 (project proposal) was finalised on 1 December 2026 and is kept outside the repository |
| Development gate | **Given** on 26 November 2026 (section 2) |
| Current phase | **P1 done** (merged 1 December 2026): registry, votes, list dates, court labels, seed list, evidence-graph base tables, batch rule; every audited number reproduced. **P0 done**: merged into `main` on 2 December (pull request #2). **P2 done**: merged on 2 December (pull request #5): every AUC the Zenodo benchmark reports was rebuilt to three decimals, and without the features that rebuild the balance its AUROC falls by 0.017. **P3 done** on the master laptop on 2 December: the query, its dry run and the plan 2.8 checks were merged (pull request #3), and the approved pull ran under Kartik's own BigQuery sandbox project (34 months, 22,186,484 transfers, 666.3 GB billed); all eight quality checks pass. **P4 done** on the master laptop on 2 December: code merged (pull request #4) and run on the real pull; all fourteen leakage checks pass. After P2's change (pull request #5) the features were rebuilt on 2 December, and all fourteen leakage checks pass again. **P5 Tune done** on the master laptop on 2 December (code merged, pull request #6; results merged, pull request #10): the kept model is LightGBM on the set with balance (num_leaves 15), its line 0.9585 (about 816 warnings a month in the Tune replay), and the screen is the USDT moved in the last 7 days (`reports/p5_tune.json`). Two findings for the team before the lock are in section 10 (2 December, P5 Tune). **Analysis lock drafted** on 2 December (`docs/analysis-lock.md`, pull request #11): not recorded, so the Test months stay shut; its OPEN items wait for the team (section 9). The Test step, the four checks, the verdict, RQ1, RQ2 and waterfall steps 3 to 7 refuse to run until the analysis lock is recorded. **P10**: the live service merged on 2 December (pull request #7); a two-minute recording against TronGrid passed its checks, and a one-hour sample recording for the dashboard was started. **P12**: the sealing code (RFC 6962 tree, one sealed list a day, OpenTimestamps, reveals) was merged on 2 December (pull request #9); the daily list job (screen, history, score), the seal time and the judging were built and tested on made-up data on the collaborator laptop on 3 December (pull request #13, in review) |
| Next step | (1) Kartik alone decides the OPEN items of the lock draft (`docs/analysis-lock.md`, pull request #11, merged) (section 9): the live screen and its cap, the method choices of P4 and P5, the rank bands, the three Learn start dates and the other rows marked "lock draft". (2) Master laptop: Kartik finishes the lock, records its SHA-256 in section 8 and stamps it (⛔ plan 6.6; target 4 December, latest 6 December); then `uv run python -m frostline.models.p5 test`, waterfall steps 3 to 7 and the held-out pull (⛔). (3) Collaborator laptop, development only: the CI fix is committed but not pushed (section 5, "Known errors", rows 1 and 11: the GitHub sign-in needs the `workflow` scope); P12's daily list job, seal time and judging are in review (pull request #13); next P11, then P6 to P8 (section 5, "Work the collaborator laptop can continue"). Owners are still to be assigned |
| Schedule | Behind plan 9.2 by about five days (2 December): P0 finished on 2 December (due 27 November) and P2 on 2 December (due 27–29 November); P3's pull (due by 30 November) and P4 (due 1–2 December) ran on 2 December; P5's Tune step ran on 2 December (due 3–4 December); the first rehearsal (2 December) has not run. P5 comes before the analysis lock (target 4 December, latest 6 December), so the lock date is at risk; each day it slips costs one live list (plan 9.2). Revised dates are a team decision (section 9) |
| Owners | Team roles from Submission 1 are in section 4; phase and work-package owners are still to be assigned by the team |
| Blockers | CI's python job fails on `main` since 2 December, 17:42 UTC (PyTorch not installed in CI; section 5, "Known errors"). The fix is committed on the collaborator laptop (branch `ci/install-extras`), but GitHub refused its push: a change under `.github/workflows/` needs a sign-in with the `workflow` scope (known error 11). The master laptop has its BigQuery sandbox project, Google sign-in and TronGrid key since 2 December Pull request #19 was merged on 3 December, 07:35 UTC; CI passes on `main` since |
| Last updated | 3 December 2026, collaborator laptop, Claude Code session (scene 4's results) |

## 2. Gates and approvals

| Date | Gate or decision | Where | Record |
|---|---|---|---|
| 24 Nov 2026 | Research direction D1 + D2 + D3 | Master laptop session | "Approve D1 + D2 + D3" |
| 24 Nov 2026 | Twelve planning decisions | Master laptop session | Plan 13.1, rows 1 to 12 |
| 25 Nov 2026 | Four-week live trial (since changed to fit 15 December) | Master laptop session | Plan 13.1, row 13 |
| 25 Nov 2026 | Four rule details | Master laptop session | "We agree on all four, keep them" |
| 26 Nov 2026 | First presentation done; this laptop is the master laptop | Master laptop session | "this will be the master laptop" |
| 26 Nov 2026 | Unrequested proposal documents removed | Master laptop session | "No proposal was told to made, so clean up all such useless things which were not told to build" |
| 26 Nov 2026 | Final presentation on 15 December 2026 | Master laptop session | "final presentation is on 15th December" |
| 26 Nov 2026 | Open method decisions left to Claude | Master laptop session | "select the best possible option according to you for other decisions" (plan 13.1, rows 17 to 20, 22, 23 and 25) |
| 26 Nov 2026 | Name FrostLine kept | Master laptop session | "if FrostLine makes really sense and is relevant than continue" |
| 26 Nov 2026 | **Development go-ahead** | Master laptop session | "audit the plan thoroughly, check for errors, bugs, mistakes, missing things and fix if anything is found, then start the development plan" |
| 26 Nov 2026 | Decisions about team members belong to the team only | Master laptop session | "you are not allowed to do any such thing, leave that to me, I will tell such information, do not assume anything like that" |
| 26 Nov 2026 | Public GitHub repository | Master laptop session | "https://github.com/KartikJoshi23/FrostLine - github repo, will keep it public as of now" |
| 26 Nov 2026 | P1 started | Master laptop session | "Start P1" |
| 30 Nov 2026 | Submission 1 (project proposal) prepared in LaTeX and compiled on the master laptop; kept outside the repository | Master laptop session | Course submission, not pipeline work |
| 1 Dec 2026 | Team roles in Submission 1's division of responsibility | Master laptop session | Decided by Kartik; recorded in section 4 |
| 1 Dec 2026 | Development continues on a collaborator's laptop; the BigQuery sandbox may be completed there | Master laptop session | "next is will continue the development in collaborator's laptop ... If needed than sandbox part can also be completed in his laptop" |
| 1 Dec 2026 | P1 merged into `main` (fast-forward), so a fresh clone starts from the current state | Master laptop session | "update and push in such a way that the collaborator picks up properly" |
| 1 Dec 2026 | The master laptop is the official laptop for runs and steps; the collaborator's laptop downloads its own data copy with `collaborator-setup.md` (data stays out of git) | Master laptop session | "This laptop will be the official for runs and steps"; "you only download the data in the collaborator and give the links which needs to be downloaded manually" |
| 2 Dec 2026 | Collaborator laptop set up with `collaborator-setup.md`: tools, packages, its own data downloads and TronGrid pull | Collaborator laptop session | Plan approved ("Go ahead"); downloads approved ("Approve gate 1"); the remaining set-up steps approved in the session |
| 2 Dec 2026 | BigQuery sandbox and the P0 checks on the collaborator laptop | Kartik, relayed in the collaborator laptop session | "Yes yes", to "should I set up the sandbox on my laptop and run the P0 checks" |
| 2 Dec 2026 | Pull request #1 merged; continue with the next task | Kartik, relayed in the collaborator laptop session | "Pull request merged. Continue ahead." |
| 2 Dec 2026 | P4 started | Collaborator laptop session | "Yes, start P4" |
| 2 Dec 2026 | Pull requests #2 (P0) and #3 (P3 code) merged into `main`; checked on GitHub in the session | Relayed in the collaborator laptop session | "pull request has been merged pls check" |
| 2 Dec 2026 | Kartik runs the sandbox part, so it stays on a single laptop; work on the collaborator laptop continues with the parts that need neither the master laptop nor the sandbox | Relayed by Samuel Alex in the collaborator laptop session | "Kartik will run the sandbox part so it stays in a single laptop, we will continue ahead with the other parts that can be built independently here without any requirement of masters laptop or sandbox." |
| 2 Dec 2026 | P2 started | Collaborator laptop session | "start P2 benchmark" |
| 2 Dec 2026 | Pull request #4 (P4 code) merged into `main`; checked on GitHub in the session | Relayed in the collaborator laptop session | "kartik told me its merged" |
| 2 Dec 2026 | The feature set without balance-type features (plan 3.2, L13) also leaves out the inflow and outflow totals of every window, which give net flow together | Collaborator laptop session (Samuel Alex) | "Yes, drop them", to "Should P4's set without balance-type features also drop the inflow and outflow totals?" |
| 2 Dec 2026 | Build next on the collaborator laptop, tested on made-up data: P5's code, then P10, P11 and P6 to P8 | Collaborator laptop session (Samuel Alex) | "can do all of these" |
| 2 Dec 2026 | **Main BigQuery pull approved**: dry run of 2 December, 669.6 GB in 34 monthly queries (plan: about 640 GB). It runs on the master laptop; if the master laptop's own dry run comes out higher, it stops and goes back to Kartik | Master laptop session | "Let's move ahead, approved that main pull" |
| 2 Dec 2026 | The main pull and the daily screens run on the master laptop under a new BigQuery sandbox project in Kartik's own Google account, not in Samuel Alex's project | Master laptop session | Kartik chose "My own new project" when asked which Google Cloud project the pull should run under |
| 2 Dec 2026 | Pull requests #5 to #7 merged, then #8 and #9 | Kartik | "PR merged, proceed ahead"; then "Proceed." |
| 2 Dec 2026 | Pull request #10 (P5 Tune results) opened and merged; the analysis lock drafted with its open choices marked and put in its own pull request (pull request #11) for the team; this file lists the work the collaborator laptop can continue | Master laptop session | "Proceed ahead."; then "Open a pr, remaining work will continue after limit resets, meanwhile update progress.md file that if collaborator continues the work then the part which can be done in other laptop can be continued." |
| 2 Dec 2026 | Pull request #11 (lock draft, work list) merged on GitHub by KartikJoshi23, 19:00 UTC | Kartik | GitHub |
| 2 Dec 2026 | **Decisions are Kartik's alone**: the lock draft's OPEN items and every decision in section 9. The team, and the collaborator laptop, do development only | Master laptop session | "Team won't decide OPEN items, leave all such decisions on me only, let the team or say collaborator just focus on development part." |
| 3 Dec 2026 | Next on the collaborator laptop: scene 5's numbers in P5's Test report | Collaborator laptop session (Samuel Alex) | "Scene 5 numbers", chosen from the work this laptop can do without the master laptop |
| 3 Dec 2026 | Next on the collaborator laptop: scene 4's results | Collaborator laptop session (Samuel Alex) | "Scene 4 results", chosen from the work this laptop can do without the master laptop |
| – | Ollama model download (about 2.5 GB) | – | Not given; needed in P9 |
| – | Analysis lock | – | Target 4 December, latest 6 December |
| – | Live lists count as a trial | – | Only if the verdict is "Useful early warning" |

## 3. Phase board

| Phase | Work | Owner | Dates | Status | Notes |
|---|---|---|---|---|---|
| P0 | Setup | To be assigned | 26–27 Nov | Done | Merged into `main` on 2 Dec (pull request #2): collaborator laptop set up (same lock files, own TronGrid key, own data copy); BigQuery sandbox, sizing query and delay check done there; download route tested. No TronGrid key recorded for the master laptop |
| P1 | Registry and lists | To be assigned | 26 Nov | Done | Merged into `main` on 1 Dec. All 2.2 checks pass; split counts settled. Rebuilt on the collaborator laptop on 2 Dec; all checks pass |
| P2 | Benchmark | To be assigned | 27–29 Nov | Done | "Done when" met on 2 Dec and merged into `main` (pull request #5): every AUC that Zenodo 24031003 reports rebuilt to three decimals (the headline 0.9653 against 0.965); step 2, without the features that rebuild the balance, lowers AUROC by 0.017 (95% batch-bootstrap interval 0.013 to 0.022). Report: `reports/p2_benchmark.json` (`uv run python -m frostline.evaluate.benchmark`). Steps 3 to 7 run in P5 on the main pull. Behind schedule |
| P3 | Main pull | To be assigned | 28–30 Nov | Done | Code merged on 2 Dec (pull request #3). Pull run on the master laptop on 2 Dec under Kartik's sandbox project: 34 monthly files, 22,186,484 transfers, 1,532,996 recipient summaries, 316 guard summaries; 666.3 GB billed. All eight plan 2.8 checks pass (`data/interim/bigquery/p3_quality.json`). A billing-cap bug was fixed first (BigQuery bills whole MiB; branch `p3/main-pull-run`). Finished 2 days late |
| P4 | Features and controls | To be assigned | 1–2 Dec | Done | Merged on 2 Dec (pull request #4) and run on the master laptop the same night: 21,925,096 transfers cleaned, 3,036,486 transfer facts, observations, Set A, Set B and 87 features in both versions; L1 to L14 all pass (`data/interim/features/p4_leakage.json`). Rebuilt on 2 Dec after P2's change to the set without balance (pull request #5); L1 to L14 pass again. Method choices for the team: section 10, 2 December, P4 |
| P5 | D1 models, lock, Test results | To be assigned | 3–4 Dec | In progress | Tune step run on the master laptop on 2 Dec (39 minutes): kept model LightGBM with balance (num_leaves 15), line 0.9585, screen usdt_7d (`reports/p5_tune.json`). Code merged into `main` on 2 Dec (pull request #6), tested on made-up data: before the lock, `frostline.models.p5 tune` (models on Learn, tuned on Tune, the Tune replay, the line for 1,000 warnings a month, the kept model, the screen); after it, `p5 test` (the four checks, the verdict, RQ1, RQ2) and `frostline.evaluate.waterfall` (steps 3 to 7), both refused until the lock is recorded. Runs on the master laptop on the rebuilt features. GraphSAGE (Colab) not built. Results merged on 2 Dec (pull request #10). Analysis lock drafted on 2 Dec (`docs/analysis-lock.md`, pull request #11), not recorded; it waits for Kartik's decisions (section 9). On 3 Dec (branch `p5/honest-count`): the Test step also gives scene 5's honest count (right, early and wrong per 1,000 warnings, with batch-bootstrap bands) at the line for 1,000 warnings a month and at lines for 100 and 500 set on Tune; `p5 lines` adds those two lines to the Tune report, before the lock only. Also on 3 Dec (pull request #21): scene 4's results, the checklist's lead-time curve against Set B and the time machine, which the Test step writes to `data/final/`, not to `reports/`. ⛔ analysis lock |
| P6 | D2 freeze types | To be assigned | 5–8 Dec | Not started | |
| P7 | D3 cost to frame | To be assigned | 5–8 Dec | Not started | |
| P8 | Networks and list F | To be assigned | 1–8 Dec | Not started | |
| P9 | Serving and AI helpers | To be assigned | 1–9 Dec | Not started | |
| P10 | Live service | To be assigned | 27 Nov–3 Dec | In progress | Written and tested on 2 Dec and merged into `main` (pull request #7): watchers, daily quota guard, recorder, DuckDB store, recorded mode, `/live/stream` (Server-Sent Events) and `/live/health`. A two-minute test against TronGrid (85 calls) passed its checks; a one-hour sample recording for the dashboard was started the same day. "Done when" (24 hours without errors or quota warnings) needs a 24-hour run |
| P11 | Dashboard | To be assigned | 27 Nov–12 Dec | Not started | Skeleton from P0 builds and passes its tests |
| P12 | Live lists | To be assigned | 2–14 Dec | In progress | Sealing merged on 2 Dec (pull request #9): RFC 6962 tree, one sealed list a day, OpenTimestamps, reveals, 18 tests. Built and tested on made-up data on 3 Dec on the collaborator laptop (pull request #13, in review): the daily list job (`frostline.trial.daily`: screen, TronGrid history, score; the screen query's dry run for a Tune-month day reads 4.12 GB), the seal time (`frostline.trial seal-time`) and the judging (`frostline.trial judge`). Rehearsals were due 2 and 3 Dec and have not run |
| P13 | Quality and final pack | To be assigned | 5–13 Dec | Not started | |

Status words: Not started, In progress, Blocked, In review, Done. The dates are the original schedule of plan 9.2; see the Schedule row in section 1.

## 4. Team roles and work packages

**Team roles, as decided by Kartik for Submission 1's division of responsibility (1 December 2026).** These are the team's own words; do not change them without the team.

| Member | Area | Oversees | Main work |
|---|---|---|---|
| Kartik Joshi | Project Lead, Solution Architect and Lead Developer | Formulation; the system architecture; the build of the core system | Research design; end-to-end architecture; point-in-time feature pipeline (Full, Clean, Owner-only); all models, including the neural networks (multilayer perceptron, GraphSAGE); network analyses; AI helpers; evaluation framework; cost-to-frame simulation; analysis lock and daily sealed lists; integration |
| Prem Kukreja | Dashboard and DevOps | The live-service and dashboard phases (P10, P11) | Recorder and recorded mode of the live service; the dashboard's console mode with the system-health panel; team environments and CI (uv and pnpm lock files, pre-commit, GitHub Actions); scripts for report tables and figures |
| Samuel Alex | Research and Quality Assurance | Literature survey; testing and verification | Literature review; reproduction of the Early Detection benchmark; test suite (leakage checks L1 to L14, data and robustness tests, the never-frozen check, verification of the sealed lists' proofs); review of outputs against the wording and safeguard rules |
| Gagandeep Singh | Data Engineering | Data and the data pipeline | All data acquisition (freeze and vote events, the BigQuery pull within the free quota, sanctions lists, court labels); preprocessing and cleaning (one address format, planted transfers, registry, seed list); comparison-wallet samples and exchange-wallet list; data-quality checks; data dictionary, licence records and SHA-256 manifest; daily data refresh for the live lists |

The groups of work are in plan 9.3. Phase and work-package owners are written here by the team; they are still to be assigned.

| Package | Owner |
|---|---|
| A. Data, live feed and official runs | To be assigned |
| B. Early warning | To be assigned |
| C. Labels, networks, evidence graph, AI helpers | To be assigned |
| D. Serving and dashboard | To be assigned |
| Encrypted backup of the trial store | To be assigned |

## 5. Environment on the master laptop (26 November 2026)

| Item | State |
|---|---|
| Python | 3.12.13 installed through uv 0.11.28 (uv printed a harmless warning about a version shortcut link). `.venv` holds all 241 locked packages, including every optional group |
| Install rule | `uv.lock` resolved with `exclude-newer = 2026-11-12`; `dashboard/pnpm-workspace.yaml` sets `minimumReleaseAge: 20160` (14 days) |
| Key versions | DuckDB 2.0.0, Polars 2.1.0, pandas 3.1.1, PyArrow 26.0.1, Pandera 0.36.0, Dagster 1.13.29, MLflow 3.18.0, scikit-learn 1.9.1, LightGBM 4.7.0, NetworkX 3.7, PyTorch 2.15.0 (CPU), PyTorch Geometric 2.8.1, NetworKit 11.3, LangGraph 1.2.20, FastAPI 0.162.5, httpx 0.28.1, Ruff 0.17.4 |
| Dashboard | Node 22.21.1, pnpm 10.30.3; React 19.3.1, TypeScript 5.9.3, Vite 8.3.8, Motion 14.13.0, GSAP 3.15.1, three 0.187.0 and the rest of plan 7.3.4 |
| git | `main` (first commit, CI passed) and `p1/registry` (P1 work); remote https://github.com/KartikJoshi23/FrostLine; pre-commit hooks installed |
| Ollama | Not installed (P9, after the download is approved) |
| Hardware | 8 threads, 16 GB RAM, 2 GB GPU, about 197 GB free on D: |

**P0 findings**
1. DuckDB 2.0.0, Polars 2.1.0 with Pandera 0.36.0, Dagster's blocking checks and LightGBM's contributions all work for our needs (`tests/test_stack.py`).
2. The OpenTimestamps `ots` command fails on Windows, because python-bitcoinlib 0.12.2 looks for an old OpenSSL library. The `opentimestamps` library's calendar client works, so P12 stamps through it (plan 8.1).
3. Every optional group installs and imports on Windows.
4. Plain `uv sync` removes the optional groups. Use `uv sync --all-extras` to keep them.

**Rerun P1 on the master laptop:** `uv run python -m frostline.registry.pull`, then `frostline.registry.build`, `frostline.ofac_history`, `frostline.lists`, `frostline.seeds` and `frostline.kg` (each with `uv run python -m`). Or run them all in order, with the blocking checks, from Dagster: `uv run dagster dev -m pipelines.definitions`.

**Set up another laptop:** follow `collaborator-setup.md` (tools, code, TronGrid key, BigQuery sandbox, data downloads and checks).

**Hand-over to the collaborator's laptop (1 December 2026)**
1. Clone https://github.com/KartikJoshi23/FrostLine and stay on `main`, which now includes P1. Start each new phase on its own branch (for example `p2/benchmark`).
2. Set the laptop up with `collaborator-setup.md`, sections 1 to 3. Put your own TronGrid key in `.env` (never commit it); the P1 pull and P10 use it.
3. Data is not in git. Download it with `collaborator-setup.md`, section 5: twelve manual links, then the P1 commands, which pull TronGrid and the OFAC history and build the rest. The pull reads TronGrid up to the new date, so `frostline.manifest verify` lists changed files on this laptop; that is expected (the build still checks the audited numbers at the 24 November cut-off). The official data copy stays on the master laptop.
4. P0 on this laptop: the BigQuery sandbox (`collaborator-setup.md`, section 4; one Google Cloud account per person; the sandbox has 10 GiB of lifetime storage), the sizing query and the BigQuery delay check. Record the bytes scanned in section 7. Then prepare P3's dry run and show its size for approval. ⛔ The main pull needs that approval and runs on the master laptop.
5. Build from the plan, never from `Before-the-Freeze.html`. The table below lists where the page is out of date.

**Work the collaborator laptop can continue (2 December 2026)**

Only the master laptop holds the main pull, the features and the models. On the collaborator laptop, code is built and tested on made-up data, as for P4 and P5. Start each item on its own branch from the latest `main`, and pull `main` before editing this file.

| # | Work | Plan | Notes |
|---|---|---|---|
| 1 | Read the lock draft, `docs/analysis-lock.md` (pull request #11), for reference only: its OPEN items are Kartik's decisions (section 9) | 6.6 | No code. The draft is not the lock: never write its SHA-256 in this file; recording it is a ⛔ step on the master laptop |
| 2 | **Built on 3 December** (pull request #13, in review; session log). The daily list job, steps 1 to 3: the screen as a BigQuery query, the 180-day TronGrid history of each kept wallet, and scoring with the locked features, set-asides, skips and line. Its output is the CSV that `frostline.trial seal` reads (wallet, rank_band) | 6.9 | Keep the screen number and its cap as settings, since both are OPEN. BigQuery: dry runs only; a charged query needs approval (section 2). The job's features must equal `frostline.features.build`'s for the same wallet and cut-off; test that on made-up data. Days from 1 November 2026 stay untouched until the lock: `bq.check_window` refuses them, so the job needs a path that opens only once the lock is recorded, and TronGrid tests use an older window (for example the Tune months) |
| 3 | **Built on 3 December** (pull request #13, in review; session log). The rest of P12: the seal time (the time of the Bitcoin block that confirms a root, from the upgraded `.ots` proof) and the judging of hits (votes after the seal time, 30-day windows) | 6.9, RQ2 | Sealing and reveals are built (pull request #9). Lists, salts and trees never leave the master laptop |
| 4 | P11, the dashboard | 7.3 | The skeleton builds; scenes can use P10's recorded mode |
| 5 | P6 (D2 freeze types), P7 (D3 cost to frame), P8 (networks and list F) | 3.4, 4, 5.2, 5.3 | Code and tests on made-up data. Their runs on real data, and all Test work, come after the lock, on the master laptop |
| 6 | P10's 24-hour run, if Kartik chooses this laptop | 7.2 | `uv run python -m frostline.live serve`, with this laptop's own TronGrid key |
| 7 | **Fix committed on 3 December** on branch `ci/install-extras` (collaborator laptop): `uv sync --locked --all-extras`; its push needs the `workflow` scope (known error 11). Make CI pass again. Since 2 December (17:42 UTC) the python job on `main` fails: it runs `uv sync --locked` without the `nn` extra, so the tests of P5's network stop at `import torch` | – | For example, install the extra in `.github/workflows/ci.yml`, or skip those tests when PyTorch is missing. Pull request #11 fails the same way, though it changes no code |

Stays on the master laptop: recording and stamping the lock, `p5 test`, waterfall steps 3 to 7, the held-out pull, the rehearsals, the daily live lists and their sealing, and every run on the main pull's data. Still waiting for approval: the Ollama download (P9) and the FATF report (section 9).

**Known errors and how to handle them (2 December 2026)**

| # | Where | Error | What to do |
|---|---|---|---|
| 1 | CI, python job, step "Tests" | Red on `main` since 2 December, 17:42 UTC (pull request #10 was merged red): `ModuleNotFoundError: No module named 'torch'` at `src/frostline/models/zoo.py:221`. 1 failed (`tests/test_models.py::test_each_candidate_learns_a_clear_signal_and_scores_the_same_twice[mlp]`) and 5 errors (the Tune and Test tests of `tests/test_p5.py`); 273 passed, 4 skipped. Cause: `.github/workflows/ci.yml` runs `uv sync --locked`, which leaves out the `nn` extra | Fix ready (3 December, collaborator laptop): branch `ci/install-extras` installs every extra (`uv sync --locked --all-extras`), as on the laptops; skipping the tests would weaken them. On Linux the nn extra is the CUDA build of PyTorch, about 3 GB of wheels. Not pushed yet: row 11 |
| 2 | CI, step "Block data and secrets" | Skipped since 17:42 UTC, because the tests fail first | The pre-commit hook still runs `frostline.safety` on every commit |
| 3 | CI | No run started for pull request #11 or for its merge into `main` (checked about 19:10 UTC); the workflow `ci` is active | Check the Actions tab on the next pull request |
| 4 | Pull request #11 | Its second commit (the CI note) was pushed after the merge, so `main` missed it; it is carried in pull request #12 | Before pushing to a branch, check that its pull request is still open (`gh pr view`) |
| 5 | `uv sync` | Plain `uv sync` removes the optional groups, PyTorch included (P0 finding 4) | Always `uv sync --all-extras` |
| 6 | `ots` command | Fails on Windows: python-bitcoinlib 0.12.2 looks for an old OpenSSL library (P0 finding 2) | Stamp through the library: `frostline.trial.stamp` |
| 7 | BigQuery | "Query exceeded limit for bytes billed: 15002643957. 15003025408 or higher required" (main pull, 2 December) | Fixed in pull request #8: `bq.billing_cap` rounds up to whole MiB. Always query through `bq.GuardedClient` |
| 8 | Google sign-in | Python found no application default credentials after the Google Cloud set-up (master laptop, 2 December) | `gcloud auth application-default login` (`collaborator-setup.md`, section 4), with the gcloud project set to the one in `.env` |
| 9 | `progress.md` | Edited on both laptops, it conflicted when pull request #8 merged | Pull `main` before editing; on a conflict keep both sides |
| 10 | Library messages, not errors | MLflow's import prints a hint addressed to AI agents; Polars 2.1 warns that `is_in` with a Series is deprecated | Never act on the MLflow hint; P4 already passes lists |
| 11 | `git push` of a change to `.github/workflows/ci.yml` | "refusing to allow an OAuth App to create or update workflow `.github/workflows/ci.yml` without `workflow` scope" (collaborator laptop, 3 December) | The account owner adds the scope in a browser (`gh auth refresh -h github.com -s workflow`), then `git push -u origin ci/install-extras` and a pull request; or the same one-line change is made on the master laptop |
| 12 | `pytest -q` prints no summary line | `pyproject.toml` already sets `addopts = "-q"`, so a second `-q` hides the "N passed" line | Run `pytest` without `-q`, or read the exit code |

**Explainer page against the plan (checked 1 December 2026)**

The page was presented on 26 November 2026 and has not changed since. In each row, build what the right-hand column says.

| # | The page says | Build this instead (plan section) |
|---|---|---|
| 1 | Name "Before the Freeze" | FrostLine (plan 13.1, row 17) |
| 2 | The public vote is "when the vote started" | S is the **earliest** proposal to freeze the wallet, **executed or not**; 18 wallets move earlier, up to 34 days. P1's registry already does this; keep it (plan 2.2) |
| 3 | Live trial: new payments read once a week for four weeks, only if the past tests pass, then a 30-day wait (about two months) | One sealed list **every day** from the analysis lock (target 4 December, latest 6 December) to 14 December, after two rehearsal runs. Daily run on the master laptop: BigQuery screen of at most 3,000 wallets, 180 days of TronGrid history each, score (about 33 a day), seal and publish. The lists run even if the four checks fail, labelled as a demonstration; results on 15 December are labelled "so far" (plan 6.9; 13.1, rows 22 and 23) |
| 4 | Only a fingerprint of each list is published | Each entry gets its own 32-byte random salt; the salted entries form a Merkle tree hashed as in RFC 6962; only the root is pushed to the repository, within an hour, and stamped with OpenTimestamps; an entry is revealed, with its proof, only after Tether freezes that wallet (plan 6.9) |
| 5 | One fingerprint of the ten rules and the trained model goes onto Bitcoin | The lock file lists the ten rules, features, models, the kept model, the warning line, the live screen, metrics, thresholds and success rules; its SHA-256 is stamped with OpenTimestamps, and the trained model file is fingerprinted too (plan 6.6). Stamp through the `opentimestamps` library: the `ots` command fails on Windows (P0 finding 2 above) |
| 6 | Data splits: Learn, Tune, Test, then "Live: four weeks, later" | There is also a **held-out** period, 1 November 2026 to the lock (178 wallets in 58 batches by 23 November), pulled and scored only after the lock (plan 2.7, 6.9) |
| 7 | Models: checklist, logistic regression, decision trees, neural network | Also random and activity-only rankings as the floor, and GraphSAGE (PyTorch Geometric, on Colab), kept only if it beats LightGBM on the Tune months (plan 3.3) |
| 8 | RQ5 follows the money one step to exchange wallets | One hop, and two hops through deposit-like wallets (plan 4, RQ5) |
| 9 | Taiwan court data: 638 TRON wallets | 640 valid TRON wallets (480 fraud platform, 160 pseudo broker), from the P1 recount (plan 0, version 2.3) |
| 10 | Nine-step technology chart; "Dashboard, later", designed in the last stage | The flow in plan 7.1 adds the evidence graph in DuckDB (plan 3.7; base tables built in P1), the live service with TronGrid watchers, quota guard, recorder and Server-Sent Events (plan 7.2) and the daily live lists. The dashboard is already specified (plan 7.3: story mode and console mode), and its skeleton is built (P11) |
| 11 | "Parquet files: raw copies, never changed" | Raw data are the original downloads and append-only JSON lines in `data/raw/trongrid/`, listed with SHA-256 in `data/MANIFEST.csv`. Built tables (Parquet or CSV) go in `data/interim/` and `data/final/`. Never rewrite raw files |
| 12 | The tool list | Also uv with Python 3.12, pnpm with a 14-day release-age rule, pre-commit with Ruff and Biome, marimo notebooks (Jupyter only on Colab), Hypothesis, httpx with tenacity, sse-starlette and the dashboard tools of plan 7.3.4. Versions and licences: plan 8.1; add a dependency only under plan 8.3 |
| 13 | AI helpers run on "Qwen3, about 2.5 GB" | Default Qwen3 4B, tested against two candidates in P9 (plan 3.8). ⛔ The model download needs approval first (section 2) |

## 6. Data state

| Item | State |
|---|---|
| `data/raw` | Downloaded on 24 November 2026; `data/MANIFEST.csv` lists every data file with SHA-256 (128 files, rebuilt on the master laptop after P5's Tune step on 2 December) and verifies (`uv run python -m frostline.manifest verify`). Other laptops download their own copy with `collaborator-setup.md`; there, files from sources that update daily differ from the manifest, which is expected |
| BigQuery | P0 checks on 2 December in the collaborator laptop's sandbox project: 15.7 GB billed. Main pull on 2 December in the master laptop's sandbox project (Kartik's): 666.3 GB billed in 34 queries (plan 2.3) |
| TronGrid | Event census to the end of 23 November 2026 from the audit (temporary scripts; rebuilt in P1) |
| Registry (P1) | `data/interim/registry/`: 11,728 freeze, release and destroy events to 26 Nov 2026 15:16 UTC; 12,052 votes, 11,918 executions; 9,416 wallets (frozen or voted on). Every audited number reproduced at the 24 November cut-off (`summary.json`) |
| Lists (P1) | `data/interim/lists/`: OFAC 352 (348 dated from the mirror's history), UK 49, EU 3, NBCTF 688 (590 active); 1,038 distinct; 993 of them frozen by the cut-off. Court labels: 640 TRON wallets (480 fraud platform, 160 pseudo broker) |
| Seed list (P1) | `data/final/seed_wallets.csv`: 19,348 wallets (registry, lists, court labels, 9,249 Early Detection normals). Fingerprint in section 8 |
| Evidence graph (P1) | `data/interim/kg/`: 21,427 nodes, 32,285 dated facts (644 undated: court labels and 4 OFAC entries) |
| Transfer store (P3) | `data/raw/bigquery/pull/`: 34 monthly Parquet files, January 2024 to October 2026 (2.9 GB): 22,186,484 transfers, 1,532,996 recipient summaries and 316 guard summaries, with addresses in BigQuery's `0x` form (converted on load); `pulls.jsonl` logs each month's job, bytes and seed fingerprint. Quality report: `data/interim/bigquery/p3_quality.json`, all eight checks pass |
| Transfers, facts and features (P4) | `data/interim/transfers/`: 21,925,096 non-zero transfers, 261,388 zero-value records apart, 316 guarded wallet-months, 4,334,378 addresses; 2,219,056 inflows of 10 USDT or less, 483,382 of them from lookalike senders. `data/interim/kg/transfer_edges.parquet`: 3,036,486 facts (2,736,414 paid, 224,214 paid by a stranger, 75,858 looks like). `data/interim/features/`: observations, Set B and features for Learn and Tune; Test only as a total (637,392 rows) until the analysis lock. Learn: 3,701 frozen wallets (908 not warnable), 10,266 of their moments scored and 19,193 set aside for thin history, 345,273 Set A rows scored, 25,175 Set B pairs. Tune: 573 frozen wallets (5 not warnable), 2,182 moments scored, 54,945 Set A rows scored, 3,757 Set B pairs. Leakage checks L1 to L14 pass (`p4_leakage.json`) |
| Models (P5 Tune) | `data/final/models/`: 21 fitted models (three candidates and four baselines on each of three feature sets), each with its SHA-256 in `reports/p5_tune.json`; MLflow store in `data/mlflow`. Kept: LightGBM with balance (SHA-256 `00977f50d00b8fb22928ae3f9af5881ce5b382fef1301a9205a6b74eaf1f002d`). Never committed |
| `archive/` | Local only (git-ignored): the original brief |
| Third-party PDFs in the root folder | Local only (git-ignored) |

## 7. Quotas used

| Month | BigQuery scanned (of 1 TiB free) | TronGrid calls, peak day | Notes |
|---|---|---|---|
| November 2026 | 0 | 26 Nov: 316 TronGrid calls without a key (P1 pull), plus a few test calls; GitHub: about 10 API calls and 38 files (OFAC history) | The free BigQuery month ends on 30 November |
| December 2026 | 682.0 GB: 15.7 GB in the collaborator laptop's sandbox (2 Dec, P0 checks and P3 probes, 12 queries; 127 dry runs, not charged; then one dry run of the P12 screen, 4.12 GB, not charged) and 666.3 GB in the master laptop's sandbox (2 Dec, the main pull, 34 queries; one first attempt refused by BigQuery without charge; 105 dry runs and a 0-byte hash check, not charged) | 2 Dec, collaborator laptop's key: 323 TronGrid calls (318 for the P1 pull; 5 to check the formats the P3 spot check reads), then for P10 85 calls for a two-minute test recording and a one-hour sample recording (about 2,000 calls by the plan's estimate). 2 Dec, master laptop's key: 200 calls (the P3 spot check). GitHub: 38 OFAC history snapshots; 19 data files downloaded (81.8 MB) | The free monthly allowance of 1 TiB started again on 1 December. P2, P4 and P5 used no BigQuery and no TronGrid. In the master laptop's project about 433 GB remain for December if the allowance is per project; Google's sandbox page does not say whether it is per project or per account |

## 8. Locks, seals and live lists

| Item | Target date | SHA-256 or Merkle root | Bitcoin block | Notes |
|---|---|---|---|---|
| Seed list, fixed before the pull (plan 2.3) | 26 Nov 2026 | SHA-256 `546809ec7d1a54b994a4901b33bac4ceb32d15a688e1c0b2e8c00220ddb57f7c` | – | 19,348 wallets in `data/final/seed_wallets.csv` |
| Ten rules and analysis lock | 4 Dec 2026 (latest 6 Dec) | – | – | Before any Test score (plan 6.6). Draft: `docs/analysis-lock.md` (pull request #11, 2 Dec), not recorded. Its SHA-256 is written here only after Kartik has settled the OPEN items and approves (⛔) |
| Rehearsal runs | 2 and 3 Dec 2026 | – | – | Never judged. Not run (the daily list job is not built); how they run before the lock is open (section 9) |
| Daily live lists | 5 to 14 Dec 2026 | – | – | One row per list, added when sealed: date, root, block, size, hits so far |

## 9. Decisions waiting

| Decision | Who decides |
|---|---|
| Owners of the work packages and phases (sections 3 and 4) | Kartik |
| Revised dates for the phases that slipped (P0, P2, P3) and for the analysis lock | Kartik |
| Who keeps the encrypted backup of the trial store | Kartik |
| Interim report date, if there is one | Kartik |
| P4's method choices that the plan does not fix (section 10, 2 December, P4): keep or change each before the analysis lock; listed in the lock draft, section 12 | Kartik |
| The live screen (plan 6.9): keep its cap of 3,000 wallets a day, which kept 6 of the 52 Tune replay warnings and 3 of the 15 right ones, or change the screen, before the lock (section 10, 2 December, P5 Tune; lock draft, section 6) | Kartik |
| P5's method choices that the plan does not fix (section 10, 2 December, P5): keep or change each before the analysis lock; listed in the lock draft, section 12 | Kartik |
| The rank bands each sealed entry carries (plan 6.9 does not define them; lock draft, section 11) | Kartik |
| The three Learn start dates of the robustness repeat (plan 6.5 does not name them; lock draft, section 7) | Kartik |
| Keep or drop the repeat with half as many comparison wallets, which the explainer page promises but plan 6.5 does not list (lock draft, section 7) | Kartik |
| Whether GraphSAGE is tried on the Tune months before the lock (plan 3.3); it needs the master laptop's features on Colab. If not, the lock reports it as not tested | Kartik |
| Whether `p5 test` checks the nine model files against their SHA-256 in code before scoring; the lock draft has it as a manual step (section 0) | Kartik |
| How the two rehearsals run before the lock: plan 6.9 has them read the latest days, which plan 6.6 keeps untouched until the lock (for example, rehearse with a cut-off in the Tune months) | Kartik |
| The daily list job's choices that the plan does not fix (section 10, 3 December, P12 daily list job): the call budget of a run (6,000), the pages read per wallet (10, so a wallet with more than 2,000 transfers in 180 days is set aside as "history_cut"), the rank bands, and the three differences from the P4 features listed there; and the block header sources for the seal time (default mempool.space and blockstream.info, both asked and required to agree; their terms were read on 3 December) | Kartik |
| Scene 5's lines for 100 and 500 warnings a month (plan 6.2, 6.7; lock draft, row 8): set on the Tune months the same way as the main line, which is this session's reading of 6.7; run `uv run python -m frostline.models.p5 lines` on the master laptop before the lock, and write the two lines into the lock (section 10, 3 December, scene 5) | Kartik |
| Scene 4's time machine (section 10, 3 December, scene 4): 60 frozen wallets over the 90 days before their vote, drawn with a fixed seed; their Set B wallets at 90 days as the comparison wallets; the strip kept in `data/final/`, out of git | Kartik |
| ⛔ Download the FATF report (2026, targeted report on stablecoins and unhosted wallets; the brief cites it), so that the checklist baseline's rules can be checked against the wording of its Annex A. Until then they follow the plan's mapping only (3.1) | Kartik |

## 10. Session log (newest first)

### 3 December 2026, afternoon · collaborator laptop · Claude Code session · P5, P9, P11: scene 4's results

- **Who and where:** Samuel Alex, with Claude Code, on the collaborator laptop; development only, on made-up data (no official run, no download, no query). Branches `p5/scene4` (pull request #21, stacked on #20) and `p11/scene4` (pull request #22, stacked on #14).
- **Why:** scene 4 (plan 7.3.2) shows lead-time curves at the eight moments and "a replay of already-frozen wallets as they looked on past dates, beside anonymous comparison wallets". The Test step gave the model's and the single number's curves (check 1), but not the checklist's curve, and nothing for the replay.
- **Done:**
  - The Test step gives the checklist's AUROC against Set B at each moment (`rq2_checklist_by_moment`), on check 1's matched sets and resamples.
  - `replay.time_machine`: already-frozen Test wallets on each of the 90 days before their vote, beside their Set B wallets at 90 days on the same dates, from the Test replay's daily scores; up to 60 frozen wallets whose 90 days all lie in the Test months, drawn with a fixed seed. No wallet and no identifier; the order is shuffled and the scores are rounded to four digits. `p5 test` writes it to `data/final/p5_time_machine.json`, never to `reports/`: anonymous as it is, a path of daily scores is still one wallet's (plan 10.1, rule 4).
  - The read-only API gives the checklist's curve in `/api/results/lead-times` and serves the strip at `/api/results/replay`; the never-frozen check passes on it. Scene 4's strip uses the result's own warning line and days, and draws and counts a wallet only on the days it was scored; until the result exists it shows sample data, labelled, as before.
- **Tests:** `p5/scene4`: pytest 307 passed (new: the strip's dates, gaps, rounding and no wallet; which wallets are shown; the Test step's checklist curve and strip). `p11/scene4`: pytest 318, Vitest 30, Playwright 25 passed: with "not ready" answers every screenshot is unchanged, and with made-up ready results scene 4 carries no sample label. `tsc`, `pnpm lint`, `pnpm build` pass.
- **For Kartik:** the strip's choices, which the plan does not fix (section 9): 60 frozen wallets over 90 days, their Set B wallets at 90 days as the comparison wallets, the strip kept out of git.
- **Next step:** review of #21 after #20, and of #22 after #14. With these, every results scene reads the Test step's outputs once they exist, except scene 7's meter for the simulated wallet, which no step produces yet.

### 3 December 2026, midday · collaborator laptop · Claude Code session · P5: scene 5's numbers

- **Who and where:** Samuel Alex, with Claude Code, on the collaborator laptop; development only, on made-up data (no official run, no download, no query). Branch `p5/honest-count`, from `main`.
- **Why:** scene 5 of the dashboard (plan 7.3.2) shows, per 1,000 warnings, how many were right, how many early and how many wrong, with batch-bootstrap bands, at the main line and in the 100 and 500 views (6.2, 6.7). `reports/p5_test.json` gave only right per 1,000 at the main line.
- **Done:**
  - `replay.honest_count`: right, early and wrong per 1,000 judged warnings, by weight. Early means right, with the vote at least 7 days (`early_days`) after the warning. Each has a 95% interval from 1,000 resamples of freeze batches, with check 3's units and seed: the right warnings of one batch move together, and every other warning is a unit of its own.
  - The Tune step sets the kept model's lines for 100 and 500 warnings a month (`per_month_variants`) on the same Tune days the same way as the main line, and writes them with the warnings a month each gives under `kept_model.lines`.
  - `uv run python -m frostline.models.p5 lines` adds those lines to the Tune report already written on 2 December, without refitting: it checks the data files and the kept model's file against their SHA-256 in the report, scores the Tune days with the saved model, and writes nothing unless the main line comes out exactly as before. It is refused once the lock is recorded.
  - The Test step writes `honest_count` for 100, 500 and 1,000 a month: each view's line, its warnings a month on Test, and right, early and wrong with their bands. A view whose line was not set on Tune is null; it is never set on Test.
- **Tests:** pytest 285 passed. New: the honest count on made-up warnings (values, batch units, bands, the empty case); the Tune lines (a smaller workload has a higher line, and no line gives more than its workload); `p5 lines` (the same lines as the Tune step, refused after the lock or with a different model file); the Test step's three views. `ruff check` and `ruff format` pass.
- **For Kartik:** the lines for 100 and 500 are set on Tune because 6.7 sets the warning line there and adds "results at 100 and 500 a month are shown too"; setting them on Test would choose a line after seeing the Test months. Before the lock, run `p5 lines` on the master laptop (it scores the Tune days once, as in the Tune step's replay), commit `reports/p5_tune.json`, and write the two lines into the lock's row 8. The lock's code row is filled in on the lock day, so it will name a commit that includes this change once it is merged.
- **Next step:** review of `p5/honest-count` (pull request #20). The read-only API's honest counts read `honest_count`: that change went into `p11/dashboard` (pull request #14), which holds P9 since pull request #18 was merged into it.

### 3 December 2026, early hours · collaborator laptop · Claude Code session · CI fix; P12 daily list job, seal time and judging

- **Who and where:** Samuel Alex, with Claude Code, on the collaborator laptop. Asked: "Updates have been pushed from the masters laptop so fetch all the updates and then proceed ahead accordingly". `main` was fetched and read (pull requests #5 to #12), and the work followed section 5's order. The P11 work in progress was set aside on this laptop (a local `git stash`).
- **Done:**
  - CI (work item 7, known error 1): `.github/workflows/ci.yml` runs `uv sync --locked --all-extras`. Committed on branch `ci/install-extras`; GitHub refused the push (known error 11). Locally all 283 tests then passed, none skipped; in CI the 4 data tests stay skipped by design, since data never go into git.
  - P12 daily list job (work item 2): `src/frostline/trial/daily.py`, steps 1 to 3 of plan 6.9, with `screen --dry-run | --approved-bytes N`, `history` and `score`; and `TronGrid.account_trc20_pages` (`/v1/accounts/{address}/transactions/trc20`, as documented on developers.tron.network). The output is `trial_store/<date>/list.csv` (wallet, rank_band) for `frostline.trial seal`, with `funnel.json` beside it (counts only). Every file names wallets that were not frozen, so all stay in `trial_store/`; scores are never written or printed.
  - Gates in the code: a cut-off after 1 November 2026, 00:00 UTC, is refused until the lock is recorded, and a live list needs the lock; rehearsals with older cut-offs run now. The BigQuery step dry-runs freely and runs only within approved bytes. The history step refuses a registry built before the cut-off (refresh P1 first) and spends from the live service's daily quota file.
  - Tests: `tests/test_daily.py`, 10 tests on made-up wallets with a stand-in TronGrid and BigQuery: the job's features and statuses equal `frostline.features.build`'s for the same wallets and cut-off; paging, the page cap, the call budget and the quota; a transfer seen from both sides counts once; voted and listed wallets are skipped before any call; the day's list seals. Full suite: 293 pass.
  - BigQuery: one dry run of the screen for the cut-off of 10 December 2025 (a Tune day): 4.12 GB, not charged (plan 6.9 estimates 4.3 GB).
  - The rest of P12 (work item 3). `frostline.trial seal-time --date D` reads the Bitcoin block of the upgraded proof from block explorers (Esplora API: block hash by height, then the header) and checks it three ways: the header hashes to that block, every source gives the same header, and OpenTimestamps' own check finds the proof's digest as the header's Merkle root. Its time is the seal time, written once to `trial/D/seal.json`. Only a block height and hash leave the laptop. `frostline.trial judge` applies plan 6.9 and RQ2 to the live lists with a seal time: hits and early hits so far, pending entries, wrong ones only after 30 days, votes before the seal time apart; votes caught, caught early, missed, and set aside (from the job's new private `statuses.parquet`: each screened wallet's status, never its score); trial or demonstration from the Test verdict. It prints counts only; with `--approved` it writes `trial/summary.json`, where a wallet appears only for a hit whose freeze has executed. Votes count only up to the registry's last refresh. Tests: `tests/test_trial_judge.py` (10, a made-up proof and header, a stand-in explorer); with the daily job's, 38 P12 tests pass.
  - Terms read on 3 December in the browser: mempool.space (terms of 10 July 2024: "as is", no limit on non-commercial use; its API page says it enforces rate limits) and Blockstream (terms of use, version 1.0: "as is"; nothing on the API). Neither needs a key for these two calls.
- **Choices for Kartik** (the plan does not fix them; each is a setting in `daily.Choices` or on the command line):
  1. The screen number and cap come from the Tune report (`usdt_7d`) and `config/settings.toml` (3,000): lock draft, section 6 (OPEN).
  2. The call budget of a run: 6,000 (plan 6.9's estimate). Wallets left when it runs out are "not_read" and counted.
  3. Pages read per wallet: 10, so up to 2,000 transfers in 180 days. A longer history is set aside as "history_cut" and counted, because a cut history would give wrong features. A screen by USDT moved will keep many busy wallets; the rehearsals should measure how many.
  4. Rank bands: none by default (every entry "all"); edges can be given (`--bands 10,25`): lock draft, section 11 (OPEN).
  5. Three differences from the P4 features: the "so far" count of the 3-payment rule sees only the 180 days read, not everything since 1 January 2024; the planted-transfer rule judges a sender on the kept wallets' histories only; local-network facts come from the registry and evidence graph as last refreshed (the transfer facts end with the main pull, October 2026).
  6. TronGrid's account records carry no log index, so the job gives each transfer an index made from a hash of its sender, receiver, amount and order within the transaction. No feature uses it.
  7. The seal time's block header sources: mempool.space and blockstream.info by default, both asked and required to agree (`blocks.SOURCES`). The plan names none.
  8. In the judging, an entry whose wallet was voted on between the data cut-off and the seal time is neither a hit nor wrong; it is counted apart ("voted_before_seal"), since plan 6.9 counts only votes after the seal time.
- **Not done:** P11 (in progress, stashed on this laptop), P6 to P8. The rehearsals and the daily runs stay on the master laptop.
- **Next step:** the account owner adds the `workflow` scope so the CI fix can be pushed (known error 11); review of pull request #13; then P11 and P6 to P8 here.

### 2 December 2026, late night · master laptop · Claude Code session · decisions to Kartik; known errors

- **Asked:** "Team won't decide OPEN items, leave all such decisions on me only, let the team or say collaborator just focus on development part. Make sure the errors(pr errors of cli and so on) are mentioned in progress.md so collaborator picks it up, as collaborator will continue ahead now."
- **Done:** every decision in this file now names Kartik (header, snapshot, sections 2, 3, 5, 8 and 9); section 5 has "Known errors and how to handle them"; the CI note that missed pull request #11 is carried here.
- **Correction:** older entries, and the lock draft as merged in pull request #11, say the team decides; from 2 December, Kartik decides (section 2).
- **Not done:** the lock draft's own wording ("team decision") and `collaborator-prompt.md` ("come only from the team") still say the team; this file wins.
- **Checks run:** CI's last run on `main` (18:39 UTC): 1 failed, 273 passed, 4 skipped, 5 errors, all from the missing PyTorch. `pytest` not run (no code changed). The lock is not recorded.
- **Decisions:** Kartik: all decisions are his; the collaborator laptop does development only.
- **Files:** `progress.md` (branch `docs/collaborator-handover`, pull request #12).
- **Next step:** collaborator laptop: fix CI (section 5, work item 7), then work items 2 to 6. Kartik: section 9.

### 2 December 2026, late night · master laptop · Claude Code session · analysis lock draft and hand-over

- **Asked:** "Proceed ahead." (open pull request #10, then draft the analysis lock with its open choices marked); after #10 was merged, "Open a pr ... meanwhile update progress.md file that if collaborator continues the work then the part which can be done in other laptop can be continued."
- **Done:** `docs/analysis-lock.md` drafted from plan 6.6, 6.7 and 6.9, the explainer's ten rules, `config/settings.toml`, `reports/p5_tune.json`, the code and the method choices in this section. It holds the ten rules with their values, the 87 features and the set without balance, the models and the kept model, the screen, the measures, the four checks, the six verdicts, the judging rules, the held-out check, the live-list rules, and SHA-256 fingerprints of the code, settings, Tune report, seed list, seven data files and the nine model files the Test step loads. What the team must decide is marked OPEN. Section 5 now lists the work the collaborator laptop can continue.
- **Not done:** the draft is not the lock. Its SHA-256 is not in this file and it is not stamped, so the Test months stay shut (`lock_recorded()` is false).
- **Checks run:** a script compared the draft's 19 SHA-256 values and every number it quotes with `reports/p5_tune.json`, `data/MANIFEST.csv`, `config/settings.toml` and the feature code: all match. `pytest` not run (no code changed).
- **Found:** (1) `p5 test` loads the nine model files without checking their SHA-256; the draft adds a manual check. (2) The explainer page promises a repeat with half as many comparison wallets, which plan 6.5 does not list. (3) Plan 6.9's rehearsals would read days from 1 November before the lock, which plan 6.6 keeps untouched, and `bq.check_window` refuses such reads. (4) Plan 6.9 does not define the rank bands of sealed entries, and plan 6.5 does not name the three Learn start dates. All four are in section 9. (5) CI on `main` has failed since 2 December (17:42 UTC), because CI installs no PyTorch (section 5, item 7).
- **Quotas:** BigQuery 0. TronGrid 0.
- **Decisions:** none by the team on method. Kartik merged pull request #10.
- **Files:** `docs/analysis-lock.md` (new), `progress.md` (branch `p5/lock-draft`, pull request #11).
- **Next step:** the team settles the OPEN items; then the lock on the master laptop (⛔). Collaborator laptop: section 5, "Work the collaborator laptop can continue (2 December 2026)".

### 2 December 2026, late night · master laptop · Claude Code session · P5 Tune on the real features

- **Done:** `main` was merged into pull request #8 first (P2, P5, P10; both sides' records kept in `progress.md`); then Kartik merged #8 and #9. The features were rebuilt with P2's change (`frostline.features.build`, about 7 minutes; the observation counts are unchanged, all fourteen leakage checks pass), and P5's Tune step ran (`frostline.models.p5 tune`, 39 minutes).
- **Results (Tune months, aggregates only; `reports/p5_tune.json`):** tuned by AUPRC on the sample at 7 days before the vote: LightGBM 0.743 (AUROC 0.983), the network 0.729, logistic regression 0.684, the best single number (the largest transfer in 180 days) 0.490, the activity ranking 0.264, the checklist 0.179, random 0.038. The calendar replay of the Tune days (1,954,409 wallet-days, 1,202,926 scored) at the line for about 1,000 warnings a month (816 came out): LightGBM 12 right warnings and an estimated 1,826 wrong (6.5 right per 1,000), 11 of the 363 Tune votes caught and 6 early, median lead 7.6 days; the network 11 right, 6 caught; logistic regression 4 right, 2 caught; the single number 2 right; the checklist, activity and random none. Kept model: LightGBM on the set with balance (num_leaves 15), line 0.9585. Screen: usdt_7d.
- **Two findings for the team before the lock:** (1) at the true base rate, about 6.5 right warnings per 1,000 is far below check 3's yield of 1 in 25 (40 per 1,000), so check 3 may fail on Test; the fixed verdicts cover that ("real and better, but not useful at this scale"). The wrong counts are estimates with wide bands, since each sampled wallet stands for 600 (the replay's own caveat). (2) The screen that keeps at most 3,000 wallets a day keeps only 6 of the 52 replay warnings and 3 of the 15 right ones with the best screen number (usdt_7d; largest_7d keeps 3 and 1, the other two none), so the live lists would see a small part of what the model warns about. Keeping the cap (plan 6.9: TronGrid history for each screened wallet) or changing the screen is the team's decision before the lock (section 9).
- **Checks run:** `uv run pytest`: all passed. `frostline.manifest verify`: manifest OK.
- **Decisions:** Kartik merged pull requests #5 to #9. No method decision was taken.
- **Files:** `reports/p5_tune.json`, `progress.md`, `data/MANIFEST.csv` (128 files) (branch `p5/tune-run`).
- **Next step:** the team's decisions on the two findings and the open method choices; then the analysis lock.

### 2 December 2026, night · master laptop · Claude Code session · main pull approved and run

- **Done:** `main` fast-forwarded to 1a2b7b6 (P0, P3 and P4 from the collaborator laptop); `p2/benchmark`, `p5/models` and `p10/live-service` were fetched but not merged. Kartik set up his own BigQuery sandbox project, the Google Cloud CLI and his TronGrid key on the master laptop; the Google sign-in for application default credentials was completed in the session. The main pull ran, its quality checks passed, and `data/MANIFEST.csv` was rebuilt (89 files). Then P4 ran on the real pull, and `data/MANIFEST.csv` was rebuilt again (106 files). While P4 ran, the P12 sealing code was written on its own branch.
- **Bug found and fixed:** the first try of January 2024 was refused by BigQuery, without charge: "Query exceeded limit for bytes billed: 15002643957. 15003025408 or higher required." BigQuery bills whole MiB, and each month's cap was its exact dry-run size. `src/frostline/bq.py` now gives BigQuery the cap rounded up to the next MiB (`billing_cap`); the dry run is still checked against the exact limit. It adds under 1 MiB per query. Tests added in `tests/test_bq.py` (commit 53d2858).
- **Checks run:** `verify-hash`: 500 of 500, 0 bytes billed. `dry-run`: 665.1 GB over 34 months, under the approved 669.6 GB. January 2024 alone first: 15.0 GB billed, 67 seconds; its result table (111 MB) sits in a hidden temporary dataset that expires after 24 hours, so the sandbox's 10 GiB of storage is not at risk (about 3.8 GB for all 34 months even if counted). Then the other 33 months: 666.29 GB billed in total, 43.2 minutes, 2.9 GB of files, all through the Storage Read API. Every month processed exactly its own dry run; those dry runs, made just before each month ran, totalled 666.27 GB, 1.15 GB above the earlier pass. `frostline.pull.quality`, all eight pass: schema (34 months); months (34, logged once each, fixed seed list); window (0 transfers outside their month, 0 in the held-out period); row counts (September 2025 equals the P0 sizing query: 71,480,053 transfers and 11,885,074 wallets; the hash sample's z from −1.53 to 2.44); no duplicates; balances (836 of 979 destroys match, 99 below, 28 below with no rows, 0 above, 10 not pulled); TronGrid spot check (200 of 200 match; 200 calls); Zenodo gap (1,061 of 1,061 explained). `uv run pytest`: all passed. `frostline.manifest verify`: manifest OK.
- **P4 run:** `frostline.clean.transfers` in 168 seconds (21,925,096 non-zero transfers kept and 261,388 zero-value records apart, which adds up to the pull's 22,186,484); `frostline.kg transfers` in 71 seconds (3,036,486 facts); `frostline.features.build` in 400 seconds, all fourteen leakage checks pass. Two counts for the team's review of P4's method choices: in Learn, 3,795 of the 10,266 scored frozen moments have no Set B match (4,105 a full set, 2,366 some), and 908 of the 3,701 frozen wallets are not warnable. The features use `main`'s `features/columns.py`; `p2/benchmark` changes it (inflow and outflow totals leave the set without balance), so they are rebuilt after that branch merges.
- **P12 sealing (branch `p12/sealing`, from `main`):** `src/frostline/trial/`: an RFC 6962 tree (it reproduces the eight Certificate Transparency test roots) with audit paths and their check; one sealed list a day (a 32-byte salt per entry, leaves in hash order, a private list in `trial_store/` and a public `trial/YYYY-MM-DD/root.json` that names no wallet; a second list for a date, or a live list on any other date, is refused; rehearsals apart); OpenTimestamps stamping and upgrading through the library's calendar client (two of the client's four default calendars must answer; upgrades only from its default whitelist), usable for the analysis lock too; reveals only for frozen wallets, checkable with RFC 6962 alone. Sending a digest, sealing a live list and publishing a reveal each need `--approved`. 18 tests, no network; nothing was sealed or stamped. Not built yet: reading the Bitcoin block time from a block-header source, and the judging of hits (plan 6.9).
- **Decisions (Kartik):** the main pull is approved; it and the daily screens run on the master laptop under a new BigQuery sandbox project in his own Google account (section 2).
- **Not verified:** whether December's free 1 TiB is per project or per account. The Google Cloud CLI on the master laptop is 594.0.1 (22 November), which meets plan 8.3's 14-day rule only from 6 December; the pin to 594.0.0 did not take. It is used for sign-in only; the code never imports it.
- **Files:** `src/frostline/bq.py`, `tests/test_bq.py`, `progress.md`, `data/MANIFEST.csv` (branch `p3/main-pull-run`); `src/frostline/trial/` and `tests/test_trial.py` (branch `p12/sealing`).
- **Next step:** the team reviews and merges the open branches; the features are rebuilt after `p2` and `p5` merge; then P5 on the real features, before the analysis lock.

### 2 December 2026, night · collaborator laptop · Claude Code session · P10: the live service

- **Who and where:** Samuel Alex, with Claude Code, on the collaborator laptop, under "can do all of these" (section 2).
- **Done (branch `p10/live-service`):** the live service of plan 7.2 (`src/frostline/live/`):
  - Watchers (`watchers.py`): one call for every event of the Tether multisig (votes; a new proposal costs one more call, to read its target), one call per freeze event name on the USDT contract, and USDT transfers only while someone watches, about one page of 200 every six seconds. Votes and freezes are polled every 60 seconds, every 10 seconds while someone watches. Each poll asks only for confirmed events after the last one seen.
  - Quota guard (`quota.py`): the TronGrid client's pacing (at most one call a second) and at most 20,000 calls a day per key, counted per UTC day in `data/live/quota.json`, so a restart keeps the count. Past the cap, polling pauses and the health message says so.
  - Messages (`messages.py`): block, transfers, vote, freeze, release, destroy, trial_reveal and health. No message carries a score. Transfers are counts and amount bands per second, without addresses. A vote shows its target in short form (`T…9xQ2`); a full address appears only in freeze, release and destroy messages. `messages.check` tests a run of messages against these rules. A freeze message says "no lists yet" until P12's trial store exists.
  - Recorder and store (`store.py`): every message sent goes to a dated JSONL recording in `data/live/recordings/` and a DuckDB table (`data/live/live.duckdb`); neither is committed.
  - Recorded mode (`recorded.py`): replays a recording at normal or faster speed; it opens with a health message whose badge reads "Recorded on [date, time] UTC", and every replayed message carries the badge.
  - Service (`service.py`, `uv run python -m frostline.live serve|record|replay`): FastAPI with `/live/stream` (Server-Sent Events, sse-starlette) and `/live/health`. The browser reads only this stream; it never calls TronGrid and never holds a key.
  - `trongrid.py`: `events` can now read every event of a contract in one call and stop after a number of pages (backward compatible).
- **Checks run:** `uv run python -m pytest`: 263 passed (13 new, with TronGrid faked: the message rules, the quota guard and its day boundary, each watcher, the loop and its error handling, the recorder and store, recorded mode and its badge, the stream and the health endpoint). `ruff check` and `ruff format --check`: clean. A two-minute recording against TronGrid: 85 calls, 139 messages (68 per-second transfer batches covering 7,780 transfers, 62 blocks, 9 health), and `messages.check` found no problems. A one-hour sample recording for the dashboard was started the same day.
- **Quotas:** TronGrid: 85 calls for the two-minute test, then the one-hour recording (about 2,000 calls by the plan's estimate for watched mode). BigQuery 0.
- **Not verified:** the 24-hour run of P10's "done when". Live volume was about 1,950 transfers a minute in the test (the plan measured about 1,700 in November).
- **Decisions:** Claude, within plan 7.2: transfers every six seconds (about one page of 200 at today's volume, up to five pages when behind); on start, the watchers look back two minutes; the four amount bands (under 10, 10 to 1,000, 1,000 to 100,000, 100,000 USDT and over).
- **Files:** `src/frostline/live/` (new); `src/frostline/trongrid.py`; `tests/test_live.py` (new); `progress.md`.
- **Next step:** the team starts P10's 24-hour run where it chooses (`uv run python -m frostline.live serve`, or `record --minutes 1440`). Here: P11, the dashboard, on the sample recording.

### 2 December 2026, late night · collaborator laptop · Claude Code session · P5: models, the warning line and the four checks

- **Who and where:** Samuel Alex, with Claude Code, on the collaborator laptop. Asked: "can do all of these" (P5's code, then P10, P11 and P6 to P8, built here and tested on made-up data). Kartik said he would finish the sandbox part on 2 December (relayed).
- **Done (branch `p5/models`):** P5's code, tested on made-up data only. Nothing here reads Test features or scores a Test month before the lock.
  - Model tables (`frostline.models.data`): P4's scored observations, read only through P4's gated reader; learning weights (a batch capped at 25 wallets, plan 2.7), weights for the network's real mix (a Set A row stands for its sampling weight) and bootstrap units (freeze batches).
  - Models and baselines (`frostline.models.zoo`, plan 3.3): random and activity-only floors, the best single number chosen on Learn, a red-flag checklist, logistic regression, LightGBM (with its own feature contributions) and a small network (PyTorch, five seeds averaged). GraphSAGE runs on Colab and is not built here.
  - Measures (`frostline.evaluate.metrics`, plan 6.2): AUROC weighted to the real mix, AUPRC on the sample, recall at 0.01%, 0.1% and 1% false alarms, calibration on the sample, net benefit.
  - The calendar replay (`frostline.evaluate.replay`; RQ2, 6.7, 6.9): every day at 00:00 UTC, every active registry wallet (weight 1) and the split's part of the hash sample (weight 600) are scored; set-aside wallets are counted; a wallet is listed again only after 30 days; the line gives at most 1,000 warnings a month network-wide; warnings and votes are judged by the rules agreed on 25 November.
  - Before the lock, `uv run python -m frostline.models.p5 tune`: fits every model on Learn, tunes the candidates on Tune, measures every model at each moment, replays the Tune days, keeps the candidate with the most right warnings, sets its line, designs the screen (at most 3,000 wallets a day), and writes `reports/p5_tune.json` (aggregates only), the fitted models with their SHA-256 under `data/final/models/`, and every fit in a local MLflow store (`data/mlflow`).
  - After the lock only, `uv run python -m frostline.models.p5 test`: the four checks (`frostline.evaluate.checks`), the verdict from the fixed table of 6.7, RQ1's standardised differences against Set B with false-discovery control (`frostline.evaluate.rq1`) and RQ2's lead-time tables; and `uv run python -m frostline.evaluate.waterfall`, waterfall steps 3 to 7. Both refuse until the lock's SHA-256 is in this file.
  - Dagster: `p5_tune`, `p5_test` and `waterfall_steps`.
- **Method choices the plan does not fix (Claude; the team keeps or changes each before the analysis lock):**
  1. One model pooled over the eight moments; "full" as the main version, with "clean" and the set without balance features as variants of check 4. Daily scoring knows no moment, so the replay uses the early form (seven days or more) of the set without balance features.
  2. Training as case-control: frozen rows weigh min(1, 25 / batch size), each Set A row 1.
  3. Settings tuned on Tune by AUPRC on the sample at seven days, over small grids (`zoo.GRID`).
  4. The replay judges only warnings whose 30 days end inside the split, and votes whose 30 days before lie inside it, so no vote from a later split decides anything. The kept model has the most right warnings; ties go to Tune AUPRC.
  5. The screen ranks each day's active wallets by one of four 7-day numbers (transfers, USDT moved, counterparties, largest transfer) and keeps the top 3,000 network-wide; the number kept is the one that loses the fewest right warnings.
  6. Check 1's shuffle moves the label within each matched set, the same way for every set of one batch. Check 2 compares every method at the kept model's own monthly workload on Test. Check 4's "largest batches" are those over 25 wallets.
  7. The checklist's rules follow the plan's mapping to FATF Annex A (3.1), with thresholds at the 90th or 10th percentile of Learn comparison rows and pass-through "near one" as 0.9 to 1.1. They have not been checked against the Annex A text (section 9).
  8. The network: two hidden layers (64 and 32), dropout 0.1, Adam, 15 passes over the rows or at least 1,500 steps, five seeds averaged.
  9. Waterfall steps 3 to 7 re-score the Zenodo split, whose test rows fall in our Test months, from our own pull, so they wait for the lock (unlike P2's steps 1 and 2).
- **Findings:** about 1,000 warnings a month network-wide is about one active wallet in 12,000, so one part of the hash sample gives only one or two warned comparison wallets a month, each standing for 600. Wrong-warning counts and the line are therefore rough, and the bootstrap bands will be wide. MLflow's import prints a hint addressed to AI agents (library output; nothing was done with it).
- **Checks run:** `uv run python -m pytest`: 250 passed (33 new: the models, the measures, the replay, the checks and the verdict table, RQ1, the waterfall's features, and P5 end to end on the made-up world, with the Test step refused before a lock and run after a made-up one). `ruff check` and `ruff format --check`: clean.
- **Quotas:** BigQuery 0. TronGrid 0. No downloads.
- **Not verified:** P5 has not run on real data, so its run time and every number are unknown.
- **Decisions:** Samuel Alex: build P5's code, then P10, P11 and P6 to P8 here. Claude: the method choices above.
- **Files:** `src/frostline/models/` (new: `data.py`, `zoo.py`, `p5.py`); `src/frostline/evaluate/` (new: `metrics.py`, `replay.py`, `checks.py`, `rq1.py`, `waterfall.py`); `pipelines/definitions.py`; `tests/test_models.py`, `tests/test_evaluate.py` and `tests/test_p5.py` (new); `tests/test_pipelines.py`; `progress.md`.
- **Blockers:** ⛔ the main pull's approval (Kartik), then P4 on real data, before P5 can run.
- **Next step:** after P4 on real data, `uv run python -m frostline.models.p5 tune`; the group writes `docs/analysis-lock.md` from `reports/p5_tune.json` and records its SHA-256 here (⛔ 6.6); then `p5 test` and the waterfall. Here: P10.

### 2 December 2026, late night · collaborator laptop · Claude Code session · P4 follow-up: totals out of the set without balance-type features

- **Who and where:** Samuel Alex, with Claude Code, on the collaborator laptop, after P2.
- **Asked:** P2 showed that the features which rebuild the balance carry signal in the Zenodo table, and that P4's set without balance-type features still kept the inflow and outflow totals, which give net flow together. To "Should P4's set without balance-type features also drop the inflow and outflow totals?", the answer was "Yes, drop them" (section 2).
- **Done (on branch `p2/benchmark`, pull request #5):** `in_usdt` and `out_usdt` of every window are marked as totals that rebuild net flow, and `feature_columns(False, ...)` leaves them out with the balance-type features. That set now drops 16 of the 87 features near S (moments under seven days) and 13 at seven days or more, where windowed pass-through stays; without the totals, pass-through cannot give net flow either. L13 now also fails if that set keeps both totals of a window, or either total with the same window's pass-through.
- **Checks run:** `uv run python -m pytest`: 217 passed (one new: L13 fails when the totals come back into that set). `ruff check` and `ruff format --check`: clean.
- **Quotas:** none used.
- **Files:** `src/frostline/features/columns.py`, `src/frostline/features/leakage.py`, `tests/test_features.py`, `tests/test_leakage.py`, `progress.md`.
- **Next step:** as in the entry below.

### 2 December 2026, late night · collaborator laptop · Claude Code session · P2: the Zenodo benchmark

- **Who and where:** Samuel Alex (signed-in GitHub account), with Claude Code, on the collaborator laptop. Asked: "start P2 benchmark". During the session: "kartik told me its merged" (checked on GitHub: pull request #4 is merged into `main`, and its CI passed).
- **Done (branch `p2/benchmark`):** steps 1 and 2 of the AUC waterfall (plan 6.1) on the Zenodo 24031003 download (CC BY 4.0): `uv run python -m frostline.evaluate.benchmark`, also the Dagster asset `zenodo_benchmark` with a warning check, `zenodo_auc_reproduced`. It writes `reports/p2_benchmark.json`, with counts and metrics only.
  - The files are used only once their MD5 matches the published value in `data/raw/checksums.md5`. The authors' notebook was read as data, never run.
  - Step 1 rebuilds the authors' model and split from their notebook: scikit-learn's `HistGradientBoostingClassifier(max_iter=300, learning_rate=0.08, max_depth=6, random_state=42)`, trained on the 7,878 wallets with a reference time before 1 January 2026 and tested on the other 8,583 (3,454 frozen, 5,129 of the authors' "normals").
  - Step 2 also removes `in_value`, `out_value` and `passthrough`: the balance is in minus out, and passthrough gives it with either of them, or with `mean_tx` times `n_tx`, which is in plus out.
  - Uncertainty (`frostline.evaluate.bootstrap`, plan 6.4): 1,000 resamples over freeze batches, paired for the change. All 3,454 frozen test wallets fall in 699 registry batches; each normal is a unit of its own (5,828 units).
- **Results (scikit-learn 1.9.1, 95% intervals in brackets):**
  - Every AUC the summary reports is rebuilt to three decimals: all 21 features 0.9687 (claimed 0.969); "behavioral", the headline, 0.9653 [0.9574 to 0.9732] (claimed 0.965); without later-released wallets 0.9683 (claimed 0.968); logistic regression 0.8503 (claimed 0.85).
  - F1 at 0.5 is 0.8864, against 0.881 claimed.
  - Step 2: AUROC 0.9481 [0.9388 to 0.9575], AUPRC 0.9219. The change from step 1 is −0.0172 in AUROC [−0.0220 to −0.0128] and −0.0282 in AUPRC [−0.0353 to −0.0220].
- **The difference explained, as far as the files allow:**
  - The authors' saved scores (`recoverable_analysis.parquet`, 3,298 frozen test wallets) give exactly the counts their notebook prints: 3,072, 2,950, 2,813 and 2,381 at or above 0.3, 0.5, 0.7 and 0.9.
  - The rebuilt model's scores for the same wallets are close but not identical: Spearman 0.970, median difference 0.0055, largest 0.53; 2,961 at or above 0.5. The input rows agree (balance and freeze time match for all 3,298), and refits here give the same scores every time. The notebook does not record its scikit-learn version, so the cause is not confirmed.
  - The F1 value was typed by hand into the summary (notebook cell 32), and the cells that would print it have no saved output. A measure at a fixed threshold moves more than AUC when single scores move. The rebuilt recall at 0.5 is 88.5%, which matches the 88% the notebook prints (cell 39).
- **Checks run:** `uv run python -m pytest`: 216 passed (13 new). They cover the bootstrap and the benchmark on made-up files shaped like the download; one test reads the real download, where it is present, and must give 0.965. `ruff check`, `ruff format --check` and pre-commit (six hooks): clean. The benchmark takes about 22 s.
- **Quotas:** BigQuery 0. TronGrid 0. No downloads.
- **Not verified:** the authors' scikit-learn version, and so why single scores differ.
- **Decisions:** Samuel Alex: P2 started. Claude, method choices within the plan: step 2 removes all three of `in_value`, `out_value` and `passthrough`; the bootstrap takes frozen wallets' batches from the registry and makes each normal its own unit; an AUC counts as rebuilt when it agrees to three decimals, the precision of the summary. The results use the authors' own 2026 test rows, as plan 9.2 schedules for P2 before the lock; none of FrostLine's features, models or splits is used.
- **Files:** `src/frostline/evaluate/` (new: `benchmark.py`, `bootstrap.py`); `reports/p2_benchmark.json` (new); `pipelines/definitions.py`; `tests/test_benchmark.py` (new); `tests/test_pipelines.py`; `progress.md`.
- **Open question for the team:** P4's feature set without balance-type features keeps inflow and outflow totals that rebuild net flow (section 9). Decided later the same night: the totals are left out (section 2, and the entry above).
- **Blockers:** ⛔ the main pull's approval (Kartik).
- **Next step:** the team reviews the P2 pull request. Waterfall steps 3 to 7 need the main pull (plan 6.1) and come with P5. Here, P10 and P11 can go ahead; owners are still to be assigned.

### 2 December 2026, late night · collaborator laptop · Claude Code session · P4: cleaning, comparison sets, features and leakage checks

- **Who and where:** Samuel Alex (signed-in GitHub account), with Claude Code, on the collaborator laptop. Asked: "Yes, start P4". Later in the session: "pull request has been merged pls check" (checked on GitHub: #2 and #3 are in `main`, and its CI passed), and "Kartik will run the sandbox part so it stays in a single laptop, we will continue ahead with the other parts that can be built independently here without any requirement of masters laptop or sandbox."
- **Done (branch `p4/features-controls`):** P4's code, tested on made-up data only. It runs on the pull's monthly files once the plan 2.8 checks pass.
  - Cleaning, `uv run python -m frostline.clean.transfers` (plan 2.4, L10): every address converted to `T…` on load and the pull's helper columns dropped; rows from 1 November 2026, before 2024, twice or with an empty key are refused; zero-value records kept apart and counted. Each small inflow (10 USDT or less) carries the moment it stops counting as planted (its sender sent more than 10, or the wallet paid the sender) and the moment its sender became a lookalike; both are only ever compared with t. Line repeats at 1 and 100 USDT: `clean.line_micro`.
  - Transfer facts, `uv run python -m frostline.kg transfers` (plan 3.7): daily totals of the transfers that touch a registry wallet ("paid", and "paid_by_stranger" for planted ones), each known from the day's last transfer, and "looks_like" facts. One as-of rule, `kg.known_at`, serves the per-node filter and the features.
  - Moments and comparison sets (`frostline.controls.sets`; plan 2.5 to 2.7): eight moments per later-frozen wallet of Learn, Tune and Test; Set A by risk-set sampling from the hash sample; Set B from Set A; statuses (output guard, very busy, not enough history, scored) and the "not warnable" flag, counted openly.
  - Features (`frostline.features.columns` and `frostline.features.build`, `uv run python -m frostline.features.build`; plan 3.1, 3.2): 87 features in 8 groups, over 7, 30, 90 and 180 days before t, in the Full and Clean versions. Each feature records who can write it (owner, stranger or mixed) for P7's Owner-only version, and whether it is balance-type (net flow, 180-day pass-through) or windowed pass-through, so every model exists with and without them (L13). Windows near 1 January 2024 are cut to the data and marked `left_cut`. Planted and lookalike counts go to a separate diagnostics table, never into the features.
  - Leakage checks (`frostline.features.leakage`), each a blocking Dagster asset check on `features`; the report holds counts only:
    - L1: frozen moments no later than S minus 1 hour; no observation uses a transfer at or after t; 200 observations recounted straight from the transfer table.
    - L2: no moment at or after the freeze, and no transfer used from it on.
    - L3: Set A only from the hash sample and its split's part, never the case's own wallet, with a real transfer in the 30 days before t, weighted; 5 cases drawn again from data cut at t must match.
    - L4: no comparison row at or after its wallet's first vote, executed or not, or its freeze.
    - L5 and L8: the frozen-neighbour and shared-funder shares of 200 observations recomputed through the evidence graph's per-node as-of filter.
    - L6: no feature named for releases, destructions, votes, freezes, splits or batches.
    - L7: undated facts never pass the as-of filter, and the features' graph inputs are the same with every undated, list and label fact removed.
    - L9 (P4's part): 20 observations computed again one at a time give the same values, so nothing is scaled across observations; no Test moment before Learn ends. Fitting on Learn and tuning on Tune are P5's.
    - L10: one address format with valid checksums; only the cleaned columns.
    - L11: no batch, comparison wallet or Set B pair in two splits.
    - L12: no voted-only wallet in Set A at or after its vote.
    - L13: every moment's feature list exists with and without balance-type features.
    - L14: nothing from 1 November 2026 on; Test only as a total in `p4_summary.json`; Test features are read through `build.read_features`, which refuses until the analysis lock's SHA-256 is written in this file.
  - Dagster: new assets `cleaned_transfers`, `transfer_facts` and `features`.
- **Method choices the plan does not fix (Claude; the team keeps or changes each before the analysis lock):**
  1. One split per comparison wallet (2.7): the hash sample is cut into three fixed parts by bytes 4 to 7 of the same SHA-256, one part for each of Learn, Tune and Test. It uses nothing after t, unlike dropping wallets once used.
  2. Set A's draw: each wallet has a fixed place on a ring (bytes 8 to 15); the draw starts at a hash of the frozen wallet and the moment and takes the first 20 members of the pool at t. Weight: 200 × 3 × pool size ÷ wallets drawn, so a moment's weights add up to the estimated number of active wallets.
  3. Set B: from Set A rows of the same split, matched on days since the last real transfer (under 1, 1 to 7, 7 or more), real transfers in the 180 days before t (under 10, 10 to 99, 100 to 999, 1,000 or more), USDT moved in those 180 days (under 100, under 10,000, under 1,000,000, more) and the first-seen month; nearest in time first, at most 7 days apart, each row used once.
  4. "Real" (non-zero and not planted at t) in every count: the pool, the statuses, Set B's bands, the first-seen month and the warnable flag. "So far" (2.5) is from the data start, 1 January 2024.
  5. A status "output_guard" for observations whose 180 days before t overlap a wallet-month the pull returned as a summary only.
  6. "Not warnable" (2.7): a later-frozen wallet with no real transfer in the data before S minus 1 hour.
  7. Planted transfers (2.4): "never sent more than 10" means no single transfer over 10 USDT, judged on what the pull shows (seed and sample wallets in full; other wallets only where they touch one). A real counterparty, for lookalikes, is one the wallet paid or one that paid it more than 10 USDT.
  8. A shared funder (3.1) is a sender known by t to have paid a wallet whose freeze was public by t.
  9. Transfer facts cover only transfers that touch a registry wallet; a daily total is known from its last transfer.
- **Checks run:** `uv run python -m pytest`: 203 passed (70 new, on made-up data only; about 50 s). The made-up world (`tests/p4world.py`) has planted and lookalike transfers, zero-value records, transfers after S minus 1 hour and after a freeze, a wallet voted on later, a voted-only wallet, a wallet frozen without a vote, frozen wallets in the hash sample, a guarded month, a very busy wallet, a thin one and left-edge moments. All 14 checks pass on it, and each fails when its leak is put in. Hand-computed values for one wallet match every feature group. `ruff check`, `ruff format --check` and pre-commit (six hooks): clean.
- **Quotas:** BigQuery 0. TronGrid 0.
- **Not verified:** P4 has not run on real data (the pull has not run), so its run time and the real counts are unknown. Polars 2.1 warns that `is_in` with a Series is deprecated; P4 passes lists or imploded Series instead.
- **Decisions:** Samuel Alex: P4 started; work here continues on the parts that need neither the master laptop nor the sandbox (section 2). Claude: the method choices above.
- **Files:** `src/frostline/clean/`, `src/frostline/controls/` and `src/frostline/features/` (new); `src/frostline/kg.py`; `pipelines/definitions.py`; `tests/p4world.py`, `tests/conftest.py`, `tests/test_clean.py`, `tests/test_controls.py`, `tests/test_features.py` and `tests/test_leakage.py` (new); `tests/test_pipelines.py`; `progress.md`.
- **Blockers:** ⛔ the main pull's approval (Kartik), and the Google Cloud project it runs under (section 9).
- **Next step:** the team reviews the P4 pull request and the choices above. After the pull and its quality checks: `uv run python -m frostline.clean.transfers`, `uv run python -m frostline.kg transfers` and `uv run python -m frostline.features.build` (it writes `data/interim/features/` and runs L1 to L14; every check must pass), or the same from Dagster. Here, P2, P10 and P11 can go ahead; owners are still to be assigned.

### 2 December 2026, night · collaborator laptop · Claude Code session · P3: the plan 2.8 quality checks

- **Who and where:** Samuel Alex (signed-in GitHub account), with Claude Code, on the collaborator laptop. Asked: "yes continue with the plan get the job done" (write the plan 2.8 checks while the pull waits), and that the main pull use his Google Cloud project ("put it into my google cloud project").
- **Done:** `src/frostline/pull/quality.py` (`uv run python -m frostline.pull.quality`) runs the plan 2.8 checks on the pulled months and writes `data/interim/bigquery/p3_quality.json`, with counts only (no address, no transaction). In Dagster, a new `main_pull` asset reads the monthly files (it never queries BigQuery) and each check below is a blocking asset check on it:
  - `schema`: a Pandera schema for each part of a month file: address and hash formats, counts not negative, every column of another part empty, guard summaries over 5,000 transfers, summary sums that add up.
  - `months`: all 34 months there, each logged by the run with the seed list fixed on 26 November and the same rows; the seed file on disk is that list.
  - `window`: no transfer outside its month and none from 1 November 2026. For the features, "no transfer after t" is leakage check L1 (P4).
  - `row_counts`: transfer rows equal the month's kept transfers and guard rows its guarded wallets; the hash sample within 5 standard deviations of 1 in 200; September 2025 equal to the sizing query (71,480,053 transfers, 80,723 zero-value, 0 unreadable, 11,885,074 wallets).
  - `duplicates`: no transfer (transaction and log index) twice, and no wallet twice in a month's summaries.
  - `balances`: each destroy dated inside the pull (979 events, 964 wallets) against the balance rebuilt from 1 January 2024. It fails on any rebuilt balance above the destroyed amount, which complete data cannot give, and on any mismatch after an earlier destroy inside the pull, where the balance restarts at zero. A balance below the amount is consistent with money held before 2024 and is counted; the share that match is reported beside Bitquery's "over 99%" for full histories. A guard month covering part of the span, or a transfer in the destroy's own second, leaves a destroy unjudged and counted.
  - `trongrid_spot`: 200 transfers, the smallest transaction hashes of each month (5 or 6 a month, so no random seed), looked up on TronGrid; from, to, value and time must all agree.
  - `zenodo_gap`: the 1,061 wallets must be found again (reproduced here: first frozen from 1 January 2024 to 14 October 2026 and absent from the Zenodo table; 718 in the 779-wallet batch), and all must be in the seed list. Each is classed by what the pull shows before its freeze: no transfer, zero-value only, real transfers, or over the guard. Those with real transfers are counted as unexplained in a separate warning check, which does not stop the line: it describes the benchmark table, not the pull.
- **Findings:**
  - TronGrid's `/v1/transactions/{id}/events` gives each USDT `Transfer` with from and to as lowercase `0x` hex, the value as a decimal string and the block time in milliseconds, as the contract's event list does.
  - The two destroy transactions checked carry only `DestroyedBlackFunds` on the USDT contract, so a rebuilt balance needs no transfer left out.
  - 10 of the 979 destroys are of one wallet, blacklisted on 26 June 2020 (the first `AddedBlackList` in the registry) and destroyed 10 times since 2024. It has no row in the registry's wallet table, so it is not in the seed list; those destroys count as not pulled.
- **Checks run:** `uv run python -m pytest`: 133 passed (33 new). `ruff check` and `ruff format --check`: clean. Timing on a made-up month of 1,000,000 transfer rows: about 3 s for the checks on one month, so about 2 minutes for 34, plus about 4 minutes of TronGrid calls.
- **Quotas:** BigQuery 0. TronGrid 5 calls, to check the formats above.
- **Not verified:** the checks have run only on made-up data; their first real run follows the pull. Google's sandbox page does not say whether the free 1 TiB a month is per project or per account.
- **Decisions:** none by the team. Samuel Alex asked that the main pull use his Google Cloud project; where it runs stays Kartik's decision (section 9), and `collaborator-setup.md` keeps the main pull on the master laptop. Claude, method choices within plan 2.8: the pass rules above, and the spot sample as the smallest transaction hashes of each month.
- **Files:** `src/frostline/pull/quality.py` and `tests/test_pull_quality.py` (new); `src/frostline/trongrid.py` (`transaction_events`); `pipelines/definitions.py` (`main_pull` and its checks); `tests/test_pipelines.py`; `progress.md`.
- **Blockers:** ⛔ as before: the main pull's approval, and where it runs and under whose Google Cloud project (section 9).
- **Next step:** Kartik decides both. For the pull in Samuel Alex's project from the master laptop: Samuel adds Kartik's Google account to that project with the three roles in section 9; Kartik puts the project in his `.env` (`GOOGLE_CLOUD_PROJECT`), signs in as in `collaborator-setup.md` section 4, runs the dry run (its report, `data/interim/bigquery/p3_dry_run.json`, must show `"seed_list_is_the_fixed_one": true`) and then the gated run. Then `uv run python -m frostline.pull.quality`, which must pass before P4.

### 2 December 2026, evening · collaborator laptop · Claude Code session · P3: the main pull's query and dry run

- **Who and where:** Samuel Alex (signed-in GitHub account), with Claude Code, on the collaborator laptop, in the sandbox project set up earlier the same day. Asked: write the main pull's query and show its dry-run size.
- **Done:** `src/frostline/pull/transfers.py`, with `verify-hash`, `dry-run` and a gated `run`.
  - One query per month (34: January 2024 to October 2026) reads the USDT `Transfer` events of `decoded_events` once and returns four parts: (a) every transfer of a seed or hash-sample wallet; (b) a summary for each such wallet-month over the 5,000-transfer output guard; (c) monthly summaries for the direct recipients of frozen wallets' non-zero outflow (totals in and out, inflow from frozen wallets, largest recipient of its outflow), for RQ3 and RQ5; (d) month totals for the plan 2.8 checks.
  - The hash rule runs in BigQuery on the `T…` text: a JavaScript function builds the base58check text from the `0x` form. `verify-hash`: 500 of 500 made-up addresses give the same `T…` text and bucket as `frostline.tron` (0 bytes).
  - `run` refuses unless the approved bytes are typed (`--approved-bytes`), the dry runs fit them, and the seed file's SHA-256 is the one fixed on 26 November (now in `config/settings.toml`, `[pull] seed_sha256`). This laptop's development seed list (19,454 wallets) does not match, so the official pull cannot run here by mistake. Each month goes to `data/raw/bigquery/pull/YYYY-MM.parquet` (addresses in BigQuery's `0x` form, converted on load), logged in `pulls.jsonl`; months already pulled are skipped.
- **Findings:** BigQuery bills each column once per query, however often the query refers to it (dry runs: 324.5 MB with one reference that skipped `args`, 714.2 MB with two or three references reading it). The `removed` flag was false on all 2,832,128 decoded events of 15 September 2025, so the pull does not read it.
- **Dry run (not charged):** 669.6 GB in 34 monthly queries (2024: 223.5; 2025: 241.3; 2026 to October: 204.8 GB); largest month August 2024, 24.8 GB. That is about 61% of December's 1 TiB; with the P0 checks (15.7 GB), the held-out pull (~21 GB) and the live lists (~55 GB), about 69%. Bytes depend only on the columns and months read, so the figure holds for the fixed seed list. One full pass fits in December; a second would not.
- **Checks run:** `uv run python -m pytest`: 100 passed (13 new). `ruff check` and `ruff format --check`: clean.
- **Quotas:** BigQuery 0.03 GB billed (the `removed` probe) and 40 dry runs, not charged. TronGrid: 0 calls.
- **Not verified:** whether the pull's results (anonymous result tables) count toward the sandbox's 10 GiB lifetime storage; check after the first month runs. Download time: this laptop's connection gave about 0.15 MB/s today, so the pull's downloads would take many hours here.
- **Decisions:** none by the team in this session. Claude, method choices within plan 2.3: monthly queries (the output guard is per wallet-month, and a failed month costs about 20 GB, not the whole pull); the seed and frozen lists are passed as query parameters and joined, not scanned per row.
- **Files:** `src/frostline/pull/transfers.py` and `tests/test_pull_transfers.py` (new); `config/settings.toml`; `progress.md`.
- **Blockers:** ⛔ the main pull's approval, and where it runs and under whose Google Cloud project (section 9).
- **Next step:** Kartik decides both. Then, on the chosen laptop, with the fixed seed list and registry: `uv run python -m frostline.pull.transfers dry-run` to confirm, then `run --approved-bytes <approved total>`. Meanwhile the plan 2.8 quality checks can be written: row counts against the sizing query (September 2025: 71,480,053 transfers and 11,885,074 wallets), duplicates, no transfer outside its month, the 200-row TronGrid spot check, balances against destroyed amounts, and the 1,061 wallets the Zenodo table lacks.

### 2 December 2026, later · collaborator laptop · Claude Code session · P0: BigQuery sandbox and checks

- **Who and where:** Samuel Alex (signed-in GitHub account), with Claude Code, on the collaborator laptop. Kartik approved the sandbox and the P0 checks there ("Yes yes") and merged pull request #1.
- **Done:**
  - Google Cloud CLI 594.0.0 (17 Nov 2026; 594.0.1 was under 14 days old) installed for the Windows user, usage reporting off; plan 8.1 has its row. A Google Cloud project with the BigQuery sandbox (no billing) was created in the console and signed in with application default credentials. Its ID is only in `.env`.
  - `src/frostline/bq.py`: every query is dry-run first, refused above the per-query cap in `.env` (25 GB), run with `maximum_bytes_billed`, and logged locally (`data/raw/bigquery/queries.jsonl`: bytes and a hash of the SQL). `check_window` refuses any read from 1 November 2026 onward before the lock; only a timestamps-only read (the delay check) may look at recent days.
  - `src/frostline/pull/p0.py`: `metadata`, `delay` and `sizing` (`uv run python -m frostline.pull.p0 ...`). `tron.bigquery_form()` gives BigQuery's form of an address. `config/settings.toml` gains `[pull] output_guard_per_wallet_month = 5000` (plan 2.3).
- **Findings (BigQuery, 2 December 2026):**
  1. The dataset is a linked dataset; all five tables are views on another project's tables (`cw3-squid-data:tron_us`). BigQuery reports that source as not partitioned, although Google's schema page says every table is partitioned by month. Time filters on `decoded_events` are pruned all the same (dry runs agreed with billed bytes).
  2. Addresses are `0x` + 40 lowercase hex, never `T…` text. USDT is `0xa614f803b6fd780986a42c78ec9c7f77e6ded13c`; a transfer is `Transfer(address,address,uint256)` with `args` = [from, to, value as a decimal string]. The hash rule (plan 2.3) is defined on the `T…` text, so P3 must convert each address in SQL first.
  3. Tether's freeze, release and destroy events are not decoded (empty `event_signature`): 346 undecoded USDT events in September 2025, against 344 in the registry (316 freezes, 9 releases, 19 destructions). Labels stay with TronGrid, as planned.
  4. Freshness: the newest `decoded_events` row was at most 4.7 s old (risk 27). Google's note that the TRON listings stopped updating after 31 October 2026 does not apply to this dataset.
  5. Size: the dry-run sweep of `decoded_events` for January 2024 to October 2026, with the pull's six columns, is 668.7 GB (2024: 223.3; 2025: 240.9; 2026 to October: 204.5 GB). `logs` would be 1,026.8 GB. The plan's ~640 GB holds.
  6. September 2025, the last Learn month (no Test month was read): 71,480,053 USDT transfers (80,723 zero-value); 684.5 billion USDT in transfers, every hop counted; 11,885,074 active addresses, of which 10,365,620 sent a non-zero transfer. That fits the sponsored "10 million or more monthly active" figure (plan 6.7), though it counts addresses, not people. 1,019 wallets passed the output guard. A 1-in-200 sample gives about 59,400 wallets and 715,000 rows a month before the guard (497,000 after), so 24.3 million rows over 34 months if every month were alike (plan: about 23 million).
  7. Download route: the BigQuery Storage Read API works in the sandbox (9,608 rows in 2.7 s, from a stand-in sample by `FARM_FINGERPRINT`; only a hashed key was downloaded).
- **Checks run:** `uv run python -m pytest`: 87 passed (30 new: the query guard, the held-out window rule with a Hypothesis test, BigQuery's address form, the P0 checks). `ruff check` and `ruff format --check`: clean.
- **Quotas:** BigQuery 15.69 GB billed in 9 queries (the sizing query 14.73 GB), 87 dry runs not charged, none refused. TronGrid: 0 calls. Downloads: the Google Cloud CLI archive (105.8 MB).
- **Decisions:** Kartik: the sandbox and the P0 checks on this laptop. Claude, a method choice within the plan: the sizing month is September 2025, the last Learn month, so no Test month was read, and the month falls in the sponsored figure's period (second half of 2025).
- **Files:** `src/frostline/bq.py`, `src/frostline/pull/__init__.py` and `src/frostline/pull/p0.py` (new); `src/frostline/tron.py`; `config/settings.toml`; `tests/test_bq.py` and `tests/test_pull_p0.py` (new); `tests/test_tron.py`; `implementation-plan.md` (8.1 row); `progress.md`.
- **Blockers:** none for P3's query and dry run. Before the main pull: where it runs and under whose Google Cloud project (section 9).
- **Next step:** P3 on a new branch (`p3/main-pull`): build the seed and hash-sample query on `decoded_events`, with the `0x` → `T…` conversion for the hash rule, the output guard, and the monthly summaries for direct recipients of frozen wallets; dry-run it and show the size for approval. ⛔ The pull itself waits for that approval and for Kartik's decision on where it runs.

### 2 December 2026 · collaborator laptop · Claude Code session · P0: collaborator laptop set up

- **Who and where:** Samuel Alex (signed-in GitHub account), with Claude Code, on a collaborator laptop (Windows 11; not the master laptop). Commits from it use the account's GitHub noreply email, set for this repository only.
- **Done:** the laptop was set up with `collaborator-setup.md`, sections 1, 2, 3 and 5.
  - Environment: pnpm 10.30.3; Python 3.12.13 through uv 0.13.9, as on the master laptop. `uv sync --locked --all-extras` installs 219 packages on Windows, and the dry run then says "Would make no changes". `pnpm install --frozen-lockfile`: all 40 entries of `package.json` match. Node 26.13.0 is kept on this laptop (the master laptop and CI use Node 22); the dashboard's tests, lint and build pass with it.
  - Data: the files of section 5.2 were fetched with `curl` (19 files, 81.8 MB). The Mendeley zip has a direct public link, https://data.mendeley.com/public-api/zip/62dmsngtfb/download/3, so no file had to be downloaded by hand. `entities.ftm.json` stayed outside `data/` and was deleted after `frostline.nbctf` wrote 688 TRON addresses. The 11 Zenodo files match the records' published MD5 and the master copy; the Mendeley zip, both OFAC lists and the UAE paper match the master copy byte for byte.
  - P1 rebuilt from this laptop's data: `registry.pull` (318 calls with the key; events to 1 December 22:22 UTC: 9,518 freezes, 1,008 releases, 1,318 destructions, 12,168 submissions, 12,034 executions, 134 proposal transactions), then `registry.build`, `ofac_history` (38 snapshots; 348 of 352 OFAC wallets dated), `lists`, `seeds` and `kg` (21,654 nodes, 32,613 facts, 644 undated). List counts are the same as on the master laptop: OFAC 352, UK 49, EU 3, NBCTF 688 (590 active), 1,038 distinct; court labels 640. No batch crosses a split edge.
  - This laptop's seed list has 19,454 wallets, because the registry has grown since 26 November. It is for development only; the official seed list stays the master laptop's (section 8).
- **Checks run:** `registry.build`: "all audited numbers reproduced at the 24 November cut-off". `uv run python -m pytest`: 57 passed (the three P1 data tests now run on this laptop's data). `ruff check` and `ruff format --check`: clean. `pre-commit run --all-files`: all six hooks pass. Dashboard: `pnpm test` 4 passed; `pnpm lint` and `pnpm build` clean. `frostline.manifest verify`: 22 changed files, all in the groups the setup guide expects (the UK, EU and OpenSanctions lists, the TronGrid pull and every table built from them); no Zenodo or Mendeley file differs.
- **Finding: Windows Smart App Control.** It is on for this laptop and blocks some program files that have no reputation yet: uv's launchers for `pytest` and `pre-commit`, and NetworKit's compiled `graph` module (blocked on three tries). One NumPy module and one pre-commit hook were blocked on first load only and passed on the next run. Work-around on this laptop: start Python tools as `uv run python -m ...`, for example `python -m pytest`, `python -m pre_commit` and `python -m dagster dev -m pipelines.definitions`. NetworKit is optional (plan 3.4). Smart App Control was left on.
- **Decisions (Samuel Alex, this session):** the project folder was chosen in the session (a first clone elsewhere was moved there); Node 26 kept; Claude fetched the data files; commits use the GitHub noreply email. The BigQuery sandbox was not set up here: no request from Kartik is recorded.
- **Files:** `progress.md` only. Data, `.env` and the environments are git-ignored and stay on the laptop.
- **Blockers:** BigQuery sandbox (plan 13.2).
- **Next step:** Kartik decides where the BigQuery sandbox step runs (the master laptop, or this laptop under `collaborator-setup.md` section 4). Then the sizing query (about 19 GB) and the delay check, then P3's pull query and its dry run, shown for approval. P2, P10 and P11 can start in parallel; owners are still to be assigned.

### 30 November and 1 December 2026 · master laptop · Claude Code sessions · Submission 1 and hand-over

- **Done:** Submission 1 (project proposal) written in LaTeX, compiled and audited on the master laptop. The proposal folder (`submission-*/`) and the course rubric file stay local; `.gitignore` now excludes them. No pipeline code changed. P1 merged into `main` (fast-forward) so the collaborator's laptop starts from the current state. Later on 1 December the proposal was cut to the rubric's sections, and the explainer page was checked against the plan: it is out of date in 13 places, listed in section 5 so that nobody builds from it.
- **Checks run:** the proposal's registry figure was recomputed from the P1 tables and matches the audited numbers (split counts and batches; 1,508 freeze batches with median vote-to-freeze gaps of 68 minutes overall, 103 in 2024–25 and 23 in 2026; 78.3% of wallets in batches of five or more; 447 releases on 14 May 2026 within 25.7 minutes). `uv run python -m frostline.manifest verify`: manifest OK. The new `frostline.nbctf` rebuilt `nbctf_tron_addresses.csv` from the OpenSanctions file of 24 November byte for byte (same MD5 as the official copy, 688 addresses). All twelve download links in `collaborator-setup.md` answered on 1 December.
- **Decisions (Kartik):** team roles for Submission 1 (section 4); development continues on a collaborator's laptop, where the BigQuery sandbox may be completed; the master laptop is the official laptop for runs and steps; the collaborator downloads the data with the setup guide instead of receiving a copy.
- **Files:** `progress.md`, `.gitignore`, `collaborator-setup.md` (new), `src/frostline/nbctf.py` (new: extracts the NBCTF TRON addresses, which had been made by a one-off script on 24 November), `collaborator-prompt.md` (points to the guide).
- **Next step:** on the collaborator's laptop, the hand-over steps in section 5, then P0's remaining items and P3's dry run for approval; P2, P10 and P11 can run in parallel.

### 26 November 2026, night · master laptop · Claude Code session · P1

- **Done (P1, branch `p1/registry`):** TronGrid client with the quota guard; pull of every freeze, release, destroy, vote and execution event (316 calls, no key); registry linking each freeze to its vote through the shared transaction, with never-executed votes decoded from their call data; S as the earliest vote; batches and splits; OFAC listing dates from the mirror's history; UK, EU and NBCTF lists and court labels, reading no names; seed list with its fingerprint; evidence-graph base tables; Dagster assets with blocking checks.
- **Checks run:** every audited number reproduced at the 24 November cut-off (9,357 freezes, 9,317 wallets ever frozen, 9,328 freezes matched to votes, 1,508 batches, largest 779 on 12 Jul 2025, 18 wallets with an earlier unexecuted vote, the split counts, and the rest in `src/frostline/registry/expected.py`). `uv run pytest`: 56 passed. `ruff check` and `ruff format --check`: clean. Manifest: 51 files, verified. CI on `main`: passed.
- **Findings:** (1) the plan's split table is exact; the audit's 591/759 came from counting with executed votes only; (2) court labels are 640 wallets, not 638; (3) the Early Detection table writes frozen wallets as `T…` and normal ones as `0x…`, which alone gives the label away, so every address is converted on load. Plan version 2.3 records all three.
- **Files:** `src/frostline/` (`tron.py`, `trongrid.py`, `jsonl.py`, `registry/`, `lists.py`, `ofac_history.py`, `seeds.py`, `kg.py`), `pipelines/definitions.py`, 6 new test files, `implementation-plan.md`, `progress.md`, `data/MANIFEST.csv`.
- **Next step:** review and merge `p1/registry`; then the BigQuery sandbox and P3's dry run.

### 26 November 2026, late evening · master laptop · Claude Code session

- **Correction:** version 2.1 of the plan, this file and the memory notes had named owners for work packages and phases, and had said whose laptop the master laptop is. Nobody had asked for that. All of it was removed: owners now say "to be assigned", and the master laptop is described only as the laptop this repository was set up on. A rule against it was added to `collaborator-prompt.md`.
- **Repository:** recorded as public at https://github.com/KartikJoshi23/FrostLine (plan 13.1, row 26); version 2.1's "private until the lock" is withdrawn. This entry is part of the first commit pushed to it. Commits from the master laptop use the account's GitHub noreply email (set for this repository only), so no personal email address is published.
- **Files:** `implementation-plan.md` (version 2.2), `progress.md`, `collaborator-prompt.md`.
- **Next step:** the team writes the owners into sections 3 and 4; the master laptop gets a TronGrid key and the BigQuery sandbox.

### 26 November 2026, evening · master laptop · Claude Code session

- **Done:** moved the unrequested `proposal/` folder (10 files) and the plan v1 copy to the Recycle Bin; audited the plan and fixed seven errors (plan section 0); fitted the trial to 15 December (daily sealed lists from the lock, a held-out check, results "so far"); settled the open method decisions; wrote a day-by-day schedule and a run sheet for the day; started P0.
- **P0 files:** `pyproject.toml`, `uv.lock`, `.python-version`, `config/settings.toml`, `src/frostline/` (`config.py`, `manifest.py`, `safety.py`), `tests/` (4 files), `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `.gitignore`, `.gitattributes`, `.env.example`, `data/MANIFEST.csv`, `dashboard/` (Vite, React and TypeScript skeleton with its lock file).
- **Checks run:** `uv run pytest`: 32 passed. `uv run ruff check` and `ruff format --check`: clean. Dashboard: `pnpm test` 4 passed, `pnpm build` and `pnpm lint` clean. pre-commit on the staged files: all hooks passed. Manifest: verified.

### 26 November 2026, afternoon · master laptop · Claude Code planning session

- **Done:** tool audit (versions, licences, Windows support); the evidence-graph decision; the live service, live trial and dashboard design; the name FrostLine; plan version 2; `progress.md` and `collaborator-prompt.md`.
- **Checks run:** PyPI and npm metadata; TronGrid gives 200 events per page; TRON averaged 3.0 seconds per block over 1,000 blocks.

### 24 and 25 November 2026 · master laptop · earlier sessions

Phase 1 checks, Phase 2 direction, plan version 1, two audits and the explainer page. Details are in `audit-log.md` and in the plan's section 13 and appendices.

## 11. How to update this file

- Update it at the end of every session, before the last commit.
- Change the snapshot (1), the phase board (3), the quotas (7) and, when they change, the gates (2), the owners (4), the locks and lists (8) and the open decisions (9).
- Add one log entry at the top of section 10: date, laptop, what was done, files, checks or tests and their results, decisions with where they were made, blockers, and the exact next step.
- Owners and roles are written only as the team gives them.
- Never delete old entries. Correct a mistake with a new line that says what was wrong.
- Facts only, in short lines. Never write keys, salts, sealed-list contents or scores of never-frozen wallets here.
