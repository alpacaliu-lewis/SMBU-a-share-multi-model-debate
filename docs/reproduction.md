# Reproduction guide

## 1. Rebuild the study tables from saved predictions

Use a fresh checkout and Python 3.10+. Run commands from the repository root. The default path uses only the standard library. It makes no network requests and never reads a provider key.

```sh
python -m tone.replay
python -m unittest discover -v
```

The first command verifies the three CSV checksums, computes the 2020 cutoff, checks the review schedule and recomputes holdings. The graph integration test skips if LangGraph is absent. Output paths can be changed with `--out DIRECTORY`.

| Output | What to check |
|:--|:--|
| `outputs/table9.csv` | Four strategies and a difference row for three stocks per side |
| `outputs/one_per_side.csv` | Portfolio part of Table 8, one stock per side |
| `outputs/accuracy.csv` | Directional accuracy, correct calls and Brier scores by period and group |
| `outputs/daily_spreads.csv` | 732 rows, one for each of two portfolio sizes on 366 dates |
| `outputs/robustness.csv` | Optional paired uncertainty estimates and sensitivity to the best date |

The first three files should match [the reference outputs](../results/) byte for byte. If a digest fails, restore the data files from a clean checkout. The repository fixes CSV line endings to LF.

## 2. Verify the paired workflow and uncertainty estimates

Create an isolated environment, then activate it with the command for your shell.

```sh
python -m venv .venv
# macOS or Linux
source .venv/bin/activate
# Windows PowerShell alternative
# .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m tone.verify_graph
python -m tone.robustness
python -m unittest discover -v
```

The original paired graph runs locally with a recorded-response adapter. It must consume all 32,076 judgments exactly once. It verifies the decisions that the graph requests, including the 35 cases receiving two rounds. The text of the underlying articles is unnecessary for this step.

![Figure 6b. The model sees its own score, supporting passage and reason. Peers share only a passage index and reason code.](figures/evidence-exchange.png)

### Reconstruct the experiment

1. **Calibrate.** Use the higher order statistic at the 90th percentile of the 240 initial ranges. The cutoff is 10 percentage points. Use the same cutoff in both test periods.
2. **Screen.** For every twenty-stock session, compare the three integer scores. Flag a range strictly greater than 10, scores strictly on both sides of 50, or sensitivity of the top or bottom one or three holdings to omitting a single model for one stock. Calculate the union before matching returns.
3. **Review twice at most.** Each arm starts with the same private notes. The debate branch shares anonymous evidence and reasons. Each branch then retains its own history. Only a post-debate range above 10 with opposing views triggers a second round for both arms. Use the unmodified initial estimates elsewhere.
4. **Combine.** A stock with initial scores on opposite sides of 50 gets the solo result, even if the gap is small. All other reviewed stocks get the debate result. This replay uses the broad rule in Section 4.9. A separate classroom demonstration restricted the switch to wide gaps.
5. **Score direction.** The arithmetic mean must exceed 50 to predict a gain. A zero return is a non-gain. In the disagreement screen, an individual 50 counts as neutral. The Brier score averages the squared difference between probability on the unit scale and the binary gain label.
6. **Rank.** Use the final mean on the 0–100 scale rounded to eight decimals. Break ties in ascending case order. Daily spreads in bp equal 10,000 times the average return of the highest-ranked stocks less that of the lowest-ranked stocks. Use one or three stocks on each side. Pool dates with equal weight.
7. **Resample.** For each period and comparison, use 10,000 draws of paired daily differences with replacement, NumPy seed 4816. Take the 2.5th and 97.5th percentiles. The exclusion check separately drops the date with the largest positive paired difference.

![Figure 8. In the 2021 wide-range group all five direction changes after debate occurred among 18 stocks with opposing views.](figures/direction-switches.png)

### Interpretation checks

