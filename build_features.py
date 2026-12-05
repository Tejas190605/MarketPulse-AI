"""Build experimental next-observed-bar features from the frozen Dec 2 data.
No network calls; no model fitting. Use only completed historical bars.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

START = pd.Timestamp('2026-11-22T18:00:00Z')
END = pd.Timestamp('2026-12-02T18:00:00Z')
TICKERS = ('0700.HK','9988.HK','3690.HK','1810.HK','1211.HK',
           '005930.KS','000660.KS','035420.KS','035720.KS','005380.KS')
SOURCES = ('LIHKG','Naver','Telegram','Exa')
PRICE_FEATURES = ['return_1','return_3','ma3_ratio','ma6_ratio','volatility_6',
                  'range_ratio','open_close_return','volume_ratio_6']
SENTIMENT_FEATURES = [f'{s.lower()}_{field}_24h' for s in SOURCES
                      for field in ('count','mean')]


def load_prices(path, ticker):
    df = pd.read_csv(path)
    required = ['bar_start_utc','Open','High','Low','Close','Volume']
    missing = set(required) - set(df.columns)
    if missing:
        raise ValueError(f'{ticker}: missing price columns {missing}')
    df = df[required].copy()
    df['bar_start_utc'] = pd.to_datetime(df.bar_start_utc, utc=True, errors='coerce', format='mixed')
    for col in required[1:]:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    if df.empty or df.isna().any().any() or not np.isfinite(df[required[1:]].to_numpy()).all():
        raise ValueError(f'{ticker}: empty, invalid or missing price data')
    if df.bar_start_utc.duplicated().any():
        raise ValueError(f'{ticker}: duplicate bar starts; inspect raw data')
    if ((df[['Open','High','Low','Close']] <= 0).any().any() or
        (df.Volume < 0).any() or (df.High < df[['Open','Close','Low']].max(axis=1)).any() or
        (df.Low > df[['Open','Close','High']].min(axis=1)).any()):
        raise ValueError(f'{ticker}: invalid OHLCV values')
    df = df.sort_values('bar_start_utc').reset_index(drop=True)
    return df


def price_features(prices, ticker, start=START, end=END):
    df = prices.copy()
    df['ticker'] = ticker
    # Provider labels are bar starts. Use a conservative full-hour delay, even
    # for shorter session-ending bars, rather than guess the exact close time.
    df['cutoff_utc'] = df.bar_start_utc + pd.Timedelta(hours=1)
    df = df[df.cutoff_utc <= end].copy()
    df['return_1'] = df.Close.pct_change(fill_method=None)
    df['return_3'] = df.Close.pct_change(3, fill_method=None)
    df['ma3_ratio'] = df.Close / df.Close.rolling(3).mean() - 1
    df['ma6_ratio'] = df.Close / df.Close.rolling(6).mean() - 1
    df['volatility_6'] = df.return_1.rolling(6).std(ddof=0)
    df['range_ratio'] = (df.High - df.Low) / df.Close
    df['open_close_return'] = df.Close / df.Open - 1
    vmean = df.Volume.rolling(6).mean()
    df['volume_ratio_6'] = df.Volume / vmean.where(vmean > 0) - 1
    df['next_bar_start_utc'] = df.bar_start_utc.shift(-1)
    df['target_cutoff_utc'] = df.cutoff_utc.shift(-1)
    df['target_close'] = df.Close.shift(-1)
    df['target_return'] = df.target_close / df.Close - 1
    # If labels overlap, the next bar could already have started before the
    # conservative forecast cutoff. Do not train on such target pairs.
    good = (df.next_bar_start_utc >= df.cutoff_utc) & (df.target_cutoff_utc <= end)
    df.loc[~good, ['target_close','target_return']] = np.nan
    df['target_available'] = good.astype(int)
    df['next_gap_hours'] = (df.next_bar_start_utc - df.bar_start_utc).dt.total_seconds()/3600
    df['price_features_ready'] = df[PRICE_FEATURES].notna().all(axis=1).astype(int)
    return df[(df.bar_start_utc >= start) & (df.cutoff_utc <= end)].copy()


def load_sentiment(path):
    df = pd.read_csv(path, dtype={'record_id':str})
    required = {'ticker','source','record_id','published_at_utc','retrieved_at_utc',
                'match_type','sentiment_score','confidence'}
    if not required <= set(df.columns):
        raise ValueError(f'Missing sentiment columns: {required-set(df.columns)}')
    for col in ('published_at_utc','retrieved_at_utc'):
        df[col] = pd.to_datetime(df[col], utc=True, errors='coerce', format='mixed')
    df['sentiment_score'] = pd.to_numeric(df.sentiment_score, errors='coerce')
    df['confidence'] = pd.to_numeric(df.confidence, errors='coerce')
    good = (df.match_type.eq('explicit_mention') & df.ticker.isin(TICKERS) &
            df.source.isin(SOURCES) & df.sentiment_score.between(-1,1) &
            df.confidence.between(0,1) & df.published_at_utc.notna() &
            (df.retrieved_at_utc.isna() | (df.retrieved_at_utc >= df.published_at_utc)))
    return (df.loc[good].sort_values('retrieved_at_utc',na_position='last')
            .drop_duplicates(['ticker','source','record_id']).copy())


def add_sentiment(price, events, mode):
    if mode not in ('published','observed'):
        raise ValueError('Unknown availability mode')
    if price.empty:
        return price.copy()
    assert price.ticker.nunique() == 1
    events = events[events.ticker == price.ticker.iloc[0]]
    events = events[events.match_type == 'explicit_mention']
    out = price.copy()
    rows = []
    for cutoff in out.cutoff_utc:
        # Strictly earlier than cutoff; a 24h publication-time lookback.
        available = events[(events.published_at_utc >= cutoff-pd.Timedelta(hours=24)) &
                           (events.published_at_utc < cutoff)]
        if mode == 'observed':
            available = available[available.retrieved_at_utc.notna() &
                                  (available.retrieved_at_utc < cutoff)]
        row = {}
        for source in SOURCES:
            g = available[available.source == source]
            row[f'{source.lower()}_count_24h'] = len(g)
            # No observed messages is NOT the same thing as neutral sentiment.
            row[f'{source.lower()}_mean_24h'] = g.sentiment_score.mean() if len(g) else np.nan
        row['social_sources_24h'] = sum(row[f'{s.lower()}_count_24h'] > 0 for s in SOURCES if s != 'Exa')
        row['last_publication_used_utc'] = available.published_at_utc.max()
        row['last_retrieval_used_utc'] = available.retrieved_at_utc.max()
        rows.append(row)
    out = pd.concat([out.reset_index(drop=True),pd.DataFrame(rows)],axis=1)
    for col in ('last_publication_used_utc','last_retrieval_used_utc'):
        out[col] = pd.to_datetime(out[col], utc=True)
    out['availability_mode'] = mode
    return out


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path('.'))
    args=parser.parse_args()
    raw=args.root/'data/raw'; out=args.root/'data/processed'
    sent_path=out/'sentiment_results.csv'
    events=load_sentiment(sent_path)
    if events.empty:
        raise ValueError('No explicit-match sentiment records available')
    print('Explicit-match sentiment candidates:',len(events))
    report=[]; prices_audit=[]; datasets={'published':[],'observed':[]}
    hashes={str(sent_path.relative_to(args.root)):sha(sent_path)}
    for ticker in TICKERS:
        path=raw/f'price_{ticker}.csv'
        prices=load_prices(path,ticker)
        hashes[str(path.relative_to(args.root))]=sha(path)
        p=price_features(prices,ticker)
        if p.empty:
            raise ValueError(f'{ticker}: no complete bars in frozen window')
        prices_audit.append({'ticker':ticker,'raw_bars':len(prices),'window_bars':len(p),
            'target_pairs':int(p.target_available.sum()),'ready_price_rows':int(p.price_features_ready.sum()),
            'first_start':p.bar_start_utc.min(),'last_cutoff':p.cutoff_utc.max(),
            'zero_volume_bars':int((p.Volume==0).sum()),
            'gaps_gt_1h':int((p.next_gap_hours>1).sum())})
        for mode in datasets:
            d=add_sentiment(p,events,mode)
            datasets[mode].append(d)
            usable=d[(d.target_available==1)&(d.price_features_ready==1)]
            report.append({'ticker':ticker,'mode':mode,'rows':len(d),'model_rows':len(usable),
                'rows_with_news':int((usable.exa_count_24h>0).sum()),
                'rows_with_social':int((usable.social_sources_24h>0).sum()),
                'rows_with_two_social_sources':int((usable.social_sources_24h>=2).sum())})
    for mode, chunks in datasets.items():
        df=pd.concat(chunks,ignore_index=True).sort_values(['cutoff_utc','ticker'])
        assert (df.last_publication_used_utc.dropna() < df.loc[df.last_publication_used_utc.notna(),'cutoff_utc']).all()
        if mode=='observed':
            assert (df.last_retrieval_used_utc.dropna() < df.loc[df.last_retrieval_used_utc.notna(),'cutoff_utc']).all()
        df.to_csv(out/f'features_{mode}.csv',index=False)
    pd.DataFrame(prices_audit).to_csv(out/'price_audit.csv',index=False)
    coverage=pd.DataFrame(report)
    coverage.to_csv(out/'feature_coverage.csv',index=False)
    meta={'start_utc':START.isoformat(),'end_utc':END.isoformat(),
          'forecast_horizon':'next observed provider bar, gaps possible',
          'cutoff':'bar start + one hour, conservative availability proxy',
          'price_features':PRICE_FEATURES,'sentiment_features':SENTIMENT_FEATURES,
          'input_sha256':hashes,
          'limitations':['Published mode uses retrospective publication timestamps; not strict historical availability.',
                         'Observed mode uses recorded retrieval times, not proof of immutable point-in-time content.',
                         'Explicit mentions are heuristic; human relevance/accuracy not verified.',
                         'Coverage gaps and exchange calendar completeness remain unverified.',
                         'No historical engagement metrics used. Missing sentiment means remain blank.']}
    (out/'feature_manifest.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    print('\nFEATURE COVERAGE\n'+coverage.to_string(index=False))
    print('\nTOTALS BY MODE\n'+coverage.groupby('mode').sum(numeric_only=True).to_string())
    print('\nSaved Phase 4 datasets. No API calls; no models trained.')

if __name__=='__main__':
    main()
