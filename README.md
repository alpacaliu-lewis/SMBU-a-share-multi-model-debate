# Does multi-model debate improve stock return forecasts?

[中文说明](README.zh-CN.md) · [Reproduction guide](docs/reproduction.md) · [Data dictionary](data/README.md) · [Results](results/)

Three language models read the same Chinese A-share news. Should they compare evidence before revising a forecast, or take a second look independently?

We tested both approaches on the **same stories, with the same number of review rounds**. Debate produced eight more correct calls than solo review when at least one model was neutral and no two models took opposite sides. When bullish and bearish views coexisted, solo review produced three more correct calls. We used this distinction to build a hybrid rule and replayed the portfolio rankings.

## Portfolio result

**Table 9. Average daily gross long–short spread, in basis points, with three stocks per side.** We rank by mean probability of a gain, buy the top three and short the bottom three at equal weights within each side. Each session gets one vote in the combined mean.

| Strategy | 2021 | 2024¹ | Combined |
|:--|--:|--:|--:|
| Initial Prediction | 30.60 | 15.98 | 25.69 |
| Solo Review | 37.37 | 15.73 | 30.10 |
| Multi-Model Debate | 35.50 | 20.30 | 30.39 |
| **Hybrid Review** | **38.41** | **21.45** | **32.71** |
| **Hybrid gain over initial ranking** | **+7.81** | **+5.47** | **+7.02** |

¹ The sample includes 243 sessions in 2021 and 123 from 2 January to 8 July 2024. All changes use unrounded daily observations. [Table 9 CSV](results/table9.csv)

The hybrid rule led both alternatives in each period for this portfolio. Removing each period’s single largest improvement still left gains of 5.71 and 2.48 bp per day. The paired 95% bootstrap intervals for the full-period gains were [−8.10, +23.42] and [−15.87, +26.12] bp. Both include zero.

**What changes with portfolio size?** The original primary comparison used [one stock per side](results/one_per_side.csv). Hybrid review gained 7.77 bp over the initial ranking in 2021 and lost 3.83 bp in 2024. We developed the hybrid rule after reviewing both samples. The three-stock result is an exploratory robustness finding. Gross spreads exclude transaction costs, borrowing costs and trading constraints.

## Run it locally

Python 3.10 or later is sufficient for the core analysis. No API key, original articles, paid service or third-party Python package is required.

```bash
git clone https://github.com/alpacaliu-lewis/SMBU-a-share-multi-model-debate.git
cd SMBU-a-share-multi-model-debate
python -m tone.replay
python -m unittest discover -v
```

The replay checks file digests, calibrates the threshold on 2020 judgments, reconstructs both review branches, joins outcomes and writes CSVs to `outputs/`. Compare them with the [reference results](results/). Expect **10 pp**, **7,320 stock–days**, **366 sessions** and **+7.02 bp** in the final cell.

For the original LangGraph routing and the paired bootstrap, install the optional packages in a virtual environment:

```bash
python -m pip install -r requirements.txt
python -m tone.verify_graph
python -m tone.robustness
```

The graph check consumes 32,076 saved judgments without contacting a model. See the [full guide](docs/reproduction.md) for a fresh run with your own data, the experimental controls and expected outputs.

## How the models review news

![Figure 6a. Independent estimates, review triggers, matched review branches and the hybrid rule.](docs/figures/review-workflow.png)

DeepSeek, GLM and Claude estimate the probability that the next adjusted open exceeds the entry open. A model returns a score from 0 to 100, a passage number and a financial reason code. We flag a stock if **any** of these conditions holds:

- The range exceeds 10 percentage points, the upper 90th percentile on 240 observations from 2020.
- At least one score is below 50 and another is above 50.
- Omitting one model for this stock changes the membership of the top or bottom one or three names.

Solo review gives each model its own note. Debate also shares anonymous evidence references and reason codes, keeping peers’ scores private. A second round runs in **both** arms only when debate still shows a wide range and opposing directions. The experiment stops after two rounds.

The hybrid rule uses the solo forecast for any flagged stock with opposing initial views and debate for the other flagged stocks. All other stocks retain their initial scores. Applying the rule requires no extra inference.

## Where the additional correct calls came from

| Initial views among reviewed stocks | Cases with returns | Solo correct | Debate correct | Debate minus solo |
|:--|--:|--:|--:|--:|
| All three strictly on one side | 1,207 | 618 | 618 | 0 |
| Neutral present, no opposition | 308 | 149 | 157 | +8 |
| Opposing directions | 121 | 67 | 64 | −3 |
| **All reviewed** | **1,636** | **834** | **839** | **+5** |

Hybrid review got **842 of 1,636** directions right (51.47%), compared with 829 initial calls (50.67%). In the neutral subgroup, debate improved on solo review from 48.38% to 50.97%. The figure below narrows the sample to stocks whose rankings depended on one reader. All eight additional correct calls arose in its neutral, rank-only subgroup. [Accuracy and Brier scores](results/accuracy.csv)

![Figure 12b. Rank-sensitive cases split by the initial configuration and year.](docs/figures/corrections.png)

## Data and scope

We adapted the forecasting task in Tan, Wu and Zhang (2024), *Large Language Models and Return Prediction in China*. We built our own news-to-stock panel from available Chinese news records, issuer aliases and adjusted opens. The original study used a different commercial news source and trained prediction models. Our study uses direct probability judgments and adds a controlled comparison of review methods.

![Figure 2. From raw articles to selected stock-days and matched outcomes.](docs/figures/sample.png)

The [public inputs](data/) contain de-identified model judgments, evidence indices, reason codes and derived outcomes. The original articles, security identifiers, raw price records, private account details and student records stay outside this repository. The public package supports numerical replication from archived model output. Independent verification of article content and fresh inference require separately obtained data.

The assignment of review methods uses forecasts alone. Return availability affects the retrospective portfolio universe, and historical model memory remains possible. The evidence cannot establish that models changed their minds because of sycophancy.

## Repository map

| Location | Purpose |
|:--|:--|
| [tone/prepare.py](tone/prepare.py) and [preprocess.py](tone/preprocess.py) | Timing, deduplication, masking and daily selection for locally supplied records |
| [tone/prompts.py](tone/prompts.py) | Original Chinese prompts, private message construction and output validation |
| [tone/graph.py](tone/graph.py) and [inference.py](tone/inference.py) | LangGraph workflow and optional model callback |
| [tone/screen.py](tone/screen.py) and [replay.py](tone/replay.py) | Triggers, archived forecasts, hybrid selection, rankings and portfolio results |
| [tone/robustness.py](tone/robustness.py) | Paired resampling and influential-day checks |
| [tests/](tests/) | Threshold, leakage, routing and numerical regression tests |
| [docs/](docs/) | Replication instructions and original report figures |

The [MIT license](LICENSE) applies to the source code. See [data provenance](data/README.md) for the scope of the research materials.
