# Raw data: sources and licences

Downloaded 24 November 2026. Files are never edited. Checksums are in `checksums.md5`.
The files from Zenodo 24031003, 24124768 and 24124771 match the MD5 values published on their record pages.

| Folder | Source | Licence | Do not commit to a public repository because |
|---|---|---|---|
| zenodo_24031003 | https://zenodo.org/records/24031003 | CC BY 4.0 | Large; cite instead |
| zenodo_24124768 | https://zenodo.org/records/24124768 | CC BY 4.0 | Address lists |
| zenodo_24124771 | https://zenodo.org/records/24124771 | CC BY 4.0 | Address lists |
| zenodo_24124777 | https://zenodo.org/records/24124777 | CC BY 4.0 (README) | Address lists |
| mendeley_62dmsngtfb_v3 | https://data.mendeley.com/datasets/62dmsngtfb/3 | CC BY 4.0 | Court-named addresses |
| ofac_mirror | https://github.com/0xB10C/ofac-sanctioned-digital-currency-addresses (lists branch) | MIT (tool) | Address lists |
| opensanctions_il_mod_crypto | https://www.opensanctions.org/datasets/il_mod_crypto/ | CC BY-NC 4.0 | Non-commercial licence; names. `targets.simple.csv` holds only active orders. `nbctf_tron_addresses.csv` was extracted from the full file (688 TRON addresses, order date, status; no names) and is the one to use |
| uk_sanctions | https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.csv | Open Government Licence v3.0 (linked from the publication page) | Names of people; 50 MB |
| eu_sanctions | https://webgate.ec.europa.eu/fsd/fsf (public CSV 1.1) | European Commission reuse notice | Names of people; 25 MB |
| references | UAE supervisory paper, https://www.centralbank.ae/media/z02hk1ct/jointp-3.pdf | Published by the Central Bank of the UAE; copy kept for reading only | Third-party document |
| references/fatf | FATF, *Targeted Report on Stablecoins and Unhosted Wallets – Peer-to-Peer Transactions*, March 2026, https://www.fatf-gafi.org/en/publications/Virtualassets/targeted-report-stablecoins-unhosted-wallets.html. Saved by hand from a browser on 4 December 2026 (the site refuses automated downloads); SHA-256 `39dc7aa7ce8735ae95c0d22c176dbc5d020d10203723b793b7386cd45a7642e0` | "© 2026 FATF/OECD. All rights reserved"; no reproduction without FATF's written permission, so the copy is kept for reading only and its indicators are cited by number | Third-party document; no reproduction |

Names in the sanctions files are never loaded. Only TRON addresses and list dates are used.

## List F (`data/raw/list_f.csv`, plan 2.1)

Built by hand on 4 December 2026 on the collaborator laptop: 15 TRON mainnet contracts that protocols publish in their own documentation (10 swap, 5 bridge). The file is data and is never committed; to build the same file on another laptop, take exactly these rows from these pages, and nothing from a testnet (NILE). Every address passes TRON's checksum, and `frostline.evaluate.offramp.load_list_f` accepts the file. Exchange addresses are not in it yet: the exchanges publish them only as files, under terms that wait for Kartik (`progress.md`, section 9, "List F's exchange sources").

| Service | Page (each entry's link) | Rows taken | Kind | Terms, checked 4 December 2026 |
|---|---|---|---|---|
| SUN.io Smart Router | https://docs.sun.io/protocols/smart-router/reference/contract | The TRON row, and the three mainnet addresses marked "deprecated" | swap | SUN.io Terms of Use (last updated 2022-01-04): the interface and its contents are SUN.io's; the protocol is open-source or source-available software. The address is used only as a label in a data file |
| SUN.io Universal Router | https://docs.sun.io/protocols/universal-router/reference/contract | The TRON row | swap | As above |
| SunSwap V2 | https://docs.sun.io/protocols/sunswap-v2/reference/contract | The Router's TRON row, and the two mainnet addresses marked "deprecated" (their role is not stated); not the Factory | swap | As above |
| SunSwap V3 | https://docs.sun.io/protocols/sunswap-v3/reference/contract | The Router's TRON row; not the Factory or the position manager | swap | As above |
| SunSwap V4 | https://docs.sun.io/protocols/sunswap-v4/reference/contract | The PoolManager's TRON row (it holds the pools' tokens); not Permit2, the position manager, the quoter or TickLens | swap | As above |
| Butter Network | https://docs.butternetwork.io/butter-swap-integration/deployed-contracts-v3.0 | The four rows under "Tron (728126428)": Router V3.1, Router V3.0, Adaptor, Receiver | bridge | Butter Network Terms of Service, section 10: no copying, distributing or derivative works from the interface's materials without permission. Used only as a label in a data file |
| Allbridge Core | https://docs-core.allbridge.io/product/allbridge-core-contracts | "OFT Interface Contracts", the Tron row (USDT) | bridge | Allbridge Terms and Conditions (last updated 9 June 2023), 4.6: no reproduction of the website's material. Used only as a label in a data file |

Not taken: LI.FI's TRON page names only the placeholder address for native TRX, not a contract; USDT0's deployments page lists no TRON contract; rhino.fi gives its TRON bridge address only through its API. A swap moves USDT into a pool contract as often as into a router, so swaps through other pools are not named: list F is a lower bound, as RQ5 reads it.
