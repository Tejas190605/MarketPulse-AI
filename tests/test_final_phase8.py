import unittest
import pandas as pd
from verify_refreshed import check_one

class FinalTests(unittest.TestCase):
    def row(self):
        return dict(ticker='0700.HK',as_of_utc='2026-12-04T08:30:00Z',current_close=100,predicted_close=101,predicted_return=.01)
    def bars(self,next_date='2026-12-07T01:30:00Z'):
        return pd.DataFrame({'bar_start_utc':['2026-12-04T07:30:00Z',next_date],'Close':[100,102]})
    def test_expected_next_session(self):
        result=check_one(self.row(),self.bars())
        self.assertEqual(result['outcome_status'],'matched_later_provider_bar')
        self.assertAlmostEqual(result['absolute_error_bps'],100)
    def test_no_later_session_substitution(self):
        self.assertEqual(check_one(self.row(),self.bars('2026-12-08T01:30:00Z'))['outcome_status'],'unexpected_next_bar_timestamp')
    def test_anchor_revision(self):
        bars=self.bars(); bars.loc[0,'Close']=99
        self.assertEqual(check_one(self.row(),bars)['outcome_status'],'anchor_price_changed')
