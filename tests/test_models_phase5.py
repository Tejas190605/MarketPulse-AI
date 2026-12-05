import unittest
import numpy as np
import pandas as pd
from train_models import PRICE, SOURCES, TICKERS, eligible, features, fit_predict, split_days, evaluate, summarize, snapshot, load


def sample():
    rows=[]
    for day in pd.date_range('2026-11-23',periods=8,tz='UTC'):
        for i,ticker in enumerate(TICKERS):
            for hour in [1,2]:
                t=day+pd.Timedelta(hours=hour)
                r=(i-4)/1000+hour/10000
                row=dict(ticker=ticker,cutoff_utc=t,bar_start_utc=t-pd.Timedelta(hours=1),
                         next_bar_start_utc=t,target_cutoff_utc=t+pd.Timedelta(hours=1),
                         target_available=1,price_features_ready=1,Close=100,target_close=100*(1+r),
                         target_return=r,next_gap_hours=1,social_sources_24h=0,exa_count_24h=0)
                row.update({k:r*0.3 for k in PRICE})
                for s in SOURCES: row.update({f'{s}_count_24h':0,f'{s}_mean_24h':np.nan})
                rows.append(row)
    return pd.DataFrame(rows)

class ModelTests(unittest.TestCase):
    def test_train_labels_purged(self):
        d=sample(); d.loc[0,'target_cutoff_utc']=pd.Timestamp('2026-12-01',tz='UTC')
        for _,tr,te in split_days(d):
            self.assertLess(tr.target_cutoff_utc.max(),te.cutoff_utc.min())
            self.assertNotIn(0,tr.index)
    def test_features_no_targets(self):
        d=sample(); x=features(d,SOURCES)
        self.assertFalse(set(['target_return','target_close','next_gap_hours']) & set(x.columns))
        self.assertTrue(np.isfinite(x).all().all())
    def test_missing_distinct_from_neutral(self):
        d=sample().head(2).copy(); d.loc[1,['exa_count_24h','exa_mean_24h']]=[1,0]
        x=features(d,['exa']); self.assertEqual(x.exa_mean.tolist(),[0,0]); self.assertEqual(x.exa_has_data.tolist(),[0,1])
    def test_baseline(self):
        d=sample(); self.assertTrue((fit_predict('persistence',d,d)==0).all())
    def test_target_validation(self):
        d=sample(); d.loc[0,'target_close']=999
        with self.assertRaises(ValueError): eligible(d)
    def test_backtest_equal_rows(self):
        d=eligible(sample()); p,f=evaluate(d,'published')
        self.assertEqual(p.groupby('model').size().nunique(),1)
        self.assertEqual(len(f),4)
        self.assertTrue(np.isfinite(p.predicted_close).all())
        m=summarize(p); self.assertTrue(m[m.scope.eq('all')].price_mae.isna().all())
    def test_snapshot(self):
        d=sample(); s=snapshot(d,'observed'); self.assertEqual(len(s),20)
        self.assertTrue(s.status.eq('historical_snapshot_unverified').all())

if __name__=='__main__': unittest.main()
