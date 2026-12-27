# Research inputs

These files are a numerical extract of an A-share forecasting study. Our team linked company news to issuers with CNINFO aliases and measured adjusted open-to-open returns using Tonghuashun Fuyao. We constructed a stock–day sample from available news records because we lacked access to the original ChinaScope SmarTag corpus.

| File | Rows | Fields |
|:--|--:|:--|
| [calibration.csv](calibration.csv) | 240 | Initial integer scores from 12 sessions in 2020. No future outcomes. |
| [judgments.csv](judgments.csv) | 32,076 | One model, case, branch and round per row. No news text or outcome. |
| [outcomes.csv](outcomes.csv) | 7,320 | Anonymous case key, timing indicator and derived decimal return. |
| [SHA256SUMS](SHA256SUMS) | 3 | Integrity checks for the CSV files, UTF-8 with LF endings. |

## Field definitions

- `case` joins a trading date (YYYYMMDD) and a within-day ordinal (01–20). The ordinal preserves the tie-break order of the original run, without publishing security or source identifiers. It is not a persistent firm identity.
- `step` is 0 at the initial read, 1 at first review and 2 at final review. `arm` is initial, solo or peer. Hybrid uses archived scores and creates no new judgments.
- `model` is DS, GLM or Haiku. See [the model identifiers](../tone/prompts.py). `score` is an integer probability in percentage points.
- `evidence` is a one-based position within a masked excerpt. `reason` is one of twelve financial categories below. The mapping cannot recover the original passages.
- `date_only` equals 1 for conservative end-of-day treatment of midnight timestamps. `return` is the derived open-to-open change rounded to twelve decimal places. A blank denotes a missing pair (61 in 2021, 7 in 2024). Never replace blanks with zero.

| Code | Interpretation | Code | Interpretation |
|--:|:--|--:|:--|
| 1 | Earnings or orders improve | 7 | Risk diminishes |
| 2 | Earnings or demand weaken | 8 | One-off effect or low base |
| 3 | Financing or selling pressure | 9 | News may be priced in |
| 4 | Buybacks, shareholder purchases or dividends | 10 | Insufficient evidence |
| 5 | Contract pending or plan only | 11 | Capacity expansion or technology |
| 6 | Risk or regulatory pressure | 12 | Other |

The figures and derived research records accompany this analysis for reproducibility. The software license covers code only. No rights to underlying third-party news, vendor data or services are granted here. Case keys omit direct identifiers, but dates and returns may still allow linkage to external market data.
