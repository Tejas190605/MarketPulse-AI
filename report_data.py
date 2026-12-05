"""Read Phase 3–5 outputs and prepare a descriptive, historical report."""
from pathlib import Path
import pandas as pd
import numpy as np

NAMES = {'0700.HK':'Tencent','9988.HK':'Alibaba','3690.HK':'Meituan','1810.HK':'Xiaomi','1211.HK':'BYD','005930.KS':'Samsung Electronics','000660.KS':'SK Hynix','035420.KS':'NAVER','035720.KS':'Kakao','005380.KS':'Hyundai Motor'}
FILES = ['features_published','sentiment_results','backtest_predictions','backtest_metrics','backtest_folds','forecast_snapshot','feature_coverage']
MODEL_NAMES={'persistence':'Persistence','ridge_price':'Ridge / price','ridge_news':'Ridge / news','ridge_combined':'Ridge / combined','forest_combined':'Random forest / combined'}
SOCIAL=['LIHKG','Naver','Telegram']
LIMITATIONS=[
    'Historical research snapshot, not live prices or actionable trading signals. Snapshot outcomes have not yet been verified against a later download.',
    'Published mode is retrospective: publication time does not prove the content was available unchanged at the historical cutoff.',
    'Observed-mode results are price-only. The frozen sample has limited social coverage; two-source coverage must be reported rather than assumed.',
    'Explicit stock matches are heuristic, not human-verified. Board-only records are excluded from rankings. Sentiment is not a price direction or a position.',
    'Support/resistance are simple recent low/high reference levels, not validated technical signals. The next observed provider bar may follow an overnight or session gap.',
    'Four historical test dates and correlated observations are insufficient to establish generalization or profitability. No transactions, holdings or trading costs are modeled.'
]

def load(root=Path('.')):
    out=Path(root)/'data/processed'
    return {name:pd.read_csv(out/f'{name}.csv',dtype={'ticker':str,'record_id':str}) for name in FILES}

def rank_market(data, model='ridge_combined', mode='published'):
    features=data['features_published'].copy()
    features['cutoff_utc']=pd.to_datetime(features.cutoff_utc,utc=True,format='mixed')
    events=data['sentiment_results'].copy()
    events['published_at_utc']=pd.to_datetime(events.published_at_utc,utc=True,errors='coerce',format='mixed')
    events=events[events.match_type.eq('explicit_mention') & events.sentiment_score.between(-1,1)]
    events=events.drop_duplicates(['ticker','source','record_id'])
    snapshots=data['forecast_snapshot']; snapshots=snapshots[(snapshots.model==model)&(snapshots['mode']==mode)]
    if snapshots.duplicated('ticker').any(): raise ValueError('Duplicate forecast ticker')
    rows=[]
    for ticker,g in features.groupby('ticker'):
        g=g.sort_values('cutoff_utc'); last=g.iloc[-1]; window=g.tail(6)
        # Counts describe the frozen collection, not the earlier prediction cutoff.
        s=events[events.ticker.eq(ticker)&events.source.isin(SOCIAL)]
        news=events[events.ticker.eq(ticker)&events.source.eq('Exa')]
        snap=snapshots[snapshots.ticker.eq(ticker)]
        pred=snap.iloc[0] if len(snap) else None
        if pred is not None and (pd.to_datetime(pred.as_of_utc,utc=True)!=last.cutoff_utc or not np.isclose(pred.current_close,last.Close)):
            raise ValueError(f'Forecast and feature snapshot mismatch: {ticker}')
        ret=float(pred.predicted_return) if pred is not None else np.nan
        score=s.sentiment_score.mean() if len(s) else np.nan
        rows.append(dict(ticker=ticker,asset=NAMES.get(ticker,ticker),exchange='HKEX' if ticker.endswith('.HK') else 'KRX',currency='HKD' if ticker.endswith('.HK') else 'KRW',as_of_utc=last.cutoff_utc.isoformat(),current_close=float(last.Close),social_mentions=len(s),social_sources=s.source.nunique(),social_sentiment=score,news_mentions=len(news),news_sentiment=news.sentiment_score.mean() if len(news) else np.nan,sentiment_direction='Unavailable' if pd.isna(score) else ('Positive' if score>0.05 else 'Negative' if score< -0.05 else 'Mixed/neutral'),predicted_close=float(pred.predicted_close) if pred is not None else np.nan,predicted_change_pct=ret*100,forecast_direction='Unavailable' if pd.isna(ret) else ('Up' if ret>1e-12 else 'Down' if ret< -1e-12 else 'Flat'),support=float(window.Low.min()),resistance=float(window.High.max()),position='Not tracked'))
    return sort_rank(pd.DataFrame(rows),'mentions')

def sort_rank(frame, by):
    keys=['social_mentions','social_sentiment'] if by=='mentions' else ['social_sentiment','social_mentions']
    return frame.sort_values(['exchange',*keys,'ticker'],ascending=[True,False,False,True],na_position='last').reset_index(drop=True)

def overall(data,mode='published',scope='all'):
    d=data['backtest_metrics']; return d[(d['mode']==mode)&(d.scope==scope)].sort_values('return_mae_bps')

def prediction_series(data,ticker,model,mode):
    d=data['backtest_predictions']; g=d[(d.ticker==ticker)&(d.model==model)&(d['mode']==mode)].copy()
    g['target_cutoff_utc']=pd.to_datetime(g.target_cutoff_utc,utc=True,format='mixed')
    return g.sort_values('target_cutoff_utc')

def display_table(df):
    return df.copy().round(4)
