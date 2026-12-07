# FrostLine: setting up a collaborator's laptop

Do this once on a new laptop, from top to bottom. Most of the time goes on downloads.

**Every laptop can build and run.** A laptop matters only for what it holds: the master laptop holds the main BigQuery pull and the model files, and will hold the sealed live lists, so steps that need them run there. Numbers for the report come only from data that passes `uv run python -m frostline.manifest verify` (section 5.5). On this laptop you work on `main`, run the pipeline on your own copy of the public data, and push code and documents. Data never goes through GitHub.

## 1. Install the tools

| Tool | Version | How |
|---|---|---|
| Git | any recent | https://git-scm.com/downloads |
| uv | 0.11 or later | Windows PowerShell: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"`. macOS or Linux: `curl -LsSf https://astral.sh/uv/install.sh \| sh`. uv installs Python 3.12 itself |
| Node.js | 22 LTS | https://nodejs.org/en/download (the version 22 installer) |
| pnpm | 10.30.3 | `npm install -g pnpm@10.30.3` |
| Google Cloud CLI | only for section 4 | https://cloud.google.com/sdk/docs/install |

Close and reopen the terminal after installing, so that it finds the new commands.

## 2. Get the code and check it

```powershell
git clone https://github.com/KartikJoshi23/FrostLine.git
cd FrostLine
uv sync --locked --all-extras
uv run pre-commit install
Copy-Item .env.example .env
uv run pytest
cd dashboard
pnpm install --frozen-lockfile
pnpm test
cd ..
```

Both test runs must pass. Always use `uv sync --locked --all-extras`, because plain `uv sync` removes the optional groups. Work on `main` itself: pull it before starting and again before pushing; no branches or pull requests (from 3 December 2026).

## 3. TronGrid API key (free, one per person)

1. Go to https://www.trongrid.io/ and sign up with your email. The free plan is enough.
2. After you log in, create an API key on the dashboard's API keys page. Any name works, for example `frostline-dev`.
3. Open `.env` in the project folder and paste the key after `TRONGRID_API_KEY=`, with no quotes and no spaces.
4. Never commit `.env`, and never put the key in code, chat or screenshots. Use your own key; do not share anyone else's. The code sends the key in the `TRON-PRO-API-KEY` header and waits about one second between calls.

## 4. BigQuery sandbox (only when Kartik asks)

The main BigQuery pull already ran on the master laptop on 2 December; do not run it again. On this laptop you may set up the sandbox and run the small P0 checks: the sizing query and the BigQuery delay check.

1. Open https://console.cloud.google.com/bigquery and sign in with your Google account. Create a project when asked, and write down its Project ID. Do not add a billing account; without one, BigQuery runs as the free sandbox.
2. Sign in from the terminal:
   ```powershell
   gcloud init
   gcloud auth application-default login
   ```
3. In `.env`, put your Project ID after `GOOGLE_CLOUD_PROJECT=`. Leave `BIGQUERY_MAX_BYTES_BILLED` as it is; it caps any single query at 25 GB.
4. Before any query, run a dry run and show its size to Kartik. Never start the main pull on this laptop.

## 5. Data (downloaded on this laptop)

### 5.1 Make the folders (from the project folder)

```powershell
"zenodo_24031003","zenodo_24124768","zenodo_24124771","zenodo_24124777","mendeley_62dmsngtfb_v3","ofac_mirror","opensanctions_il_mod_crypto","uk_sanctions","eu_sanctions","references" | ForEach-Object { New-Item -ItemType Directory -Force "data\raw\$_" | Out-Null }
```

### 5.2 Download these by hand

Save each file with exactly the name shown, in the folder shown under `data/raw/`. If a text file opens in the browser instead of downloading, press Ctrl+S and keep the name.

