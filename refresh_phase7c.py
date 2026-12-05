"""Separate fixed-window refresh. Run from the existing project, not inside the refresh folder."""
import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT / 'refresh_dec05'
RAW = WORK / 'data/raw'
START = '2026-11-25T12:00:00Z'
END = '2026-12-05T12:00:00Z'
NAMES = {'0700.HK':'Tencent Holdings','9988.HK':'Alibaba Group','3690.HK':'Meituan','1810.HK':'Xiaomi Corporation','1211.HK':'BYD Company','005930.KS':'Samsung Electronics','000660.KS':'SK Hynix','035420.KS':'NAVER Corporation','035720.KS':'Kakao Corporation','005380.KS':'Hyundai Motor'}

def prepare():
    RAW.mkdir(parents=True, exist_ok=True)
    (WORK/'data/processed').mkdir(exist_ok=True)
    for p in (ROOT/'refresh_template').glob('*.py'):
        dest = WORK/p.name
        if not dest.exists(): shutil.copy2(p,dest)
    p=ROOT/'financial_sentiment.py'
    if not p.exists(): raise RuntimeError('Missing financial_sentiment.py in original project')
    if not (WORK/p.name).exists(): shutil.copy2(p,WORK/p.name)
    paths=list((ROOT/'data/raw').glob('*.json')) + list((ROOT/'pilot_phase7b').glob('*/data/raw/*.json'))
    count=0
    for p in paths:
        if p.name.startswith('exa_'): continue
        dest=RAW/p.name
        if dest.exists():
            if dest.read_bytes()!=p.read_bytes(): raise RuntimeError('Raw filename collision: '+p.name)
            continue
        shutil.copy2(p,dest); count+=1
    (WORK/'WINDOW.json').write_text(json.dumps({'start_utc':START,'end_utc':END},indent=2),encoding='utf-8')
    print('Prepared refresh_dec05; copied',count,'new raw social files. Original files unchanged.')

def actor(label, actor_id, payload, cap):
    import probe
    config_dir=WORK/'inputs'; config_dir.mkdir(exist_ok=True)
    config=config_dir/f'{label}.json'; marker=config_dir/f'{label}.done'
    if marker.exists(): print('Already collected:',label); return
    config.write_text(json.dumps(payload,ensure_ascii=True,indent=2),encoding='utf-8')
    before=set(RAW.glob('*.json')); old=probe.ROOT
    print(f'{label}: requested charge cap ${cap:.2f}')
    try:
        probe.ROOT=WORK
        probe.actor_probe(actor_id,config,cap)
    finally:
        probe.ROOT=old
    new=set(RAW.glob('*.json'))-before
    if not new: raise RuntimeError('No new dataset file; check Apify run history before retrying')
    marker.write_text('\n'.join(sorted(p.name for p in new)),encoding='utf-8')

def collect(group):
    if group=='naver':
        for t in NAMES:
            if t.endswith('.KS'):
                actor('naver_'+t,'hgservices/naver-stock-discussion-scraper',{'stocks':[t.split('.')[0]],'dateFrom':'2026-11-25','maxResults':150},.45)
    elif group=='threads':
        for tid in ['4187805','4186810','4188357']:
            actor('thread_'+tid,'claude_code_reviewer/lihkg-scraper-en',{'mode':'thread','threadIds':[tid],'maxItems':1},.20)
    elif group=='telegram':
        for label,channel,kw in [('hk_news','StockIntelligenceNews',['美團','美团','Meituan']),('kr_research','corevalue',['카카오','Kakao','네이버','NAVER'])]:
            actor(label,'lautarodelgado/telegram-channel-scraper',{'channels':[channel],'maxMessages':10,'dateFrom':'2026-11-25','dateTo':'2026-12-06','includeKeywords':kw},.15)

def news():
    import requests
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env')
    key=os.environ.get('EXA_API_KEY','')
    if not key: raise RuntimeError('Missing EXA_API_KEY')
    for ticker,name in NAMES.items():
        path=RAW/f'exa_extended_{ticker}.json'
        if path.exists(): print('Already collected:',ticker); continue
        r=requests.post('https://api.exa.ai/search',headers={'x-api-key':key},json={'query':f'{name} {ticker} stock financial news earnings outlook','category':'news','type':'auto','numResults':15,'startPublishedDate':START,'endPublishedDate':END},timeout=60)
        r.raise_for_status()
        rows=r.json().get('results',[])
        path.write_text(json.dumps({'ticker':ticker,'retrieved_at':datetime.now(timezone.utc).isoformat(),'results':rows},ensure_ascii=False,indent=2),encoding='utf-8')
        print(ticker,'news:',len(rows))

def prices():
    import yfinance as yf
    for ticker in NAMES:
        path=RAW/f'price_{ticker}.csv'
        if path.exists(): print('Already collected:',ticker); continue
        df=yf.Ticker(ticker).history(start='2026-11-03',end='2026-12-06',interval='1h',auto_adjust=False,prepost=False)
        if df.empty or df.index.tz is None: raise RuntimeError('Missing timezone-aware price bars: '+ticker)
        df.index=df.index.tz_convert('UTC'); df.index.name='bar_start_utc'
        df.to_csv(path); print(ticker,'price bars:',len(df))

def run_script(name,*args):
    subprocess.run([sys.executable,'-X','utf8',name,*args],cwd=WORK,check=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['prepare','naver','threads','telegram','news','prices','normalize','run'])
    a=p.parse_args().action
    prepare()
    if a in ['naver','threads','telegram']: collect(a)
    elif a=='news': news()
    elif a=='prices': prices()
    elif a=='normalize': run_script('normalize_data.py')
    elif a=='run':
        missing=[str(RAW/f'{prefix}{t}{ext}') for t in NAMES for prefix,ext in [('price_','.csv'),('exa_extended_','.json')] if not (RAW/f'{prefix}{t}{ext}').exists()]
        if missing: raise RuntimeError('Missing refreshed files: '+', '.join(missing))
        run_script('normalize_data.py')
        run_script('run_sentiment.py','--batch-size','4')
        run_script('build_features.py')
        run_script('train_models.py')
        run_script('generate_report.py')
        run_script('audit_submission_coverage.py')
        run_script('check_dashboard.py')
    print('Phase 7C action finished:',a)

if __name__=='__main__':
    try: main()
    except Exception as exc:
        # Avoid printing HTTP request details, which might include credentials.
        print('Action failed:',type(exc).__name__)
        if isinstance(exc,RuntimeError): print(str(exc))
        print('Check logs / run history before retrying a paid request.')
        sys.exit(1)
