import json
import tempfile
import unittest
from pathlib import Path
from normalize_data import timestamp, clean_text, matches, collect, coverage

class NormalizeTests(unittest.TestCase):
    def test_utc(self):
        self.assertEqual(timestamp('2026-12-02T23:37:12+09:00').hour,14)
        self.assertIsNone(timestamp('2026-12-02'))
    def test_text(self):
        self.assertEqual(clean_text('삼성전자','https://example.com'),'삼성전자')
    def test_ticker(self):
        self.assertTrue(matches('0700.HK','Tencent rallied'))
        self.assertTrue(matches('0700.HK','00700.HK'))
        self.assertFalse(matches('0700.HK','price is 700'))
    def test_collect(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            def put(name,items,**kw):
                (p/name).write_text(json.dumps({'items':items,**kw}),encoding='utf-8')
            item={'postId':'001','stockCode':'005930','title':'삼성전자 상승','writtenAt':'2026-12-02T10:00:00+09:00'}
            put('naver-stock_a.json',[item,item,dict(item,postId='2',title='hello',writtenAt='2026-11-01T01:00:00Z'),dict(item,postId='3',title='generic opinion')])
            put('telegram_a.json',[{'channel':'StockIntelligence','messageId':'1','date':'2026-12-01T01:00:00Z','text':'即時排行 Tencent'}])
            df,audit=collect(p)
            self.assertEqual(len(df),2)
            self.assertEqual(set(df.match_type),{'explicit_mention','board_only'})
            self.assertEqual(audit['Telegram','automated_ranking'],1)
            self.assertEqual(len(coverage(df)),30)
if __name__=='__main__': unittest.main()
