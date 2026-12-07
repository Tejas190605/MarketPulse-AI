# MarketPulse

MarketPulse is a Python-based research prototype for next-observed-bar stock price forecasting using alternative social data, financial news and hourly market prices. It covers five Hong Kong and five South Korean equities. The objective is to test whether sentiment contributes incremental predictive information beyond price features, not to recommend trades.

## Data and pipeline

- HKEX: Tencent (0700.HK), Alibaba (9988.HK), Meituan (3690.HK), Xiaomi (1810.HK), BYD (1211.HK).
- KRX: Samsung Electronics (005930.KS), SK Hynix (000660.KS), NAVER (035420.KS), Kakao (035720.KS), Hyundai Motor (005380.KS).
- Apify actors: `claude_code_reviewer/lihkg-scraper-en`, `hgservices/naver-stock-discussion-scraper`, `lautarodelgado/telegram-channel-scraper`.
- Exa for date-filtered news; Yahoo Finance via yfinance for hourly OHLCV.
- UTC normalization, deduplication, explicit ticker/alias filtering, multilingual FLAME2 sentiment scoring, rolling price and sentiment features, expanding-window regression evaluation, Streamlit dashboard and HTML report.

## Experiments

| Experiment | UTC collection window | Eligible model rows | Test rows per model |
|---|---|---:|---:|
| Original | Nov 22 18:00 – Dec 2 18:00, 2026 | 510 | 250 |
| Refreshed | Nov 25 12:00 – Dec 5 12:00, 2026 | 445 | 185 |

Refreshed publication-time results (lower MAE is better):

| Model | Return MAE (bps) | Direction agreement (%) |
|---|---:|---:|
| Persistence | 78.07 | 7.57 |
| Ridge price | 83.02 | 41.62 |
| Ridge news | 82.87 | 44.32 |
| Ridge combined | 100.08 | 40.00 |
| Random forest combined | 84.04 | 42.70 |

Persistence has the lowest return MAE. News-enhanced Ridge has the highest directional agreement in the refreshed sample. Social sentiment did not improve overall forecasting errors. Published-mode results are retrospective; in retrieval (`observed`) mode, KRX tickers have 30 rows with retrieval-time social features, while only price-only models (`persistence` and `ridge_price`) were evaluated in that mode. The experiments overlap and are not independent replications.

## Reproduction

Tested environment: Windows PowerShell, Python 3.14.3, PyTorch CPU 2.15.0, Transformers 5.26.0, scikit-learn 1.9.1, Streamlit 1.68.0, Plotly 6.9.0 (as reported in development logs). The model is `Kenpache/flame2`; the original DistilBERT comparison is retained. Install the CPU wheel using the PyTorch index; install the remaining dependencies separately. The environment snapshot is a record of installed packages, not a cross-platform lockfile.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install transformers safetensors scikit-learn
python -m pip install -r requirements_dashboard.txt
python -m pip check
python -m unittest discover -s tests -v
```

Copy `.env.example` to `.env` locally and supply your own Apify/Exa credentials if recollecting. Do not publish them. Archived data is necessary for exact replay of this experiment; current scraper responses may differ. Raw posts and full article bodies should not be redistributed without reviewing provider terms and privacy obligations. Source code alone does not include the private dataset.

With the existing refreshed raw dataset in `refresh_dec05/data/raw` and the copied experiment scripts present:

```powershell
python -X utf8 refresh_phase7c.py run
python -m streamlit run refresh_dec05/dashboard.py
```

The report is at `refresh_dec05/reports/marketpulse_report.html`. For a collection rerun consult `PHASE7C_README.md` first; paid API calls are opt-in. Fixed windows are intentional. A historical collection cannot necessarily be reconstructed exactly from later searches.

## Quality and limitations

The refreshed pipeline scored 1,168 candidate stock-record pairs (1,033 social and 135 news). It retained 276 explicitly matched social pairs and 135 news candidates for conservative features. Both social platforms are represented per exchange, but only six of ten stocks have both and Meituan has no qualifying social records. Only five of 455 published feature rows contain both social sources. Engagement fields are incomplete; author follower counts and reposts are unavailable. Board-only records are excluded from primary features. The AI-assisted diagnostic reference set contains 49 records, of which 40 have definite relevant sentiment labels: 60% agreement with FLAME2, macro-F1 0.5436; no independent human validation. The nine-sentence smoke test is not a real-world accuracy estimate. Price levels are historical; support/resistance are recent six-bar low/high reference levels, position is not tracked. The sample is small, temporally correlated, and has limited coverage. No profitability, live accuracy or investment suitability is established.

Original Dec 2 forecast outcomes were checked retrospectively. The Dec 4 refreshed snapshot (70 model-stock rows) was verified against the Dec 7 regular-session bar (`2026-12-07T00:00:00+00:00`, 70/70 rows matched; see `evidence/verification_dec04/outcome_metrics.csv`):

| Mode | Model | Matched | Mean error (bps) | Direction agreement (%) |
|---|---|---:|---:|---:|
| published | persistence | 10 | 143.09 | 0.0 |
| published | forest_combined | 10 | 162.07 | 30.0 |
| published | ridge_combined | 10 | 162.92 | 40.0 |
| published | ridge_news | 10 | 164.91 | 30.0 |
| published | ridge_price | 10 | 167.87 | 10.0 |
| observed | persistence | 10 | 143.09 | 0.0 |
| observed | ridge_price | 10 | 167.87 | 10.0 |

Local timestamps and hashes are not independent proof of prospective forecast issuance. Provider revisions and precise bar completeness are not independently verified.

## Development and submission

The December 6 local execution reported 37/37 unit tests and 34/34 technical audit checks passing, plus six dashboard scenarios in the refreshed experiment. On December 8, `pip check` passed, 37/37 unit tests passed, 6/6 programmatic dashboard scenarios passed, and the frozen Dec 4 forecast snapshot (70 model-stock rows) was verified against the Dec 7 regular-session bar (70/70 matched). Browser gestures and downloads need manual checks. AI-assisted development and reference annotations should be disclosed accurately. API keys must never be committed; share limited, revocable credentials privately only if necessary for reviewer reproduction.


## Repository contents

This source-only review candidate excludes private raw datasets, individual text records, annotated samples, model weights and credentials. Aggregate evidence is in `evidence/`. The interactive dashboard requires local experiment data; the exact historical run cannot be reproduced from this repository alone. The original starter is credited in `docs/starter_readme.md`. The included Phase 7C instructions describe collection and replay. Review data-provider and assignment redistribution terms before sharing any report or data.
