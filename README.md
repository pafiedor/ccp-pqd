# ccp-pqd

Builds a point-in-time panel from the public quantitative disclosures of 17 European central counterparties
(CCPs): it fetches the quarterly files, parses their differing layouts, and tracks revisions.

## What the disclosures are

Under the CPMI-IOSCO *Public quantitative disclosure standards for central counterparties* (2015), each CCP
publishes about two hundred fields every quarter: default resources, margin held and called, collateral,
liquidity, concentration, and more. The fields are common. The files are not: each CCP has its own layout,
its own way of writing dates and numbers, its own file naming, and its own habit of revising earlier
quarters. This package turns them into one table.

## Coverage

The 15 CCPs authorised in the EU and the two UK CCPs recognised as Tier 2. Quarters held as of December 2026:

| id | CCP | Country | First | Last | Quarters | Gaps | Fetch |
|---|---|---|---|---|---|---|---|
| `nasdaq_clearing` | Nasdaq Clearing AB | SE | 2021Q2 | 2026Q2 | 21 |  | by hand |
| `cboe_clear_europe` | Cboe Clear Europe N.V. | NL | 2015Q3 | 2026Q3 | 45 |  | automated |
| `kdpw_ccp` | KDPW_CCP | PL | 2020Q1 | 2026Q3 | 27 |  | automated |
| `eurex_clearing` | Eurex Clearing AG | DE | 2015Q3 | 2026Q3 | 45 |  | automated |
| `euronext_clearing` | Cassa di Compensazione e Garanzia (Euronext Clearing) | IT | 2017Q1 | 2026Q3 | 39 |  | automated |
| `lch_sa` | LCH SA | FR | 2019Q2 | 2026Q3 | 30 |  | automated |
| `ecc` | European Commodity Clearing AG | DE | 2020Q1 | 2026Q3 | 16 | 2020Q2 to 2022Q4 | automated |
| `keler_ccp` | KELER CCP | HU | 2016Q2 | 2025Q1 | 36 |  | automated |
| `ccp_austria` | CCP Austria (CCP.A) | AT | 2017Q1 | 2026Q2 | 38 |  | refuses identified clients (HTTP 403); download by hand |
| `bme_clearing` | BME Clearing | ES | 2015Q2 | 2026Q3 | 46 |  | by hand |
| `omiclear` | OMIClear - C.C. S.A. | PT | 2015Q3 | 2026Q2 | 44 |  | automated |
| `ice_clear_nl` | ICE Clear Netherlands B.V. | NL | 2024Q1 | 2026Q3 | 11 |  | automated (address pattern) |
| `euronext_clearing_athens` | Euronext Clearing Athens (ex-AthexClear) | GR | 2018Q1 | 2026Q3 | 35 |  | automated |
| `skdd_ccp` | SKDD-CCP Smart Clear | HR | 2022Q1 | 2026Q2 | 18 |  | by hand |
| `ccp_ro` | CCP.RO Bucharest | RO |  |  | 0 |  | nothing published yet |
| `lch_ltd` | LCH Ltd | UK | 2020Q1 | 2026Q3 | 27 |  | automated |
| `ice_clear_europe` | ICE Clear Europe | UK | 2016Q4 | 2026Q3 | 40 |  | automated (address pattern) |

"Gaps" are quarters missing between the first and the last. The figures come from `manifest/coverage.csv`.

## The point-in-time design

A disclosure file often carries earlier quarters as history, and CCPs restate. So every row has two
periods: `quarter`, the quarter the value describes, and `vintage`, the publication it came from. Three
selections follow:

| Column | Meaning | Use it for |
|---|---|---|
| `pit` | the row comes from the earliest publication that reports that CCP and quarter | a panel with no look-ahead |
| `latest` | the row comes from the most recent publication | the best current estimate, restatements included |
| `as_published` | `quarter == vintage` | reproducing a figure as printed in its own file |

```python
import pandas as pd

panel = pd.read_parquet("data/pqd_long.parquet")
im = panel[(panel.field == "6.1.1") & panel.pit]          # initial margin, as first known

# values that were later restated: compare the first and the latest publication of each series
series = ["ccp_id", "quarter", "field", "report_level_id", "description", "currency"]
first = panel[panel.pit].groupby(series, dropna=False).value_num.sum()
last = panel[panel.latest].groupby(series, dropna=False).value_num.sum()
restated = (last - first).dropna()[lambda change: change != 0]
```

Each repair the build makes to a date is recorded on the row, in `quarter_src` and `vintage_src`, so the
rows it touched can be listed and checked.