| # | Link | What to download | Save as (under `data/raw/`) |
|---|---|---|---|
| 1 | https://zenodo.org/records/24031003 | `Blockchain_Early_Detector.ipynb`, `model_data.parquet`, `recoverable_analysis.parquet`, `results_summary.json` | `zenodo_24031003/` |
| 2 | https://zenodo.org/records/24124768 | `README.md`, `freeze-window.csv` | `zenodo_24124768/` |
| 3 | https://zenodo.org/records/24124771 | `README.md`, `freeze-gap-categories.csv`, `freeze-gap-unfrozen-addresses.csv` | `zenodo_24124771/` |
| 4 | https://zenodo.org/records/24124777 | `README.md`, `unfreeze.csv` | `zenodo_24124777/` |
| 5 | https://data.mendeley.com/datasets/62dmsngtfb/3 | "Download All" (one zip file), or the same zip directly from https://data.mendeley.com/public-api/zip/62dmsngtfb/download/3 (it answered "502" once on 7 December and worked a minute later) | `mendeley_62dmsngtfb_v3/dataset.zip` |
| 6 | https://raw.githubusercontent.com/0xB10C/ofac-sanctioned-digital-currency-addresses/lists/sanctioned_addresses_TRX.txt | the file | `ofac_mirror/sanctioned_addresses_TRX.txt` |
| 7 | https://raw.githubusercontent.com/0xB10C/ofac-sanctioned-digital-currency-addresses/lists/sanctioned_addresses_USDT.txt | the file | `ofac_mirror/sanctioned_addresses_USDT.txt` |
| 8 | https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.csv | the file | `uk_sanctions/UK-Sanctions-List.csv` |
| 9 | https://webgate.ec.europa.eu/fsd/fsf/public/files/csvFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw | the file (rename it if the browser gives another name) | `eu_sanctions/csvFullSanctionsList_1_1.csv` |
| 10 | https://data.opensanctions.org/datasets/latest/il_mod_crypto/targets.simple.csv | the file | `opensanctions_il_mod_crypto/targets.simple.csv` |
| 11 | https://data.opensanctions.org/datasets/latest/il_mod_crypto/entities.ftm.json | the file | your Downloads folder, **not** `data/`, because it holds names (step 5.3 keeps only addresses and dates) |
| 12 | https://www.centralbank.ae/media/z02hk1ct/jointp-3.pdf | optional, for reading only | `references/UAE-supervisory-paper-stablecoins.pdf` |

Sources and licences are listed in `data/raw/SOURCES.md`. OpenSanctions data is CC BY-NC 4.0, so it may be used for non-commercial work only.

### 5.3 Unzip, then extract the NBCTF addresses

```powershell
Expand-Archive data\raw\mendeley_62dmsngtfb_v3\dataset.zip -DestinationPath data\raw\mendeley_62dmsngtfb_v3\unzipped
uv run python -m frostline.nbctf "$HOME\Downloads\entities.ftm.json"
```

The second command writes `data/raw/opensanctions_il_mod_crypto/nbctf_tron_addresses.csv` (address, order date, active flag; no names). The master copy has 688 addresses; a later download may have a few more. Then delete `entities.ftm.json` from Downloads.

### 5.4 Pull and build the rest (uses the TronGrid key if `.env` has one)

```powershell
uv run python -m frostline.registry.pull
uv run python -m frostline.registry.build
uv run python -m frostline.ofac_history
uv run python -m frostline.lists
uv run python -m frostline.seeds
uv run python -m frostline.kg
```

`registry.pull` reads the USDT contract events from TronGrid into `data/raw/trongrid/`; it took about 300 calls on 26 November, and 319 calls in 6 minutes without a key on 7 December. `ofac_history` reads the OFAC mirror's history from GitHub into `data/raw/ofac_mirror/history.jsonl`. The other four build `data/interim/` and `data/final/`. `registry.build` still checks the audited numbers at the 24 November cut-off. If any step stops, report it and do not change the check. To run all six in order, with their checks, use Dagster instead: `uv run dagster dev -m pipelines.definitions`.

### 5.5 Check

```powershell
uv run python -m frostline.manifest verify
```

This compares your files with the master copy listed in `data/MANIFEST.csv`. The Zenodo files and the unzipped Mendeley files must not appear in its output, because they never change. These may appear, and that is expected on this laptop:
- `dataset.zip`, because Mendeley may build the zip afresh;
- the sanctions lists, the TronGrid pulls and every file built from them, because those sources update every day;
- the UAE paper, if you skipped it;
- `raw/SOURCES.md`, a committed file that changed after the manifest was built (list F, 4 December);
- "missing:" lines for the main BigQuery pull and every file built from it, which only the master laptop holds: `raw/bigquery/`, `interim/bigquery/`, `interim/transfers/`, `interim/features/`, `interim/kg/transfer_edges.parquet` and `transfer_summary.json`, `final/models/` and `mlflow/` (77 files on 7 December);
- "not in manifest:" lines for `live/`, the live service's own store, quota and recordings, once the live service has run on this laptop.

Never run `manifest build` on this laptop, and never commit `data/MANIFEST.csv` from here.

## 6. Working on this laptop

- Start every Claude Code session with `collaborator-prompt.md`. It reads `progress.md` first.
- Work on `main` and push only code and documents. The safety hook blocks data, `.env` and keys; never bypass it.
- Numbers for the report come only from data that passes `manifest verify` (section 5.5); steps that need the main pull or the model files run on the laptop that holds them.
