# Phase 7A — Verification checkpoint

Preserve the original Dec 2 research window and Dec 5 generated predictions. These are retrospective estimates, even when compared with Dec 3 realized bars; no forecasts were issued prospectively on Dec 2.

From the existing project root:

1. `python -m unittest discover -s tests -v` (expected 34 tests if all preceding 27 remain unchanged).
2. `python -X utf8 check_dashboard.py` (six AppTest scenarios; requires local Streamlit; browser downloads and Plotly gestures still need manual testing).
3. `python -X utf8 audit_submission_coverage.py` (no API calls; produces `data/processed/submission_source_audit.csv`).
4. `python -X utf8 verify_forecasts.py --download` (Yahoo Finance request only, not Apify/Exa). Stores a frozen forecast copy, separate follow-up prices, retrieval timestamps and hashes under `verification_dec02/`. Does not overwrite original pipeline outputs. Subsequent execution without `--download` uses existing files. An anchor price mismatch, overlapping next bar, missing data, or unexpected next bar time is not scored. Expected first subsequent regular provider bar is Dec 3 01:30 UTC (HK) or 00:00 UTC (KR); if the provider returns something else, inspect rather than silently substitute. No provider calendar or data revision guarantee. Outcome metrics only include matched rows, so compare models on the same matched tickers.

Remaining: refresh data in a separate work directory or versioned run, improve social coverage, independently review labels/relevance, audit missing author engagement information, produce README and repository, and securely share limited/revocable API access if required. Never commit `.env`, tokens, raw author identifiers or restricted source content. Check data provider redistribution terms before publishing any data. Do not upload the browser-saved Streamlit HTML as the application.

Seven offline synthetic outcome tests passed during package preparation. Actual Yahoo downloads and Streamlit AppTest execution are not verified here; run them locally. Existing report remains labelled unverified until outcomes are checked and documentation updated.
