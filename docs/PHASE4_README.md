# Phase 4 — frozen-window feature engineering

Extract into the existing project root. Run from that directory:

    python -m unittest discover -s tests -v
    python -X utf8 build_features.py

Requires pandas and numpy; no API calls or model downloads. The script expects the ten price CSVs and Phase 3 sentiment_results.csv. It writes two feature tables, a price audit, coverage report and feature manifest. Original raw files and Phase 3 results are not changed.

## Decisions

- Fixed UTC window: 2026-11-22 18:00 through 2026-12-02 18:00. Use earlier price data only as lag warm-up. Targets must fall inside the cutoff window.
- Forecast cutoff is provider bar start + 1 hour (conservative proxy; not claimed to be exact exchange close). Target is next observed provider bar's close and fractional return, including possible overnight and holiday gaps. Overlapping labels invalidate target pairs. Review price audit before claiming exchange-calendar completeness.
- Eight trailing price features; separate source-wise counts and mean scores over previous 24 hours. No sentiment mean is imputed. Board-only posts excluded. Explicit mention is a heuristic, not human verification. No engagement metrics or future target metadata as inputs.
- Published mode assumes the retrieved text existed at its publication timestamp; retrospective experiment only. Observed mode requires recorded retrieval before cutoff as well. It can have zero useful sentiment observations; do not claim strict historical sentiment forecasting if this occurs. Vendor price revisions, article edits and data availability remain limitations.
- In Phase 5 use the explicit feature allowlist in feature_manifest.json, fit preprocessing only on training folds, split globally by cutoff time and purge training targets extending into validation. Compare persistence, price-only and price+sentiment on identical test rows. Do not shuffle.

Tests use artificial fixtures, never submitted as market evidence. Real inputs and Windows runtime remain to be verified by the user.
