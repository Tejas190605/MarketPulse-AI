"""Compare next-observed-bar return models on expanding, UTC-day test folds."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

PRICE = ['return_1','return_3','ma3_ratio','ma6_ratio','volatility_6',
         'range_ratio','open_close_return','volume_ratio_6']
SOCIAL = ['lihkg','naver','telegram']
NEWS = ['exa']
SOURCES = SOCIAL + NEWS
TICKERS = ['0700.HK','9988.HK','3690.HK','1810.HK','1211.HK',
           '005930.KS','000660.KS','035420.KS','035720.KS','005380.KS']
MODELS = {'persistence': [], 'ridge_price': [], 'ridge_news': NEWS,
          'ridge_combined': SOURCES, 'forest_combined': SOURCES}


def load(path, mode):
    d = pd.read_csv(path)
    for col in ['cutoff_utc','target_cutoff_utc','next_bar_start_utc',
                'bar_start_utc','last_publication_used_utc','last_retrieval_used_utc']:
        d[col] = pd.to_datetime(d[col], utc=True, errors='coerce', format='mixed')
    if d.empty or d.cutoff_utc.isna().any() or d.duplicated(['ticker','cutoff_utc']).any():
        raise ValueError('Empty data, invalid cutoffs or duplicate ticker/cutoff')
    if not d.availability_mode.eq(mode).all() or set(d.ticker) != set(TICKERS):
        raise ValueError('Unexpected data mode or ticker universe')
    if not (d.cutoff_utc == d.bar_start_utc + pd.Timedelta(hours=1)).all():
        raise ValueError('Unexpected bar cutoff')
    if (d.last_publication_used_utc >= d.cutoff_utc).any():
        raise ValueError('Future publication detected')
    if mode == 'observed' and (d.last_retrieval_used_utc >= d.cutoff_utc).any():
        raise ValueError('Future retrieval detected')
    for source in SOURCES:
        count, mean = d[f'{source}_count_24h'], d[f'{source}_mean_24h']
        if (count.isna() | (count < 0) | (count % 1 != 0)).any():
            raise ValueError(f'Invalid counts: {source}')
        if ((count == 0) != mean.isna()).any() or not mean.dropna().between(-1,1).all():
            raise ValueError(f'Invalid sentiment means: {source}')
    if not np.isfinite(d.Close).all() or (d.Close <= 0).any():
        raise ValueError('Invalid close')
    return d.sort_values(['cutoff_utc','ticker']).reset_index(drop=True)


def eligible(d):
    q = d.loc[d.target_available.eq(1) & d.price_features_ready.eq(1)].copy()
    if q.empty or not np.isfinite(q[PRICE+['target_return','target_close']]).all().all():
        raise ValueError('Missing/nonfinite model rows')
    if (q.target_cutoff_utc.isna() | q.next_bar_start_utc.isna() |
        (q.next_bar_start_utc < q.cutoff_utc) |
        (q.target_cutoff_utc <= q.cutoff_utc) | (q.target_close <= 0)).any():
        raise ValueError('Invalid target timing or price')
    if not np.allclose(q.target_close / q.Close - 1, q.target_return, atol=1e-10):
        raise ValueError('Target return mismatch')
    return q


def features(d, sources):
    # Explicitly select inputs; never use next_gap_hours or target columns.
    x = d[PRICE].copy()
    for s in sources:
        count = d[f'{s}_count_24h']
        x[f'{s}_log_count'] = np.log1p(count)
        x[f'{s}_has_data'] = (count > 0).astype(int)
        # Zero is a computational placeholder, distinguished by has_data.
        x[f'{s}_mean'] = d[f'{s}_mean_24h'].fillna(0)
    return x


def fit_predict(name, train, test):
    if name == 'persistence':
        return np.zeros(len(test))
    x = features(train, MODELS[name]); z = features(test, MODELS[name])
    if name.startswith('ridge'):
        model = make_pipeline(StandardScaler(), Ridge(alpha=10.0))
    else:
        model = RandomForestRegressor(n_estimators=150, max_depth=4,
                                      min_samples_leaf=10, random_state=42, n_jobs=2)
    model.fit(x, train.target_return)
    pred = model.predict(z)
    if not np.isfinite(pred).all() or (pred <= -1).any():
        raise ValueError('Invalid predicted returns; inspect model')
    return pred


def split_days(d, initial_days=4):
    days = sorted(d.cutoff_utc.dt.normalize().unique())
    if len(days) <= initial_days:
        raise ValueError('Not enough distinct UTC trading dates')
    for day in days[initial_days:]:
        test = d[d.cutoff_utc.dt.normalize() == day]
        first = test.cutoff_utc.min()
        train = d[(d.cutoff_utc < first) & (d.target_cutoff_utc < first)]
        if train.empty:
            raise ValueError('Empty training fold')
        yield str(pd.Timestamp(day).date()), train, test


def evaluate(d, mode):
    records = []; folds = []
    names = list(MODELS) if mode == 'published' else ['persistence','ridge_price']
    for day, train, test in split_days(d):
        folds.append({'mode':mode,'test_day':day,'train_rows':len(train),
                      'test_rows':len(test),'latest_train_label':train.target_cutoff_utc.max(),
                      'first_test_cutoff':test.cutoff_utc.min()})
        for name in names:
            p = fit_predict(name, train, test)
            out = test[['ticker','cutoff_utc','target_cutoff_utc','Close','target_close',
                        'target_return','next_gap_hours','social_sources_24h','exa_count_24h']].copy()
            out['mode'] = mode; out['model'] = name; out['fold'] = day
            out['predicted_return'] = p; out['predicted_close'] = out.Close * (1+p)
            records.append(out)
    return pd.concat(records,ignore_index=True), pd.DataFrame(folds)


def metrics(g):
    error = g.predicted_return - g.target_return
    price_error = g.predicted_close - g.target_close
    actual_sign = np.sign(g.target_return.round(12)); pred_sign = np.sign(g.predicted_return.round(12))
    return {'n':len(g), 'return_mae_bps':float(abs(error).mean()*10000),
            'return_rmse_bps':float(np.sqrt((error**2).mean())*10000),
            'direction_accuracy_pct':float((actual_sign==pred_sign).mean()*100),
            'price_mape_pct':float((abs(price_error)/g.target_close).mean()*100)}


def summarize(pred):
    rows=[]
    for (mode, model), g in pred.groupby(['mode','model']):
        groups=[('all','ALL',g),('social_present','ALL',g[g.social_sources_24h>0]),
                ('news_present','ALL',g[g.exa_count_24h>0]),
                ('next_gap_1h','ALL',g[g.next_gap_hours<=1]),
                ('next_gap_gt_1h','ALL',g[g.next_gap_hours>1])]
        groups += [('ticker',ticker,q) for ticker,q in g.groupby('ticker')]
        for scope,key,q in groups:
            if q.empty: continue
            row={'mode':mode,'model':model,'scope':scope,'ticker':key,**metrics(q)}
            # Never pool absolute HKD and KRW price errors.
            if scope=='ticker':
                err=q.predicted_close-q.target_close
                row['currency']='HKD' if key.endswith('.HK') else 'KRW'
                row['price_mae']=abs(err).mean(); row['price_rmse']=np.sqrt((err**2).mean())
            rows.append(row)
    return pd.DataFrame(rows)


def snapshot(d, mode):
    q=eligible(d); rows=[]
    for ticker,g in d.groupby('ticker'):
        last=g.sort_values('cutoff_utc').tail(1)
        train=q[(q.cutoff_utc < last.cutoff_utc.iloc[0]) &
                (q.target_cutoff_utc < last.cutoff_utc.iloc[0])]
        if train.empty or not last.price_features_ready.eq(1).all(): continue
        for name in (list(MODELS) if mode=='published' else ['persistence','ridge_price']):
            p=float(fit_predict(name,train,last)[0]); close=float(last.Close.iloc[0])
            rows.append({'mode':mode,'ticker':ticker,'model':name,'as_of_utc':last.cutoff_utc.iloc[0],
                         'current_close':close,'predicted_return':p,'predicted_close':close*(1+p),
                         'train_rows':len(train),'status':'historical_snapshot_unverified'})
    return pd.DataFrame(rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path('.')); args=parser.parse_args()
    out=args.root/'data/processed'; preds=[]; folds=[]; snaps=[]; hashes={}
    for mode in ['published','observed']:
        path=out/f'features_{mode}.csv'; d=load(path,mode); q=eligible(d)
        hashes[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
        p,f=evaluate(q,mode); preds.append(p); folds.append(f); snaps.append(snapshot(d,mode))
        print(f'{mode}: {len(q)} eligible rows, {len(f)} test days, {int(f.test_rows.sum())} evaluated rows')
    pred=pd.concat(preds,ignore_index=True); summary=summarize(pred)
    pred.to_csv(out/'backtest_predictions.csv',index=False)
    summary.to_csv(out/'backtest_metrics.csv',index=False)
    pd.concat(folds,ignore_index=True).to_csv(out/'backtest_folds.csv',index=False)
    pd.concat(snaps,ignore_index=True).to_csv(out/'forecast_snapshot.csv',index=False)
    meta={'inputs_sha256':hashes,'sklearn':sklearn.__version__,'initial_training_days':4,
          'ridge_alpha':10.0,'random_forest':{'n_estimators':150,'max_depth':4,'min_samples_leaf':10,'seed':42},
          'split':'global UTC day; train target_cutoff strictly before first test cutoff',
          'direction':'three-way exact sign, including zero',
          'limitations':['Published features are retrospective; not a point-in-time live result.',
                         'Observed evaluation is price-only by design; consult the coverage audit for retrieval-time availability.',
                         'Small, correlated panel; no tuning or independent prospective holdout.',
                         'Snapshot uses historical features; not a current forecast or verified outcome.',
                         'Provider calendar completeness, exact bar close times and data revisions unverified.']}
    (out/'backtest_manifest.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    print('\nOVERALL METRICS (return error in basis points)\n'+summary[summary.scope.eq('all')].to_string(index=False))
    print('\nSaved Phase 5 outputs. No API calls.')

if __name__=='__main__': main()
