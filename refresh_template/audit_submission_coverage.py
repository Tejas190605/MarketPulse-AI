"""Audit explicit sentiment candidates and missing engagement fields, no network calls."""
from pathlib import Path
import pandas as pd

if __name__=='__main__':
    p=Path('data/processed'); d=pd.read_csv(p/'sentiment_results.csv',dtype={'record_id':str})
    d=d[d.match_type.eq('explicit_mention')].drop_duplicates(['ticker','source','record_id']).copy()
    d['day_utc']=pd.to_datetime(d.published_at_utc,utc=True,errors='coerce',format='mixed').dt.date
    d['exchange']=d.ticker.map(lambda t:'HKEX' if t.endswith('.HK') else 'KRX')
    social=d[d.source.isin(['LIHKG','Naver','Telegram'])]
    rows=[]
    for ticker in sorted(d.ticker.unique()):
        for source in (['LIHKG','Telegram'] if ticker.endswith('.HK') else ['Naver','Telegram']):
            g=social[(social.ticker==ticker)&(social.source==source)]
            rows.append(dict(ticker=ticker,source=source,records=len(g),utc_days=g.day_utc.nunique(),first_day=g.day_utc.min() if not g.empty else None,last_day=g.day_utc.max() if not g.empty else None,body_records=int(g.text_type.isin(['post','message']).sum()) if 'text_type' in g else None,**{f'{k}_present':int(g[k].notna().sum()) if k in g else 0 for k in ['likes','views','reposts','author_followers']}))
    coverage=pd.DataFrame(rows); coverage.to_csv(p/'submission_source_audit.csv',index=False)
    print(coverage.to_string(index=False)); print('\nExchange-level matched source counts:'); print(social.groupby(['exchange','source']).size().to_string())
    print('\nCounts are heuristic stock-record pairs, not manually verified opinions. Missing counts do not imply zero engagement.')
