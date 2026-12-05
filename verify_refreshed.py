"""Check frozen Dec 4 estimates against a later provider download, not a live test."""
import argparse
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd

TICKERS = ['0700.HK','9988.HK','3690.HK','1810.HK','1211.HK','005930.KS','000660.KS','035420.KS','035720.KS','005380.KS']

def utc(value):
    return pd.to_datetime(value, utc=True)

def check_one(row, prices):
    cutoff = utc(row['as_of_utc']); anchor = cutoff - pd.Timedelta(hours=1)
    current = float(row['current_close']); pred = float(row['predicted_close'])
    result = dict(row, currency='HKD' if row['ticker'].endswith('.HK') else 'KRW',
                  outcome_status='unverified', next_bar_start_utc=None, actual_close=None,
                  actual_return=None, absolute_error_bps=None, direction_match=None)
    if not np.isfinite([current,pred]).all() or min(current,pred)<=0:
        raise ValueError('Invalid snapshot price')
    if not np.isclose(pred/current-1,float(row['predicted_return']),atol=1e-10):
        raise ValueError('Snapshot return mismatch')
    p=prices.copy(); p['bar_start_utc']=pd.to_datetime(p.bar_start_utc,utc=True,errors='coerce'); p['Close']=pd.to_numeric(p.Close,errors='coerce')
    if p.empty or p.bar_start_utc.isna().any() or p.bar_start_utc.duplicated().any() or not np.isfinite(p.Close).all() or (p.Close<=0).any():
        return dict(result,outcome_status='invalid_provider_data')
    a=p[p.bar_start_utc.eq(anchor)]
    if len(a)!=1: return dict(result,outcome_status='anchor_missing')
    if not np.isclose(a.Close.iloc[0],current,rtol=1e-6,atol=1e-6): return dict(result,outcome_status='anchor_price_changed')
    after=p[p.bar_start_utc.gt(anchor)].sort_values('bar_start_utc')
    if after.empty: return dict(result,outcome_status='next_bar_missing')
    nxt=after.iloc[0]; start=nxt.bar_start_utc
    if start<cutoff: return dict(result,outcome_status='overlapping_next_bar')
    # This check is specific to the frozen Dec 4 session-ending snapshots.
    # Do not silently substitute a later session if Dec 7 data is absent.
    expected=pd.Timestamp('2026-12-07T01:30:00Z' if row['ticker'].endswith('.HK') else '2026-12-07T00:00:00Z')
    if start!=expected: return dict(result,outcome_status='unexpected_next_bar_timestamp',next_bar_start_utc=start.isoformat())
    actual=float(nxt.Close); ret=actual/current-1; pr=pred/current-1
    return dict(result,outcome_status='matched_later_provider_bar',next_bar_start_utc=start.isoformat(),actual_close=actual,actual_return=ret,absolute_error_bps=abs(pr-ret)*10000,direction_match=int(np.sign(round(pr,12))==np.sign(round(ret,12))))