- Of 7,320 selected stock–days, 7,252 had observed returns. Review triggered for 1,651 before matching, leaving 1,636 reviewed outcomes. Cross-sectional ranks for evaluation use at least fifteen priced stocks per date. Price availability at exit is known only retrospectively.
- Both periods contributed to designing the hybrid rule. Reserve a later period before testing it prospectively. The study does not identify a causal effect of sycophancy.
- The original primary comparisons were debate versus the initial mean and versus solo review, with one stock per side. This package reports descriptive accuracy and bootstrap intervals. It does not reconstruct every exploratory appendix test or the original API budget ledger.

## 3. Prepare new inputs with independently obtained data

This optional path starts with issuer-linked Chinese news. Source workbooks, ticker alias files, quotations and original publication rights are outside the repository. Use data you are authorized to process. A new run with different coverage or model versions will have different outputs.

Supply UTF-8 JSON Lines with one record per article. Each record needs `article_id` (string), `match` (the value `code` for an unambiguous verified issuer), `code` (six digits and exchange suffix), `name`, `title`, `body` and `published_at` (local Shanghai time as YYYY-MM-DD HH:MM:SS). Resolve aliases and reject conflicting or multiple issuers upstream. Provide a sorted exchange calendar, one YYYY-MM-DD per line, with a session before and after the study period. Keep these files in an ignored private directory.

```sh
python -m tone.prepare --news private/news.jsonl --calendar private/sessions.txt --years 2024 --out private/panel
```

The output directory must be new. To exclude a previous pilot, add `--exclude private/exclusions.json` with a JSON array of records containing `uid` and `article_id`. The original 2020–21 draw excluded earlier pilot IDs. Run the 2024 draw separately and carry forward the existing calibration. The original study had no late December 2023 files.

The preparation code assigns the first eligible open, treats midnight timestamps as end of day and enforces a one-hour buffer before the 09:30 auction. It removes duplicates and market recaps, masks identifiers and selects twenty eligible stories using timestamp precision and deterministic ordering. In 2020 it keeps one calibration session per month. Excerpts contain at most 178 characters in up to three spans.

### Optional new inference

Install the graph dependencies. Use only `*.blind.json` files in the model process. Keep the private mapping and prices separate. The example below uses a caller-supplied function, so cloning this project cannot incur a bill.

```python
from tone.inference import forecast_day

# complete(model_id, messages) returns a JSON string from your authorized service.
# batch is a list of twenty dictionaries with only uid and spans.
def run_session(batch, complete):
    return forecast_day(batch, complete, cut=10)
```

See [the synthetic callback test](../tests/test_graph.py) for a runnable example without a provider. The historical IDs and exact Chinese instructions are in [prompts.py](../tone/prompts.py). Original calls used up to ten independent items per request. DeepSeek and GLM used temperature zero with thinking disabled, and Claude used the gateway’s low-effort setting. Each response row is `[position, score, evidence, reason]`. Store the initial and branch-specific results before joining prices. The same stage can require concurrent calls. Supply a thread-safe adapter and enforce a separate cost limit if using a paid service.

For new evaluation, align adjusted opens on the entry and next exchange session, require positive prices and positive volume on both dates, and compute exit open divided by entry open minus one. Use the schemas in the [data dictionary](../data/README.md) in a separate directory. Generate a fresh checksum manifest for that directory and evaluate it from the project root.

```python
from hashlib import sha256
from pathlib import Path
from tone.replay import reconstruct, portfolios

folder = Path("private/evaluation")
files = ["calibration.csv", "judgments.csv", "outcomes.csv"]
manifest = "".join(f"{sha256((folder / f).read_bytes()).hexdigest()}  {f}\n" for f in files)
(folder / "SHA256SUMS").write_text(manifest, encoding="ascii")
threshold, panel = reconstruct(folder)
daily = list(portfolios(panel))
```

The CLI tables and reference tests target the released study years. Provider authentication, historical vendor ingestion and raw-price acquisition remain outside this public release.
