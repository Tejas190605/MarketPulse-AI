"""Read-only Streamlit dashboard for the historical MarketPulse experiment."""
from pathlib import Path
import streamlit as st
from report_data import load,rank_market,sort_rank,overall,display_table,LIMITATIONS,MODEL_NAMES
from report_charts import error_chart,direction_chart,mentions_chart,sentiment_chart,price_chart

st.set_page_config(page_title='MarketPulse',layout='wide')
st.title('MarketPulse')
st.caption('HKEX / KRX · sentiment research and next-bar price prediction')
st.warning('Historical data snapshot — not live prices. Retrospective sentiment results and unverified forecast snapshots.')
try:
    data=load(Path(__file__).resolve().parent)
except (OSError,ValueError) as e:
    st.error(f'Could not load Phase 3–5 outputs: {e}'); st.stop()
mode=st.sidebar.radio('Availability mode',['published','observed'],format_func=lambda x:'Publication time (retrospective)' if x=='published' else 'Retrieval time (price-only evaluation)')
choices=list(MODEL_NAMES) if mode=='published' else ['persistence','ridge_price']
model=st.sidebar.selectbox('Forecast / chart model',choices,index=choices.index('ridge_combined') if 'ridge_combined' in choices else 1,format_func=MODEL_NAMES.get)
exchange=st.sidebar.selectbox('Exchange',['Both','HKEX','KRX'])
rank=rank_market(data,model,mode)
metrics=overall(data,mode)
if metrics.empty:
    st.error('No backtest results for selected mode'); st.stop()
view=rank if exchange=='Both' else rank[rank.exchange.eq(exchange)]
columns=st.columns(4)
columns[0].metric('Assets in view',len(view))
columns[1].metric('Evaluated rows / model',int(metrics.iloc[0].n))
columns[2].metric('Lowest MAE (bps)',f'{metrics.return_mae_bps.min():.2f}')
columns[3].metric('Best directional agreement',f'{metrics.direction_accuracy_pct.max():.1f}%')
st.caption('Evaluation cards are pooled across both exchanges, irrespective of exchange filter.')
market,backtest,coverage,method=st.tabs(['Market overview','Model evaluation','Data coverage','Method & limitations'])
with market:
    st.subheader('Market rankings')
    st.caption('Sentiment rankings describe the frozen collection; they may include posts after the last price cutoff. Scores are missing when there are no matches. Support / resistance = lowest low / highest high of last six bars. Position is not tracked.')
    by=st.radio('Rank by',['mentions','sentiment'],horizontal=True,format_func=lambda x:'Social mentions' if x=='mentions' else 'Social sentiment')
    ranked=sort_rank(view,by)
    st.dataframe(display_table(ranked),hide_index=True)
    st.download_button('Download market rankings CSV',ranked.to_csv(index=False),'market_rankings.csv','text/csv')
    a,b=st.columns(2)
    a.plotly_chart(mentions_chart(view),key='mentions')
    b.plotly_chart(sentiment_chart(view),key='sentiment')
    ticker=st.selectbox('Asset',ranked.ticker.tolist(),format_func=lambda t:f'{t} · {ranked.loc[ranked.ticker.eq(t),"asset"].iloc[0]}')
    st.plotly_chart(price_chart(data,ticker,model,mode),key='prices')
with backtest:
    st.subheader('Out-of-sample results')
    scope=st.selectbox('Evaluation subset',['all','social_present','news_present','next_gap_1h','next_gap_gt_1h'])
    m=overall(data,mode,scope)
    if m.empty: st.info('No observations in this subset.')
    else:
        st.dataframe(display_table(m[['model','n','return_mae_bps','return_rmse_bps','direction_accuracy_pct','price_mape_pct']]),hide_index=True)
        a,b=st.columns(2)
        a.plotly_chart(error_chart(data,mode,scope),key='error')
        b.plotly_chart(direction_chart(data,mode,scope),key='direction')
    st.caption('Persistence predicts zero change; exact three-way sign agreement counts only flat outcomes as correct. MAE is in basis points, not currency. No pooling HKD/KRW absolute errors.')
    st.subheader('Chronological folds'); st.dataframe(data['backtest_folds'][data['backtest_folds']['mode'].eq(mode)],hide_index=True)
with coverage:
    st.subheader('Feature availability'); c=data['feature_coverage']; c=c[c['mode'].eq(mode)&c.ticker.isin(view.ticker)]
    st.dataframe(c,hide_index=True)
    st.write(f"Social-covered model rows: {int(c.rows_with_social.sum())}. Two-source model rows: {int(c.rows_with_two_social_sources.sum())}.")
    st.caption('Record counts are not evidence of ten-day or two-source coverage. No missing sentiment is labelled neutral.')
with method:
    for item in LIMITATIONS: st.markdown('- '+item)
    st.markdown('**Reproduction:** run the Phase 3, 4 and 5 scripts, then `python generate_report.py`.')
    report=Path(__file__).resolve().parent/'reports/marketpulse_report.html'
    if report.exists(): st.download_button('Download standalone HTML report',report.read_bytes(),'marketpulse_report.html','text/html')
