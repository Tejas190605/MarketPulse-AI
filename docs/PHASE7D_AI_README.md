# Phase 7D AI-assisted review

Extract into the cwt_starter project root. Run `python -X utf8 evaluate_ai_review.py`.

The included reference CSV contains 49 AI-assisted annotations; the existing independent-human review directory is untouched. The evaluation uses the existing refresh_dec05/data/processed/sentiment_results.csv and writes reports to refresh_dec05/reports/quality_review_ai.

The human_* field names are retained for compatibility only. These annotations are not human ground truth and the scores measure agreement, not independently validated accuracy.
