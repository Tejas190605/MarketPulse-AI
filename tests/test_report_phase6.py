import unittest
import tempfile
from pathlib import Path
import pandas as pd
from report_data import rank_market,sort_rank,overall,prediction_series,NAMES
from generate_report import generate


def fixture():
    features=[]; sent=[]; snaps=[]; predictions=[]; metrics=[]; coverage=[]; folds=[]
    for i,t in enumerate(NAMES):
        for j in range(6):
            features.append(dict(ticker=t,cutoff_utc=f'2026-12-02T0{j+1}:00:00Z',Close=100,Low=90+j,High=102+j))
        for mode,models in [('published',['ridge_combined','persistence']),('observed',['ridge_price','persistence'])]:
            for model in models:
                snaps.append(dict(ticker=t,mode=mode,model=model,as_of_utc='2026-12-02T06:00:00Z',current_close=100,predicted_close=101,predicted_return=.01))
                predictions.append(dict(ticker=t,mode=mode,model=model,target_cutoff_utc='2026-12-02T05:00:00Z',target_close=100,predicted_close=101))
            coverage.append(dict(ticker=t,mode=mode,rows_with_social=0,rows_with_two_social_sources=0))
        sent.append(dict(ticker=t,source='Naver',record_id='board',match_type='board_only',sentiment_score=-.9,published_at_utc='2026-12-01T00:00:00Z'))
        if i==0:
            sent.extend([dict(ticker=t,source='LIHKG',record_id='a',match_type='explicit_mention',sentiment_score=.5,published_at_utc='2026-12-01T00:00:00Z')]*2)
    for mode,models in [('published',['ridge_combined','persistence']),('observed',['ridge_price','persistence'])]:
        folds.append(dict(mode=mode,test_day='2026-12-02'))
        for model in models:
            metrics.append(dict(mode=mode,model=model,scope='all',n=10,return_mae_bps=50 if model=='persistence' else 70,return_rmse_bps=80,direction_accuracy_pct=50,price_mape_pct=.5))
    return {k:pd.DataFrame(v) for k,v in zip(['features_published','sentiment_results','forecast_snapshot','backtest_predictions','backtest_metrics','feature_coverage','backtest_folds'],[features,sent,snaps,predictions,metrics,coverage,folds])}

class ReportTests(unittest.TestCase):
    def test_rank_counts_and_missing(self):
        r=rank_market(fixture()).set_index('ticker'); self.assertEqual(r.loc['0700.HK','social_mentions'],1); self.assertEqual(r.loc['0700.HK','social_sentiment'],.5); self.assertTrue(pd.isna(r.loc['9988.HK','social_sentiment'])); self.assertEqual(r.loc['9988.HK','sentiment_direction'],'Unavailable')
    def test_levels_and_currency(self):
        r=rank_market(fixture()).set_index('ticker'); self.assertEqual(r.loc['0700.HK','support'],90); self.assertEqual(r.loc['0700.HK','resistance'],107); self.assertEqual(r.loc['005930.KS','currency'],'KRW'); self.assertEqual(r.loc['0700.HK','position'],'Not tracked')
    def test_snapshot_mismatch(self):
        d=fixture(); d['forecast_snapshot'].loc[0,'current_close']=999
        with self.assertRaises(ValueError): rank_market(d)
    def test_metrics_and_series(self):
        d=fixture(); self.assertEqual(overall(d).iloc[0].model,'persistence'); self.assertEqual(len(prediction_series(d,'0700.HK','ridge_combined','published')),1)
    def test_report_end_to_end(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); out=root/'data/processed'; out.mkdir(parents=True)
            for k,v in fixture().items(): v.to_csv(out/f'{k}.csv',index=False)
            p=generate(root); self.assertTrue(p.exists()); self.assertIn('Historical research',p.read_text(encoding='utf-8')); self.assertTrue((root/'reports/market_rankings.csv').exists())