def download(ticker):
    import yfinance as yf
    p=yf.Ticker(ticker).history(start='2026-12-04',end='2026-12-08',interval='1h',auto_adjust=False,prepost=False,raise_errors=True)
    if p.empty: raise ValueError('Provider returned no prices')
    if p.index.tz is None: raise ValueError('Provider index has no timezone')
    return pd.DataFrame({'bar_start_utc':p.index.tz_convert('UTC'),'Close':p.Close.to_numpy()})

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--root',type=Path,default=Path('refresh_dec05')); ap.add_argument('--download',action='store_true'); ap.add_argument('--freeze-only',action='store_true'); args=ap.parse_args()
    processed=args.root/'data/processed'; src=processed/'forecast_snapshot.csv'; out=args.root/'verification_dec04'; out.mkdir(exist_ok=True)
    frozen=out/'forecast_snapshot_frozen.csv'; raw=src.read_bytes()
    if frozen.exists() and frozen.read_bytes()!=raw: raise SystemExit('Snapshot differs from saved verification copy. Do not overwrite frozen evidence.')
    if not frozen.exists():
        frozen.write_bytes(raw)
        (out/'freeze_manifest.json').write_text(json.dumps({'frozen_at_utc':datetime.now(timezone.utc).isoformat(),'snapshot_sha256':hashlib.sha256(raw).hexdigest(),'note':'Local timestamp, not independent proof of forecast issuance.'},indent=2),encoding='utf-8')
    snap=pd.read_csv(frozen)
    if snap.duplicated(['mode','model','ticker']).any() or set(snap.ticker)!=set(TICKERS): raise ValueError('Unexpected snapshot rows')
    if not utc(snap.as_of_utc).dt.strftime('%Y-%m-%d').eq('2026-12-04').all(): raise ValueError('Expected Dec 4 snapshot only')
    if args.freeze_only:
        print('Frozen snapshot:',frozen, 'rows:',len(snap)); return
    if args.download and pd.Timestamp.now(tz='UTC') < pd.Timestamp('2026-12-07T02:30:00Z'):
        raise SystemExit('Wait until after both expected first regular-session hourly bars finish (07 Dec, 08:00 IST); allow provider publication delay.')
    evidence={}; rows=[]
    for ticker,g in snap.groupby('ticker'):
        path=out/f'followup_{ticker}.csv'
        try:
            if args.download and (not path.exists() or not pd.read_csv(path)['bar_start_utc'].map(utc).eq(pd.Timestamp('2026-12-07T01:30:00Z' if ticker.endswith('.HK') else '2026-12-07T00:00:00Z')).any()):
                p=download(ticker); p.to_csv(path,index=False)
                path.with_suffix('.json').write_text(json.dumps({'retrieved_at_utc':datetime.now(timezone.utc).isoformat(),'provider':'Yahoo Finance via yfinance','interval':'1h','auto_adjust':False,'start':'2026-12-04','end_exclusive':'2026-12-08'},indent=2),encoding='utf-8')
            if not path.exists(): raise FileNotFoundError('Follow-up not downloaded; use --download')
            p=pd.read_csv(path); evidence[ticker]=hashlib.sha256(path.read_bytes()).hexdigest()
            rows.extend([check_one(r,p) for r in g.to_dict('records')])
        except Exception as e:
            print(ticker, type(e).__name__, str(e)[:180]); rows.extend(dict(r,outcome_status='provider_or_validation_error',actual_close=None,actual_return=None,absolute_error_bps=None,direction_match=None) for r in g.to_dict('records'))
    result=pd.DataFrame(rows); result.to_csv(out/'forecast_outcomes.csv',index=False)
    valid=result[result.outcome_status.eq('matched_later_provider_bar')]
    if valid.empty:
        summary=pd.DataFrame(columns=['mode','model','matched','mean_error_bps','direction_agreement_pct'])
    else:
        summary=valid.groupby(['mode','model']).agg(matched=('ticker','size'),mean_error_bps=('absolute_error_bps','mean'),direction_agreement_pct=('direction_match','mean')).reset_index(); summary.direction_agreement_pct*=100
    summary.to_csv(out/'outcome_metrics.csv',index=False)
    (out/'verification_manifest.json').write_text(json.dumps({'snapshot_sha256':hashlib.sha256(raw).hexdigest(),'followup_sha256':evidence,'matched_model_rows':len(valid),'total_model_rows':len(result),'limitation':'Frozen Dec 4 feature snapshot; generated after cutoff. Local freeze time is not independent proof of prospective publication. Provider bar completeness and revisions not independently verified.'},indent=2),encoding='utf-8')
    print(result.groupby('outcome_status').size().to_string()); print(summary.to_string(index=False)); print('Saved verification_dec04. Original data and predictions unchanged.')

if __name__=='__main__': main()