## Install and run

```sh
pip install -e .
mkdir work && cd work

ccp-pqd fetch                 # download every file not yet in raw/
ccp-pqd build                 # write data/pqd_long.parquet and data/pqd_revisions.parquet
ccp-pqd coverage              # quarters held per CCP
ccp-pqd flags                 # write data/quality_flags.csv
ccp-pqd verify --manifest ../manifest/files.csv
```

`build` ends with a summary: the files it could not read, and the rows it skipped for want of a usable
report date. `inventory/files.csv` lists every file it looked at and the sheets it recognised.

`fetch --recheck` downloads files again and names any that changed at the source. The old file is kept and
the new one is saved beside it; in the panel the original stays `pit` and the newest copy becomes `latest`. `ccp-pqd panel total-im --fx rates.csv` builds a worked example, total
initial margin per CCP and quarter in euro, from the ECB's daily reference rates.

The client identifies itself as `ccp-pqd/<version>` with this repository's address. Set
`CCP_PQD_USER_AGENT` to replace that with a string carrying your own contact. It does not pretend to be a browser, and where a site turns
it away the table above says so.

## What `verify` tells you

`manifest/files.csv` lists the 470 source files this project read: name, size, SHA-256, and for downloaded files
the address and time. `verify` compares your `raw/` folder with it:

- `match`: you have the same file.
- `mismatch`: the content differs. The CCP has changed the file since, or the download is damaged.
- `missing`: listed here, not in your folder. Some files can no longer be fetched (see below).
- `extra`: in your folder, not listed. Usually a newer quarter.

## Known problems in the published files

The build handles each of these; the table is here so that nobody has to find them twice.

| CCP | Problem | Handling |
|---|---|---|
| KELER CCP | The file named 2024-Q1 mostly reports 2024Q2 | Vintage taken from the file's most common quarter |
| KELER CCP | Nothing published after 2025Q1 (checked October 2026) | Coverage ends there |
| OMIClear | The 2022Q2 file dates its rows 2020-06-30 | Re-dated to the file's period |
| BME Clearing | One sheet of the 2020Q4 file is dated 2021-12-31 | Re-dated to the file's period |
| Cboe Clear Europe | Section 4 of the March 2020 file is dated 2021-03-31 | Re-dated to the file's period |
| Cboe Clear Europe | Early files hold instrument-level rows in section 23, about ten thousand per field | Kept; aggregate before use |
| Cboe, Euronext Clearing, BME | Early quarters survive only as history in later files | `pit` takes them from the earliest file that has them |
| Euronext Clearing | 2022Q1 and 2022Q2 were served under one undated filename | Both kept, collected by hand |
| Euronext Clearing | Some early files state no reporting period that can be read, in the filename or in the rows | Rows kept with no quarter; they are in neither `pit` nor `latest` |
| KDPW_CCP | Decimal commas from 2025Q4 | Read as numbers |
| CCP Austria | Annual workbooks; from 2025 one per market, sharing one identifier | `file_segment` tells them apart |
| Eurex Clearing | 2015 and 2016 files tag each clearing service as the CCP | The entity row is used for totals |
| ICE Clear Europe, ICE Clear Netherlands | Per-section CSV files and a workbook with the same content | CSV files used, workbook ignored |
| BME Clearing | From 2023Q4 the report level sits in the identifier column of section 4.3 | Flagged `multi_value` |
| All | The report level is written a dozen ways | `level_norm` gives one vocabulary |

## What is not included, and why

- **Disclosure values.** The repository ships the code and the file manifest, not the panel. Each CCP
  publishes under its own terms, and those have not been checked for redistribution.
- **The source files.** Same reason. Most can be fetched with `ccp-pqd fetch`.
- **Files that can no longer be fetched.** Files a CCP has replaced, quarters that have left its page, and
  files collected by hand are in the manifest with their hashes but cannot be rebuilt from a fresh download.
- **ECC, 2020 to 2022.** Published as PDF only, with items that do not map one-to-one to the standard fields.
- **CCPs outside the 17.**

## Tests

```sh
pip install -e ".[dev]"
pytest
```

The tests build small synthetic workbooks, one for each quirk above; no CCP file is used. A further test,
run locally against the real files, checks that a build reproduces a stored reference panel row for row.

## Licence and citation

Code: MIT. The files in `manifest/`: CC BY 4.0. The disclosures themselves belong to the CCPs that publish
them.

Paweł Fiedor, *ccp-pqd: a point-in-time panel of CCP public quantitative disclosures*, 2026,
https://github.com/pafiedor/ccp-pqd
