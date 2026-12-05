# CWT sentiment agent — phase 1 starter

This is a development scaffold, not a finished assessment. It contains no collected posts, model, forecasts, or live test results.

## Windows setup

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
.\.venv\Scripts\python.exe probe.py check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Create API keys at https://console.apify.com/ and https://dashboard.exa.ai/. Enter them locally in `.env`, never in Git or chat.

## Live checks (may use API credits)

```powershell
.\.venv\Scripts\python.exe probe.py exa 0700.HK
.\.venv\Scripts\python.exe probe.py price 0700.HK
.\.venv\Scripts\python.exe probe.py price 005930.KS
```

Candidate actors (not yet live verified):
- https://apify.com/claude_code_reviewer/lihkg-scraper-en
- https://apify.com/hgservices/naver-stock-discussion-scraper
- https://apify.com/k-data-lab/telegram-channel-scraper

Open each actor's input page. Test one query/channel and a small record limit using the console; save the exact JSON input as a local file (no credentials). Verify pricing before running. Example command once an input file is prepared:

```powershell
.\.venv\Scripts\python.exe probe.py actor claude_code_reviewer/lihkg-scraper-en lihkg_input.json --max-charge 0.1
```

The cap is requested through Apify's API; review actor-specific pricing and platform charges separately. Only use public, permitted sources. Telegram requires identifying relevant public channels; do not treat a generic channel as a valid ticker source without checking content. Raw data stays in ignored `data/raw/`. Check published timestamps, text, source URL, engagement fields, and missing values. Do not invent unavailable follower counts or post metrics. Do not publish personal identifiers or raw content without permission.

## Next steps

1. Confirm two independently useful social sources per exchange, with coverage for all five tickers and the last ten days. Save actor input configurations and run metadata (no keys).
2. Normalize timestamps to UTC and source-specific records to a common schema. Deduplicate and check ticker relevance manually.
3. Score multilingual sentiment; validate a hand-labelled sample before choosing the scorer.
4. Define next completed one-hour bar target and align features by actual exchange session/close, using only information available by prediction cutoff. Avoid retrospective engagement counters in historical validation.
5. Evaluate persistence, price-only and sentiment-augmented models using chronological held-out dates across all assets. Report sample size, MAE, return MAE and direction accuracy. Do not fabricate missing data or inflate accuracy.
6. Create a visual report, run tests, and document actual limitations. The ten-day window is small, so conclusions are preliminary.

The project is a research exercise, not trading advice. No real trading orders are needed.
