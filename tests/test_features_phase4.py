import unittest
import tempfile
import subprocess
import sys
from pathlib import Path
import pandas as pd
from build_features import price_features, add_sentiment, load_prices, load_sentiment, TICKERS

class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.start=pd.Timestamp('2026-11-22T18:00Z')
        self.end=self.start+pd.Timedelta(hours=10)
        t=pd.date_range(self.start,periods=10,freq='h')
        self.prices=pd.DataFrame({'bar_start_utc':t,'Open':range(100,110),
             'High':range(102,112),'Low':range(99,109),'Close':range(101,111),'Volume':100})
        self.p=price_features(self.prices,'0700.HK',self.start,self.end)
    def events(self):
        def event(pub,ret,score,ticker='0700.HK',source='LIHKG',match='explicit_mention'):
            return dict(ticker=ticker,source=source,match_type=match,
                        published_at_utc=self.start+pd.Timedelta(minutes=pub),
                        retrieved_at_utc=self.start+pd.Timedelta(minutes=ret),sentiment_score=score)
        return pd.DataFrame([event(20,90,.5),event(40,50,-.5),event(60,60,.9),
            event(20,30,1,ticker='9988.HK'),event(25,30,.9,match='board_only')])
    def test_target_and_final_row(self):
        self.assertEqual(self.p.iloc[0].target_close,102)
        self.assertAlmostEqual(self.p.iloc[0].target_return,102/101-1)
        self.assertEqual(self.p.iloc[-1].target_available,0)
        self.assertTrue(pd.isna(self.p.iloc[-1].target_close))
    def test_future_price_does_not_change_features(self):
        q=self.prices.copy(); q.loc[8,'Close']=9999
        other=price_features(q,'0700.HK',self.start,self.end)
        self.assertEqual(self.p.iloc[7].ma6_ratio,other.iloc[7].ma6_ratio)
    def test_publication_cutoff_and_relevance(self):
        d=add_sentiment(self.p,self.events(),'published')
        self.assertEqual(d.iloc[0].lihkg_count_24h,2)
        self.assertAlmostEqual(d.iloc[0].lihkg_mean_24h,0)
        self.assertEqual(d.iloc[0].telegram_count_24h,0)
        self.assertTrue(pd.isna(d.iloc[0].telegram_mean_24h))
    def test_retrieval_cutoff(self):
        d=add_sentiment(self.p,self.events(),'observed')
        self.assertEqual(d.iloc[0].lihkg_count_24h,1)
        self.assertEqual(d.iloc[0].lihkg_mean_24h,-.5)
    def test_overlap_invalidates_target(self):
        q=self.prices.copy();q.loc[1,'bar_start_utc']=self.start+pd.Timedelta(minutes=30)
        d=price_features(q,'0700.HK',self.start,self.end)
        self.assertEqual(d.iloc[0].target_available,0)
    def test_price_duplicate_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'prices.csv'
            pd.concat([self.prices,self.prices.iloc[:1]]).to_csv(path,index=False)
            with self.assertRaisesRegex(ValueError,'duplicate'):
                load_prices(path,'0700.HK')
    def test_sentiment_input_filters(self):
        e=self.events(); e['record_id']=[str(i) for i in range(len(e))];e['confidence']=.8
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'s.csv'; e.to_csv(path,index=False)
            self.assertEqual(len(load_sentiment(path)),4)

    def test_complete_pipeline_no_observed_sentiment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); raw=root/'data/raw'; out=root/'data/processed'
            raw.mkdir(parents=True); out.mkdir()
            p=self.prices.copy()
            for ticker in TICKERS:
                p.to_csv(raw/f'price_{ticker}.csv',index=False)
            pd.DataFrame([dict(ticker='0700.HK',source='Exa',record_id='x',
                published_at_utc=self.start+pd.Timedelta(minutes=10),
                retrieved_at_utc=self.start+pd.Timedelta(days=9),
                match_type='explicit_mention',sentiment_score=.5,confidence=.9)]).to_csv(out/'sentiment_results.csv',index=False)
            result=subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'build_features.py'),'--root',tmp],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            for f in ('features_observed.csv','features_published.csv','feature_coverage.csv','feature_manifest.json','price_audit.csv'):
                self.assertTrue((out/f).exists())
            observed=pd.read_csv(out/'features_observed.csv')
            self.assertEqual(observed.exa_count_24h.sum(),0)
            self.assertTrue(observed.exa_mean_24h.isna().all())
            published=pd.read_csv(out/'features_published.csv')
            self.assertGreater(published.exa_count_24h.sum(),0)

if __name__=='__main__':
    unittest.main()
