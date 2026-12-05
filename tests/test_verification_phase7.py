import unittest
import pandas as pd
from verify_forecasts import check_one

class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.row={'ticker':'0700.HK','as_of_utc':'2026-12-02T08:30:00Z','current_close':100,'predicted_close':101,'predicted_return':.01}
        self.prices=pd.DataFrame({'bar_start_utc':['2026-12-02T07:30:00Z','2026-12-03T01:30:00Z','2026-12-03T02:30:00Z'],'Close':[100,102,105]})
    def test_matched(self):
        a=check_one(self.row,self.prices); self.assertEqual(a['outcome_status'],'matched_later_provider_bar'); self.assertEqual(a['actual_close'],102); self.assertAlmostEqual(a['absolute_error_bps'],100); self.assertEqual(a['direction_match'],1)
    def test_anchor_missing(self):
        self.assertEqual(check_one(self.row,self.prices.iloc[1:])['outcome_status'],'anchor_missing')
    def test_anchor_revision(self):
        self.prices.loc[0,'Close']=99; self.assertEqual(check_one(self.row,self.prices)['outcome_status'],'anchor_price_changed')
    def test_gap(self):
        self.assertEqual(check_one(self.row,self.prices.iloc[[0,2]])['outcome_status'],'unexpected_next_bar_timestamp')
    def test_overlap(self):
        self.prices.loc[1,'bar_start_utc']='2026-12-02T08:00:00Z'; self.assertEqual(check_one(self.row,self.prices)['outcome_status'],'overlapping_next_bar')
    def test_no_next(self):
        self.assertEqual(check_one(self.row,self.prices.iloc[:1])['outcome_status'],'next_bar_missing')
    def test_duplicate(self):
        self.assertEqual(check_one(self.row,pd.concat([self.prices,self.prices]))['outcome_status'],'invalid_provider_data')
