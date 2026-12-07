# FrostLine data dictionary

Every table the pipeline reads or writes in `data/raw`, `data/interim` and `data/final`: what one row is, each column with its type and meaning, where it comes from, which step writes it and which steps read it, and how many rows it holds. Data never goes into git; this file holds no address. `tests/test_data_dictionary.py` checks it against the code, against tables built from made-up data, and against the files present on the laptop that runs it.

How to read a section:

- The heading is the file's path under `data/`. `{a,b}` stands for each name in the braces; `YYYY-MM` for each month.
- **Written by** and **Read by** name modules under `src/frostline/` without the `frostline.` prefix, with the plan's phase (P1 to P13).
- **Rows** come from `progress.md`, section 6 (the master laptop's copy) or, where marked, from `data/MANIFEST.csv` (the master laptop's manifest, with its date). Other laptops have their own copies, and the sources that change daily give them other counts.
- Types: Polars types for Parquet files, JSON types for JSON lines, and `text` for CSV files, which the code reads as text. `Datetime(us, UTC)` is a time in microseconds, UTC. Columns ending in `_micro` hold millionths of a USDT as integers; columns ending in `_usdt` hold USDT.
- A table headed **Column** lists every column of the file. A table headed **Column read** lists only the columns the code reads from a file that has others. The other columns of the sanctions lists hold names and are never loaded.
- Wallets are written as `T...` (TRON's base58 form) everywhere except the raw BigQuery files, which keep BigQuery's `0x` form; `clean.transfers` converts them on load.

## 1. `data/raw`: as downloaded or pulled

Files from outside sources are never edited. Their sources and licences are in `raw/SOURCES.md`, their MD5 values in `raw/checksums.md5` (both committed).

### `raw/trongrid/{AddedBlackList,RemovedBlackList,DestroyedBlackFunds,Submission,Execution}.jsonl`

One row: one confirmed contract event, exactly as TronGrid returned it. AddedBlackList (a freeze), RemovedBlackList (a release) and DestroyedBlackFunds (the destruction of a frozen wallet's USDT) are events of the USDT contract. Submission (a vote proposed in Tether's multisig wallet) and Execution (a proposal carried out) are events of that multisig wallet. Both contracts are in `config/settings.toml`, section `[contracts]`.

- **Written by** `registry.pull` (P1), and by each daily list's registry refresh (`trial.daily`). Append-only: a pull adds only the events not yet held, keyed by `transaction_id` and `event_index`.
- **Read by** `registry.build`; `registry.locked`, which rebuilds the registry of an earlier pull from the line counts in `pulls.jsonl`.
- **Source**: TronGrid's API (public TRON chain data); terms in `raw/SOURCES.md`.
- **Rows** (section 6): 11,728 freeze, release and destroy events, 12,052 Submission events and 11,918 Execution events, to 26 November 2026, 15:16 UTC.

| Column | Type | Meaning |
|---|---|---|
| `block_number` | integer | Block that holds the event |
| `block_timestamp` | integer | Block time, milliseconds since 1970-01-01 UTC |
| `caller_contract_address` | string | As TronGrid gives it; not read |
| `contract_address` | string | The contract that emitted the event; not read, since each file holds one event of one contract |
| `event_index` | integer | The event's place in its transaction; with `transaction_id`, the key of an event |
| `event_name` | string | The event's name, the same as the file's; not read |
| `result` | object | The event's arguments. Freeze and release: `_user`, the wallet in hex. Destroy: `_blackListedUser`, the wallet, and `_balance`, the micro-USDT destroyed. Submission and Execution: `transactionId`, the multisig proposal's number |
| `result_type` | object | Each argument's Solidity type; not read |
| `event` | string | The event's signature; not read |
| `transaction_id` | string | The transaction's hash. A freeze and the Execution that caused it share one transaction, which links each freeze to its vote |

### `raw/trongrid/proposal-transactions.jsonl`

One row: the transaction that submitted a multisig vote that was never executed, as TronGrid's `gettransactionbyid` returned it. Its call data names the function the vote would call and the wallet it targets.

- **Written by** `registry.pull` (`pull_unexecuted_proposals`, P1), append-only.
- **Read by** `registry.build` (`decode_submit`); `registry.locked`.

| Column | Type | Meaning |
|---|---|---|
| `raw_data` | object | The transaction as signed. `raw_data.contract[0].parameter.value.data` holds the call data of `submitTransaction`, read for the inner function and its target wallet |
| `signature` | array | Signatures; not read |
| `ret` | array | Execution result; not read |
| `raw_data_hex` | string | `raw_data`, hex-encoded; not read |
| `txID` | string | The transaction's hash: the `transaction_id` of its Submission event |

### `raw/trongrid/pulls.jsonl`

One row: one run of `registry.pull`.

- **Written by** `registry.pull` (`pull_all`). **Read by** `registry.locked`.

| Column | Type | Meaning |
|---|---|---|
| `started_utc` | string | When the pull began, ISO 8601 UTC |
| `finished_utc` | string | When it ended |
| `calls` | integer | TronGrid calls made |
| `with_key` | boolean | Whether a TronGrid API key was sent |
| `added` | object | Lines added to each file: the five event files, and `proposal_transactions` |

### `raw/ofac_mirror/sanctioned_addresses_{TRX,USDT}.txt`

Plain text from the OFAC mirror's `lists` branch, an address a line. **Read by** `lists`, which keeps every valid TRON address in the text after mapping Cyrillic letters that look Latin. **Rows used** (section 6): 352 wallets, 348 of them dated from the mirror's history.

### `raw/ofac_mirror/history.jsonl`

One row: one commit of one of the two list files in the mirror's git history, with every address the file held then.

- **Written by** `ofac_history` (P1) through GitHub's API, append-only.
- **Read by** `ofac_history.first_seen`, for `lists`: the earliest commit that holds an address dates its listing to about a day. Addresses already in a file's earliest commit stay undated.

| Column | Type | Meaning |
|---|---|---|
| `file` | string | `sanctioned_addresses_TRX.txt` or `sanctioned_addresses_USDT.txt` |
| `sha` | string | The commit's hash |
| `date` | string | The commit's date, ISO 8601 |
| `addresses` | array | Every valid TRON address in the file at that commit, sorted |

### `raw/uk_sanctions/UK-Sanctions-List.csv`

One row: one record of the UK Sanctions List. The header follows a title line. **Read by** `lists` (`uk_entries`). **Rows used** (section 6): 49 wallets.

| Column read | Type | Meaning |
|---|---|---|
| `Other Information` | text | Free text, searched for TRON addresses |
| `Date Designated` | text | Designation date, day/month/year |

### `raw/eu_sanctions/csvFullSanctionsList_1_1.csv`

Separated by semicolons. One row: one line of the EU's consolidated financial sanctions list (CSV 1.1). **Read by** `lists` (`eu_entries`). **Rows used** (section 6): 3 wallets.

| Column read | Type | Meaning |
|---|---|---|
| `Entity_DesignationDate` | text | Designation date |
| `Entity_Regulation_PublicationDate` | text | The regulation's publication date, used when there is no designation date |
| `NameAlias_Remark` | text | Remark, searched for TRON addresses |
| `Address_ContactInfo` | text | Contact details, searched for TRON addresses |
| `Address_Remark` | text | Remark, searched for TRON addresses |

### `raw/opensanctions_il_mod_crypto/nbctf_tron_addresses.csv`

One row: one TRON address on a seizure order of Israel's National Bureau for Counter Terror Financing (NBCTF).

- **Written by** `nbctf`, from OpenSanctions' `entities.ftm.json` for the dataset `il_mod_crypto`. That file holds names, so it is kept outside `data/` and deleted after the extraction.
- **Read by** `lists`. **Licence**: CC BY-NC 4.0 (non-commercial use only).
- **Rows** (section 6): 688, 590 of them still active.

| Column | Type | Meaning |
|---|---|---|
| `address` | text | The TRON address |
| `order_date` | text | Earliest date of the order, YYYY-MM-DD; empty if none |
| `active_target` | text | `True` while the address is still an active target |

### `raw/mendeley_62dmsngtfb_v3/unzipped/Judicially Grounded Virtual Asset Address Labels a/public_release_second_revision2/judicial_ground_truth_address_labels_public_v2.csv`

One row: one address labelled from Taiwanese court records (Mendeley dataset 62dmsngtfb, version 3, CC BY 4.0). **Read by** `lists` (`court_labels`). **Rows used** (section 6): 640 TRON wallets, 480 labelled `fraud platform` and 160 `pseudo broker`.

| Column read | Type | Meaning |
|---|---|---|
| `address` | text | The address; TRON addresses are kept |
| `ground_truth_role_label` | text | The role the court records give; only `fraud platform` and `pseudo broker` are kept |

### `raw/zenodo_24031003/model_data.parquet`

One row: one wallet of the Early Detection study (Zenodo record 24031003, CC BY 4.0): label 1 for the 7,212 wallets Tether froze, 0 for the 9,249 comparison wallets the authors chose. The feature columns are the authors', built from the wallet's USDT transfers since 2024 and defined in their notebook `Blockchain_Early_Detector.ipynb`.

- **Read by** `evaluate.benchmark` (P2: every column); `seeds` and `pull.quality` (`address` and `label`).
- **Rows** (manifest, 24 November): 16,461.

| Column | Type | Meaning |
|---|---|---|
| `address` | String | The wallet, in the authors' form; normalised to `T...` on load |
| `in_value` | Float64 | USDT received |
| `out_value` | Float64 | USDT sent |
| `balance_at_freeze` | Float64 | `in_value` minus `out_value` |
| `passthrough` | Float64 | `out_value` over `in_value` |
| `n_tx` | Int64 | Transfers |
| `n_in` | Int64 | Transfers received |
| `n_out` | Int64 | Transfers sent |
| `n_senders` | Int64 | Distinct senders |
| `n_receivers` | Int64 | Distinct receivers |
| `mean_tx` | Float64 | Mean transfer, USDT |
| `median_tx` | Float64 | Median transfer, USDT |
| `max_tx` | Float64 | Largest transfer, USDT |
| `std_tx` | Float64 | Standard deviation of the transfers, USDT |
| `active_days` | Float64 | Days from the earliest transfer to the latest |
| `tx_per_day` | Float64 | `n_tx` over `active_days` |
| `hours_last_tx_to_freeze` | Float64 | Hours from the latest transfer to the reference time |
| `dust_in` | Int64 | Transfers received that the authors mark as dust |
| `n_in_all` | Int64 | Transfers received, dust included |
| `dust_in_frac` | Float64 | `dust_in` over `n_in_all` |
| `round_frac` | Float64 | Share of transfers in whole hundreds of USDT |
| `later_unfrozen` | Int64 | 1 for a frozen wallet that was released later |
| `balance_reliable` | Boolean | `balance_at_freeze` is at least -1, the authors' sign that the history reaches back far enough |
| `balance_at_freeze_clipped` | Float64 | `balance_at_freeze` with negative values set to 0 |
| `frozen_time` | Datetime(ns, UTC) | Reference time: the freeze for label 1, the authors' reference time for label 0 |
| `label` | Int64 | 1 frozen by Tether, 0 comparison wallet |

### `raw/zenodo_24031003/recoverable_analysis.parquet`

One row: one frozen wallet of the authors' test set (3,298 rows, manifest of 24 November), with the authors' saved score. **Read by** `evaluate.benchmark`, which compares these scores with the rebuilt model's, wallet by wallet.

| Column read | Type | Meaning |
|---|---|---|
| `address` | String | The wallet |
| `score` | Float64 | The authors' saved model score |

### Other downloads

Read whole by `evaluate.benchmark`: `raw/zenodo_24031003/results_summary.json` (the authors' reported numbers) and `raw/checksums.md5` (the MD5 of each download; the Zenodo files are checked against it).

Downloaded and never read by the code: the authors' notebook `raw/zenodo_24031003/Blockchain_Early_Detector.ipynb`; `raw/zenodo_24124768/freeze-window.csv`, `raw/zenodo_24124771/freeze-gap-categories.csv`, `raw/zenodo_24124771/freeze-gap-unfrozen-addresses.csv` and `raw/zenodo_24124777/unfreeze.csv`, with their `README.md` files; `raw/mendeley_62dmsngtfb_v3/dataset.zip` and the other files unzipped from it; `raw/opensanctions_il_mod_crypto/targets.simple.csv`, which holds names; and `raw/references/`, the papers kept for reading.

### `raw/bigquery/pull/YYYY-MM.parquet`

One row: one row of one of four parts of a month's query, named in `part`. One file a month, January 2024 to October 2026 (34 files).

- `transfer`: a USDT transfer that touches a picked wallet: a seed wallet (`final/seed_wallets.csv`) or one of the 1-in-200 hash sample, unless every picked side of it is a wallet-month over the output guard.
- `guard_summary`: a picked wallet-month with more than 5,000 transfers (the output guard, config `[pull]`), returned as totals only.
- `recipient_summary`: a direct recipient of a frozen wallet's non-zero outflow in the month, with its totals for the month.
- `month_total`: counts for the quality checks of plan 2.8, one row a file.

Columns a part does not use are null.

- **Written by** `pull.transfers run` (P3), once, on the master laptop; months already pulled are kept.
- **Read by** `clean.transfers` (`transfer` and `guard_summary` rows); `pull.quality` (the plan 2.8 checks); `evaluate.offramp` (`recipient_summary` rows).
- **Source**: BigQuery's public dataset `bigquery-public-data.goog_blockchain_tron_mainnet_us`, table `decoded_events`, the USDT contract's `Transfer` events; terms in `raw/SOURCES.md`. Addresses in BigQuery's form, `0x` and 40 lowercase hex characters.
- **Rows** (section 6): 22,186,484 transfers, 1,532,996 recipient summaries, 316 guard summaries, and 34 month totals.

| Column | Type | Meaning |
|---|---|---|
| `part` | String | `transfer`, `guard_summary`, `recipient_summary` or `month_total` |
| `month` | Date | First day of the month the query read |
| `ts` | Datetime(us, UTC) | `transfer`: block time |
| `tx` | String | `transfer`: transaction hash |
| `log_index` | Int64 | `transfer`: the event's log index; with `tx`, the key of a transfer |
| `src` | String | `transfer`: sender |
| `dst` | String | `transfer`: receiver |
| `amount_micro` | Int64 | `transfer`: amount in micro-USDT; null where BigQuery's value cannot be read as a 64-bit integer |
| `wallet` | String | `guard_summary` and `recipient_summary`: the wallet |
| `n_in` | Int64 | Summaries: transfers received in the month |
| `n_out` | Int64 | Summaries: transfers sent in the month |
| `in_micro` | Int64 | Summaries: micro-USDT received in the month |
| `out_micro` | Int64 | Summaries: micro-USDT sent in the month |
| `from_frozen_micro` | Int64 | `recipient_summary`: micro-USDT received from frozen wallets |
| `top_recipient` | String | `recipient_summary`: the wallet it sent the most to in the month |
| `top_recipient_micro` | Int64 | `recipient_summary`: micro-USDT sent to `top_recipient` |
| `transfers` | Int64 | `month_total`: USDT transfers in the month |
| `zero_value` | Int64 | `month_total`: of them, with amount 0 |
| `unreadable_amount` | Int64 | `month_total`: of them, with an amount that could not be read |
| `active_wallets` | Int64 | `month_total`: distinct wallets on either side |
| `sampled_wallets` | Int64 | `month_total`: of them, in the hash sample |
| `seed_wallets` | Int64 | `month_total`: of them, on the seed list |
| `guarded_wallets` | Int64 | `month_total`: picked wallets over the output guard |
| `kept_transfers` | Int64 | `month_total`: `transfer` rows returned |

### `raw/bigquery/pull/pulls.jsonl`

One row: one month pulled. **Written by** `pull.transfers run`. **Read by** `pull.quality`.

| Column | Type | Meaning |
|---|---|---|
| `month` | string | The month, YYYY-MM |
| `finished_utc` | string | When its file was written |
| `job_id` | string | BigQuery's job id |
| `bytes_billed` | integer | Bytes BigQuery billed |
| `rows_by_part` | object | Rows of each part |
| `route` | string | `storage_read_api` or `rest_api`, the download route |
| `seconds` | number | Time the month took |
| `seed_sha256` | string | SHA-256 of the seed list the query read |
| `frozen_wallets` | integer | Frozen wallets passed for the recipient summaries |

### `raw/bigquery/heldout/{A,B}-YYYY-MM.parquet`

The held-out check's pull (plan 6.9), run once after the analysis lock on the master laptop. Columns as `raw/bigquery/pull/YYYY-MM.parquet`.

- `A-` files: 1 November 2026 to the lock day, read for every seed and registry wallet.
- `B-` files: the months before 1 November that hold the 180 days of history, read for the registry wallets the main pull lacks; their hash-sample rows are dropped on load.
- **Written by** `evaluate.heldout pull`. **Read by** `evaluate.heldout check`.

### `raw/bigquery/heldout/pulls.jsonl`

One row: one held-out file pulled. **Written and read by** `evaluate.heldout`.

| Column | Type | Meaning |
|---|---|---|
| `part` | string | The file's name, `A-YYYY-MM` or `B-YYYY-MM` |
| `start` | string | First day read |
| `end` | string | Day after the last day read |
| `finished_utc` | string | When the file was written |
| `job_id` | string | BigQuery's job id |
| `bytes_billed` | integer | Bytes BigQuery billed |
| `rows_by_part` | object | Rows of each part |
| `route` | string | The download route |
| `seconds` | number | Time the file took |
| `seed_sha256` | string | SHA-256 of the seed list |
| `wallets_read` | integer | Wallets the query read |
| `frozen_wallets` | integer | Frozen wallets passed for the recipient summaries; 0 for `B-` files |
| `census_built_utc` | string | When the registry copy the pull read was built |
| `census_wallets_sha256` | string | SHA-256 of that copy's wallets file |

### `raw/bigquery/queries.jsonl`

One row: one BigQuery dry run, run or refusal; every query goes through `bq.GuardedClient`. **Written by** `bq`. **Read by** `bq` (the month's billed bytes, against the free tier), `qa.rerun`, `serve.results`, `evaluate.heldout` and `trial.daily`.

| Column | Type | Meaning |
|---|---|---|
| `utc` | string | When the row was written |
| `purpose` | string | The query's label, for example `p3-pull-2024-01` |
| `kind` | string | `dry_run`, `run` or `refused` |
| `bytes_processed` | integer | Bytes the dry run or the run reported |
| `bytes_billed` | integer | `run`: bytes billed |
| `job_id` | string | `run`: BigQuery's job id |
| `cache_hit` | boolean | `run`: whether BigQuery answered from its cache |
| `sql_sha256` | string | `dry_run` and `run`: SHA-256 of the query text |
| `limit` | integer | `refused`: the cap the query was over |

### `raw/bigquery/delay.jsonl`

One row: one check of how far BigQuery's TRON tables lag (P0). **Written by** `pull.p0 delay`.

| Column | Type | Meaning |
|---|---|---|
| `checked_utc` | string | When the check began |
| `tables` | object | For each table checked (`decoded_events`): `latest_utc`, its newest row; `answered_utc`; `seconds_behind_at_most`; `bytes_billed` |

### `raw/list_f.csv`

List F (plan 2.1), built by hand: one row is one TRON contract that a protocol names in its own documentation. How it was built, and the terms checked, are in `raw/SOURCES.md`. **Read by** `evaluate.offramp` (P8), which refuses a row without a link or a terms check, or a wallet named twice; `evaluate.networks`. **Rows**: 15 (10 swap, 5 bridge; `raw/SOURCES.md`, 4 December).

| Column | Type | Meaning |
|---|---|---|
| `wallet` | text | The contract's address |
| `service` | text | The service's name |
| `kind` | text | `exchange`, `bridge` or `swap` |
| `link` | text | The public page that gives the address |
| `terms_checked` | text | When the page's terms were checked |

## 2. `data/interim`: built by the pipeline

### `interim/registry/events.parquet`

One row: one freeze, release or destroy event, including the few aimed at the USDT contract itself, which `wallets.parquet` leaves out.

- **Written by** `registry.build` (P1). **Read by** `kg`, `pull.quality`, `pull.p0`, `evaluate.heldout` (its copy).
- **Rows** (section 6): 11,728.

| Column | Type | Meaning |
|---|---|---|
| `kind` | String | `freeze`, `release` or `destroy` |
| `wallet` | String | The wallet the event names |
| `ts` | Datetime(us, UTC) | Block time |
| `tx` | String | Transaction hash |
| `event_index` | Int64 | The event's place in its transaction |
| `block` | Int64 | Block number |
| `amount_micro` | Int64 | `destroy`: micro-USDT destroyed; null otherwise |

### `interim/registry/proposals.parquet`

One row: one multisig proposal, executed or not.

- **Written by** `registry.build` (P1). **Read by** `kg`, `evaluate.heldout` (its copy).
- **Rows** (section 6): 12,052.

| Column | Type | Meaning |
|---|---|---|
| `proposal_id` | Int64 | The multisig's proposal number |
| `submitted_at` | Datetime(us, UTC) | Its earliest Submission event |
| `submit_tx` | String | That Submission's transaction |
| `executed_at` | Datetime(us, UTC) | Its earliest Execution event; null if never executed |
| `exec_tx` | String | That Execution's transaction |
| `function` | String | `addBlackList`, `removeBlackList`, `destroyBlackFunds`, or another function's selector in hex. Known for votes never executed (from their call data) and for executed votes that froze a wallet; null for the rest |
| `target` | String | The wallet the call names |

### `interim/registry/wallets.parquet`

The freeze registry. One row: one wallet Tether froze or voted to freeze (the USDT contract left out).

- **Written by** `registry.build` (P1), which also checks every audited number at the 24 November cut-off.
- **Read by** `kg`, `seeds`, `pull.transfers`, `features.build`, `features.leakage`, `models.data`, `models.p5`, `models.graphsage`, the `evaluate` steps, `serve.results`, `trial.daily`, `trial.judge` and `trial` (the steps on the Test months read the copy in `interim/registry-lock/`).
- **Rows** (section 6): 9,416.

| Column | Type | Meaning |
|---|---|---|
| `wallet` | String | The wallet |
| `first_vote_at` | Datetime(us, UTC) | S, the public vote: when the earliest vote to freeze the wallet was submitted, executed or not; null when no vote is known |
| `first_vote_id` | Int64 | That vote's `proposal_id` |
| `first_vote_executed` | Boolean | Whether that vote was executed |
| `first_executed_vote_at` | Datetime(us, UTC) | Submission time of the earliest executed vote to freeze it |
| `earlier_vote_days` | Float64 | Days by which S comes before that executed vote, when a vote never executed came earlier; null otherwise |
| `first_freeze_at` | Datetime(us, UTC) | Its earliest freeze; null for a wallet only voted on |
| `freeze_count` | Int64 | Freeze events |
| `gap_minutes` | Float64 | Minutes from S to the earliest freeze |
| `first_release_at` | Datetime(us, UTC) | Its earliest release; null if none |
| `release_count` | Int64 | Release events |
| `first_destroy_at` | Datetime(us, UTC) | The earliest destruction of its USDT; null if none |
| `destroyed_usdt` | Float64 | USDT destroyed in all; null if none |
| `voted_only` | Boolean | Voted on and never frozen |
| `batch_id` | Int64 | Its batch: frozen wallets whose S follow each other within 10 minutes (config `batch_gap_minutes`); null for a wallet only voted on or with no vote |
| `batch_size` | Int64 | Wallets in the batch |
| `batch_first_vote_at` | Datetime(us, UTC) | The batch's earliest S |
| `split` | String | `description`, `learn`, `tune`, `test` or `held_out`, from the batch's earliest S (config `[splits]`); `voted_only` or `no_vote` for a wallet in no batch |

### `interim/registry/batches.parquet`

One row: one batch of frozen wallets. **Written by** `registry.build` (P1); no step reads it, it is kept for description. **Rows** (manifest, 26 November): 1,842.

| Column | Type | Meaning |
|---|---|---|
| `batch_id` | Int64 | The batch's number, in time order |
| `first_vote_at` | Datetime(us, UTC) | Its earliest S |
| `last_vote_at` | Datetime(us, UTC) | Its latest S |
| `size` | Int64 | Wallets in it |
| `split` | String | The split of its earliest S |

### `interim/registry-lock/` and `interim/kg-lock/`

The registry and the evidence graph as the analysis lock fixed them: the same files and columns as `interim/registry/` and the base facts of `interim/kg/`. **Written by** `registry.locked`, which rebuilds the registry from the raw TronGrid lines after each logged pull and keeps the one whose wallets file has the SHA-256 the lock lists. **Read by** every step that reads the Test months, through `registry.locked.ensure`: `models.p5` and the `evaluate` steps.

### `interim/heldout/registry/` and `interim/heldout/kg/`

The registry copied when the held-out pull began (`wallets.parquet`, `events.parquet`, `proposals.parquet` and `summary.json`), and the evidence graph built from that copy, with the same columns as `interim/registry/` and `interim/kg/`. **Written and read by** `evaluate.heldout`.

### `interim/lists/list_entries.parquet`

One row: one wallet on one list; when a list names a wallet more than once, the earliest date is kept.

- **Written by** `lists` (P1). **Read by** `kg`, `seeds`, `models.p5`, `evaluate.freeze_types`, `evaluate.clusters`.
- **Rows** (section 6): OFAC 352, UK 49, EU 3, NBCTF 688; 1,038 distinct wallets.

| Column | Type | Meaning |
|---|---|---|
| `wallet` | String | The wallet |
| `source` | String | `OFAC`, `UK`, `EU` or `NBCTF` |
| `listed_on` | Date | When it was listed: OFAC from the mirror's history, UK and EU from the designation date, NBCTF from the order date; null when unknown |
| `active` | Boolean | NBCTF: still an active target; true for the other lists |

### `interim/lists/court_labels.parquet`

One row: one TRON wallet with a court label. **Written by** `lists` (P1). **Read by** `kg`, `seeds`, `evaluate.freeze_types`. **Rows** (section 6): 640.

| Column | Type | Meaning |
|---|---|---|
| `wallet` | String | The wallet |
| `role` | String | `fraud platform` or `pseudo broker`, as the court records give it |

### `interim/kg/edges.parquet`

The evidence graph's base facts (plan 3.7). One row: one fact from P1's tables, dated by the moment it became public.

- **Written by** `kg` (P1). **Read by** `kg.load_edges`, for `features.build`, `features.leakage`, `models.p5`, `models.graphsage`, `evaluate.framing`, `evaluate.freeze_types`, `ai.notes`, `serve.results` and `trial.daily`; `evaluate.heldout`.
- **Rows** (section 6): 32,285 facts, 644 of them undated.

| Column | Type | Meaning |
|---|---|---|
| `src` | String | The node it starts from: `vote:<proposal_id>`, `issuer:tether` or `wallet:<address>` |
| `dst` | String | The node it ends at: `wallet:<address>`, `batch:<batch_id>`, `list:<source>` or `court:<role>` |
| `relation` | String | `vote_to_freeze`, `froze`, `released`, `destroyed_funds`, `in_batch`, `listed_on` or `labelled_as` |
| `known_from` | Datetime(us, UTC) | When the fact became public. Null for undated facts (court labels, and OFAC entries older than the mirror's history), which no as-of filter lets through |
| `source` | String | Where the fact comes from, for example `TronGrid Submission <tx>`, `TronGrid freeze <tx>` or `registry batch rule (plan 2.2)` |
| `run_id` | String | When the graph was built, UTC |

### `interim/kg/nodes.parquet`

One row: one node of the evidence graph. **Written by** `kg` (P1); no step reads it. **Rows** (section 6): 21,427.

| Column | Type | Meaning |
|---|---|---|
| `node` | String | The node, as in `edges.parquet` |
| `kind` | String | Its prefix: `vote`, `issuer`, `wallet`, `batch`, `list` or `court` |

### `interim/kg/transfer_edges.parquet`

The evidence graph's transfer facts (P4). One row: one day's transfers from one wallet to another where either side is a registry wallet, or one look-alike fact. Zero-value records never become facts.

- **Written by** `kg transfers` (P4). **Read by** `kg.load_edges`, as `edges.parquet`.
- **Rows** (section 6): 3,036,486 (2,736,414 `paid`, 224,214 `paid_by_stranger`, 75,858 `looks_like`).

| Column | Type | Meaning |
|---|---|---|
| `src` | String | `wallet:` and the sender |
| `dst` | String | `wallet:` and the receiver; for `looks_like`, the wallet whose address the sender's copies |
| `relation` | String | `paid`; `paid_by_stranger`, a transfer planted at its own time (plan 2.4); or `looks_like` |
| `known_from` | Datetime(us, UTC) | `paid` and `paid_by_stranger`: the day's last transfer, so a daily total is never known before all of it happened. `looks_like`: when the look-alike rule first holds |
| `source` | String | `main pull YYYY-MM (sha256 ...)`, the month file and its SHA-256; or `lookalike rule (plan 2.4) on the main pull` |
| `amount_micro` | Int64 | Micro-USDT that day; null for `looks_like` |
| `transfers` | UInt32 | Transfers that day; null for `looks_like` |
| `run_id` | String | When the facts were built, UTC |

### `interim/transfers/transfers.parquet`

One row: one non-zero USDT transfer of the main pull, held once, with the marks of the planted-transfer rule (plan 2.4) at the main line of 10 USDT (config `junk_usdt`).

- **Written by** `clean.transfers` (P4). **Read by** `kg transfers`, `features.build`, `features.leakage`, `models.p5`, `models.graphsage`, and the `evaluate` steps (`framing`, `freeze_types`, `heldout`, `networks`, `offramp`, `waterfall`).
- **Rows** (section 6): 21,925,096; 2,219,056 inflows of 10 USDT or less, 483,382 of them from look-alike senders.

| Column | Type | Meaning |
|---|---|---|
| `ts` | Datetime(us, UTC) | Block time |
| `tx` | String | Transaction hash |
| `log_index` | Int64 | With `tx`, the key of a transfer |
| `src` | String | Sender |
| `dst` | String | Receiver |
| `amount_micro` | Int64 | Amount in micro-USDT, above 0 |
| `small` | Boolean | The amount is at most the line: for its receiver, a transfer anyone could have sent |
| `planted_until` | Datetime(us, UTC) | The earliest moment at which the sender had sent more than the line, or the receiver had paid the sender; null if neither happens in the data. A small transfer counts as planted at every t up to this moment |
| `lookalike_from` | Datetime(us, UTC) | The earliest moment at which the receiver had a real counterparty whose address the sender's copies (the two characters after T and the last four); null if never |

`planted_until` and `lookalike_from` may lie after an observation's moment t. They are only ever compared with t, never used as features, and the leakage checks hold the features to that.

### `interim/transfers/zero_value.parquet`

One row: one zero-value record of the main pull. They are kept out of features, facts and balances, and only counted (plan 2.4). **Written by** `clean.transfers` (P4). **Read by** `features.build` (the diagnostics' counts). **Rows** (section 6): 261,388.

| Column | Type | Meaning |
|---|---|---|
| `ts` | Datetime(us, UTC) | Block time |
| `tx` | String | Transaction hash |
| `log_index` | Int64 | With `tx`, the key |
| `src` | String | Sender |
| `dst` | String | Receiver |

### `interim/transfers/guarded.parquet`

One row: one wallet-month over the output guard, which the pull returned as totals only. **Written by** `clean.transfers` (P4). **Read by** `features.build` (the `output_guard` status), `models.p5`, `evaluate.heldout`. **Rows** (section 6): 316.

| Column | Type | Meaning |
|---|---|---|
| `wallet` | String | The wallet |
| `month` | Date | First day of the month |

### `interim/transfers/addresses.parquet`

One row: one address of the main pull in both forms. **Written by** `clean.transfers` (P4), as a record of the conversion; no step reads it. **Rows** (section 6): 4,334,378.

| Column | Type | Meaning |
|---|---|---|
| `hex` | String | BigQuery's form, `0x` and 40 lowercase hex characters |
| `wallet` | String | The same address as `T...` |

### `interim/features/observations.parquet`

One row: one observation, a wallet at a moment t (plan 2.5, 2.6). The `frozen` group holds each later-frozen wallet of Learn, Tune and Test at eight moments before its public vote S; the `set_a` group holds the comparison wallets drawn for each of those, from the hash sample at the same moment. "Real" transfers leave out zero-value records and transfers planted at t.

- **Written by** `features.build` (P4), with `controls.sets`. **Read by** `features.leakage`, `models.data`, `models.p5`, `evaluate.waterfall`.
- **Rows** (manifest, 2 December): 1,355,424; Learn 621,768, Tune 96,264, Test 637,392.

| Column | Type | Meaning |
|---|---|---|
| `obs_id` | Int64 | The observation's number |
| `group` | String | `frozen` or `set_a` |
| `split` | String | `learn`, `tune` or `test` |
| `wallet` | String | The wallet |
| `t` | Datetime(us, UTC) | The moment: S minus the moment's offset |
| `moment` | String | `1h`, `1d`, `3d`, `7d`, `14d`, `30d`, `60d` or `90d` before S |
| `case_obs_id` | Int64 | The `frozen` observation it belongs to; its own `obs_id` in the `frozen` group |
| `s_at` | Datetime(us, UTC) | `frozen`: S, the public vote |
| `f_at` | Datetime(us, UTC) | `frozen`: the earliest freeze |
| `batch_id` | Int64 | `frozen`: the registry batch |
| `draw` | Int64 | `set_a`: its place in the draw, from 0 |
| `pool_size` | Int64 | `set_a`: wallets in the pool at t, the frozen wallet left out |
| `weight` | Float64 | `set_a`: 200 × 3 × `pool_size` over the wallets drawn, so the weights at one moment add up to the estimated number of real wallets in the pool |
| `history_days` | Float64 | Days of data before t, at most 180 (the data start on 1 January 2024) |
| `left_cut` | Boolean | `history_days` is below 180 |
| `real_so_far` | Int64 | Real transfers of the wallet before t, since the data start |
| `first_seen` | String | Month of its earliest real transfer, YYYY-MM; null if none |
| `real_30d` | UInt32 | Real transfers in the 30 days before t |
| `counterparties_90d` | UInt32 | Distinct counterparties of its real transfers in the 90 days before t |
| `status` | String | `output_guard`, `very_busy`, `not_enough_history` or `scored` (plan 2.3, 2.5; the notes of `controls.sets`) |
| `last_ts_used` | Datetime(us, UTC) | The latest transfer any feature of the observation read, always before t (a leakage check) |
| `rows_used` | UInt32 | Transfer rows its features read |
| `warnable` | Boolean | `frozen`: the wallet has a real transfer before S minus 1 hour; null for `set_a` |
| `cell` | String | Set B's cell at t: three bands (days since the last real transfer, real transfers and USDT moved in the 180 days) and `first_seen`, joined by dots; null when any is missing |

### `interim/features/set_b.parquet`

Set B (plan 2.5). One row: one pair of a `frozen` observation and a `set_a` observation matched to it on the same cell, at most 7 days apart. **Written by** `features.build` (P4). **Read by** `features.leakage`, `models.p5`, `evaluate.networks`, `evaluate.waterfall`. **Rows** (section 6): Learn 25,175 pairs, Tune 3,757.

| Column | Type | Meaning |
|---|---|---|
| `case_obs_id` | Int64 | The `frozen` observation |
| `obs_id` | Int64 | The `set_a` observation matched to it |
| `gap_hours` | Float64 | Hours between their moments |

### `interim/features/features-{learn,tune,test}.parquet`

The features at time t (plan 3.1, 3.2). One row: one observation in one version, so two rows an observation: `full` reads every non-zero transfer, `clean` leaves out the transfers planted at t. Each feature reads only the wallet's non-zero USDT transfers in the 180 days before t, in windows of 7, 30, 90 and 180 days; `{7d,30d,90d,180d}` in a name gives one column a window. The written definitions are in `features/columns.py`.

- **Written by** `features.build` (P4). **Read by** `features.leakage`, `models.data`, `models.p5`; the Test file only through `features.build.read_features`, which refuses until the analysis lock is recorded.
- **Rows** (manifest, 2 December): Learn 1,243,536 (features-learn.parquet), Tune 192,528 (features-tune.parquet), Test 1,274,784 (features-test.parquet).

| Column | Type | Meaning |
|---|---|---|
| `obs_id` | Int64 | The observation |
| `version` | String | `full` or `clean` |
| `in_usdt_{7d,30d,90d,180d}` | Float64 | USDT received in the window before t |
| `out_usdt_{7d,30d,90d,180d}` | Float64 | USDT sent |
| `median_usdt_{7d,30d,90d,180d}` | Float64 | Median transfer, USDT |
| `max_usdt_{7d,30d,90d,180d}` | Float64 | Largest transfer, USDT |
| `n_in_{7d,30d,90d,180d}` | UInt32 | Transfers received |
| `n_out_{7d,30d,90d,180d}` | UInt32 | Transfers sent |
| `per_day_{7d,30d,90d,180d}` | Float64 | Transfers per day, over the days with data |
| `active_days_{7d,30d,90d,180d}` | UInt32 | Days with a transfer |
| `max_per_hour_{7d,30d,90d,180d}` | UInt32 | Most transfers in one clock hour |
| `dwell_median_hours_{7d,30d,90d,180d}` | Float64 | Median hours from the latest earlier inflow to each outflow |
| `pass_through_{7d,30d,90d,180d}` | Float64 | USDT sent over USDT received |
| `net_flow_usdt_{7d,30d,90d,180d}` | Float64 | USDT received minus USDT sent |
| `senders_{7d,30d,90d,180d}` | UInt32 | Distinct senders |
| `receivers_{7d,30d,90d,180d}` | UInt32 | Distinct receivers |
| `counterparties_{7d,30d,90d,180d}` | UInt32 | Distinct counterparties |
| `top_share_{7d,30d,90d,180d}` | Float64 | Share of the USDT moved that went to or came from the largest counterparty |
| `new_share_{7d,30d,90d}` | Float64 | Share of the counterparties not seen earlier in the 180 days before t |
| `round_share_{7d,30d,90d,180d}` | Float64 | Share of transfers in whole hundreds of USDT |
| `frozen_cp_share_{7d,30d,90d,180d}` | Float64 | Share of the counterparties whose freeze was public by t |
| `reciprocity_{7d,30d,90d,180d}` | Float64 | Share of the counterparties paid both ways |
| `shared_funder_share_{7d,30d,90d,180d}` | Float64 | Share of the senders known by t to have paid a wallet frozen by t |
| `days_since_first` | Float64 | Days from the earliest transfer in the 180 days before t to t |
| `days_since_last` | Float64 | Days from the latest transfer in the 180 days before t to t |
| `longest_silence_days` | Float64 | Longest gap between transfers in the 180 days before t, in days |
| `activation_ratio` | Float64 | Transfers per day in the 7 days before t over the rate in the 180 days |

### `interim/features/diagnostics-{learn,tune,test}.parquet`

One row: one observation, with counts kept for D3's description only and never used as features (plan 3.1). **Written by** `features.build` (P4); no step reads it yet. **Rows** (manifest, 2 December): one an observation, as in `observations.parquet`.

| Column | Type | Meaning |
|---|---|---|
| `obs_id` | Int64 | The observation |
| `planted_in_{7d,30d,90d,180d}` | UInt32 | Transfers received in the window that count as planted at t |
| `lookalike_in_{7d,30d,90d,180d}` | UInt32 | Of them, from a sender whose address copies one of the wallet's real counterparties |
| `zero_in_{7d,30d,90d,180d}` | UInt32 | Zero-value records received in the window |
| `zero_out_{7d,30d,90d,180d}` | UInt32 | Zero-value records sent in the window |

### `interim/bigquery/p0_download_test.parquet`

P0's test of the download route (plan 8.6, step 7), on one day: a stand-in 1-in-200 sample by BigQuery's `FARM_FINGERPRINT`, not the official hash rule. Only a hashed key leaves BigQuery, never an address. One row: one sampled wallet on one side. **Written by** `pull.p0 sizing`; no step reads it.

| Column | Type | Meaning |
|---|---|---|
| `wallet_key` | Int64 | `FARM_FINGERPRINT` of the wallet's address |
| `side` | String | `in` or `out` |
| `n` | Int64 | Transfers that day |
| `usdt` | Float64 | USDT moved that day |

### Summaries in `data/interim`

Counts and fingerprints only, no address.

| File | Written by | What it holds |
|---|---|---|
| `interim/registry/summary.json` | `registry.build` | Events, wallets, the newest event, and the audited numbers at the 24 November cut-off with any that differ; read by `trial.daily`, `trial.judge` and `evaluate.heldout` |
| `interim/lists/summary.json` | `lists` | Entries by list, dated entries, distinct wallets, court labels by role |
| `interim/kg/summary.json` | `kg` | Nodes, facts by relation, undated facts |
| `interim/kg/transfer_summary.json` | `kg transfers` | Transfer facts by relation |
| `interim/transfers/summary.json` | `clean.transfers` | Counts, and each month file's SHA-256, which `kg transfers` writes into the facts' `source` |
| `interim/features/p4_summary.json` | `features.build` | Observations by split, group and status; Set B pairs |
| `interim/features/p4_leakage.json` | `features.leakage` | The leakage checks L1 to L14 |
| `interim/bigquery/p3_dry_run.json` | `pull.transfers dry-run` | Bytes a month, and the seed list's SHA-256 |
| `interim/bigquery/p3_quality.json` | `pull.quality` | The eight quality checks of plan 2.8 |
| `interim/bigquery/p0_metadata.json`, `p0_delay.json`, `p0_sizing_YYYY-MM.json` | `pull.p0` | The P0 checks: table formats, delay, one month's size |

## 3. `data/final`

### `final/seed_wallets.parquet`

The seed list with the reason each wallet is on it (plan 2.3). One row: one wallet. **Written by** `seeds` (P1); no step reads it, the pull reads the CSV. **Rows** (section 6): 19,348.

| Column | Type | Meaning |
|---|---|---|
| `wallet` | String | The wallet |
| `in_registry` | Boolean | In the registry: frozen or voted on |
| `on_list` | Boolean | On the OFAC, UK, EU or NBCTF list |
| `court_role` | String | Its court label's role; null if none |
| `zenodo_normal` | Boolean | One of the Early Detection study's comparison wallets (label 0) |
| `in_hash_sample` | Boolean | In the 1-in-200 hash sample: the SHA-256 of the `T...` text, its leading 4 bytes as a number, modulo 200, is 0 |

### `final/seed_wallets.csv`

The seed list the main pull reads: every wallet of `seed_wallets.parquet`, sorted. Its SHA-256 is fixed in `config/settings.toml` (`[pull]`, `seed_sha256`), and the pull refuses any other list. **Written by** `seeds` (P1). **Read by** `pull.transfers`, `pull.quality`, `evaluate.heldout`, `qa.lockcheck`. **Rows** (section 6): 19,348.

| Column | Type | Meaning |
|---|---|---|
| `wallet` | text | The wallet |

### `final/seed_summary.json`

**Written by** `seeds` (P1): the seed list's counts and SHA-256, its overlap with the lists and court labels, and the split table of plan 2.7 at the audit cut-off and now. Counts only.

### `final/models/{activity,checklist,lightgbm,logistic,mlp,random,single_number}-{with_balance,without_balance_early,without_balance_near}.joblib`

The 21 fitted models of P5's Tune step: three candidates and four baselines, on each of three feature sets. **Written by** `models.p5 tune`, each with its SHA-256 in `reports/p5_tune.json` and in the analysis lock. **Read by** `models.p5 test`, which checks each file's SHA-256 against the lock before scoring; `trial.daily`; `serve.api`; `evaluate.heldout`.

### `final/p5_time_machine.json`

Scene 4's strip: the scores of 60 drawn wallets, frozen and comparison, on each of the 90 days before a vote, under ids `p0`, `p1` and so on. **Written by** `models.p5 test` (`evaluate.replay.time_machine`). It holds scores of comparison wallets, so it stays with the data, out of git.

## 4. Outside `data/raw`, `data/interim` and `data/final`

| Path | What it holds |
|---|---|
| `data/MANIFEST.csv` | Committed. One row a data file on the master laptop: `path`, `bytes`, `sha256`, `rows`, `made_by`, `modified_utc`. Written by `manifest build` on the master laptop only; `manifest verify` compares a laptop's files with it |
| `data/mlflow/` | P5's MLflow store (`mlflow.db`) |
| `data/notes/` | The AI helpers' notes (P9), one JSON file a case, for wallets Tether froze only |
| `data/live/live.duckdb` | The live service's messages (P10): table `messages` with `kind`, `at_ms` (milliseconds since 1970) and `body` (JSON) |
| `data/live/recordings/{started}.jsonl` | The same messages, one JSON line each, in a file named by the UTC time the recording began; recorded mode replays it |
| `data/live/quota.json` | TronGrid calls spent each UTC day, which the live service and the daily list share under one daily cap |
| `trial_store/YYYY-MM-DD/` | The daily list's private files (P12), on the master laptop only and blocked by the safety hook: `screen.parquet` (`wallet`, `value`: the screen's USDT moved in the last 7 days), `history.parquet` (`ts`, `tx`, `log_index`, `src`, `dst`, `amount_micro`: the screened wallets' transfers read from TronGrid), `history_status.parquet` (`wallet`, `read`: `read`, `history_cut` or `not_read`), `statuses.parquet` (`wallet`, `status`), `list.csv` (`wallet`, `rank_band`: `1-10`, `11-25` or `26-plus`), `list.json` (each entry with its salt and leaf index), `funnel.json` (the day's counts) and `history_parts/` (the history reads in parts, so a stopped run resumes) |
| `trial/YYYY-MM-DD/root.json` | Committed. The sealed list's date, data cut-off, seal time, size and Merkle root; it names no wallet |
