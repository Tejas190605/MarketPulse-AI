# Phase 6 — Dashboard and visual report

Run from the existing project directory, after Phases 3–5.

```powershell
python -m pip install -r requirements_dashboard.txt
python -m pip check
python -m unittest discover -s tests -v
python generate_report.py
python -m streamlit run dashboard.py
```

The HTML report at `reports/marketpulse_report.html` embeds Plotly JavaScript and can be opened offline. `reports/market_rankings.csv` holds the market overview. The dashboard reads existing CSVs; it does not call APIs or retrain models. No fabricated demonstration data are included. Five report tests use temporary synthetic fixtures only. The Streamlit runtime itself was not tested in the packaging environment.

## Decisions

- Display the published retrospective combined Ridge forecasts by default for demonstration, **not** because the model won. Compare all models and show the observed mode's price-only evaluation separately.
- Rank each exchange by explicit-match social stock-record pairs or mean social sentiment; missing scores remain missing. These rankings cover the full frozen collection and may include posts published after the final price cutoff. They are not features used for that historical forecast.
- Reference support/resistance = minimum low / maximum high of last six available bars. No actual positions or recommendations; position is not tracked. Sentiment direction thresholds +/-0.05 are descriptive only.
- Forecast direction comes from predicted return, independently of sentiment direction. Prices are historical snapshots and denominated in the ticker's currency.
- Charts plot each asset separately. Cross-exchange model errors use return basis points. Three-way direction agreement includes flat returns; persistence predicts only flat.
- No raw posts, author identifiers or tokens are embedded in the report. Do not commit `.env`, raw scraped posts, local caches or unrestricted credentials.

## Remaining before submission

Refresh collection window, improve Hong Kong coverage and second social-source coverage, independently review sentiment/relevance, verify historical snapshot outcomes against later bars (do not overwrite the original experiment), inspect provider calendar/bar timing, and record the limitations. The results do not establish predictive or trading value of sentiment. Preserve the retrospective versus observed distinction. Confirm reproducibility, actor IDs and safe credential-sharing arrangements with the employer.

References: https://docs.streamlit.io/develop/api-reference/charts/st.plotly_chart ; https://docs.streamlit.io/develop/api-reference/widgets/st.download_button ; https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html
