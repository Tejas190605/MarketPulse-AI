"""Offline submission audit. No network calls; no credential values printed."""
import hashlib
import json
import re
from pathlib import Path
import pandas as pd
import numpy as np

ROOT=Path(__file__).resolve().parent
TICKERS={'0700.HK','9988.HK','3690.HK','1810.HK','1211.HK','005930.KS','000660.KS','035420.KS','035720.KS','005380.KS'}
MODELS={'published':{'persistence','ridge_price','ridge_news','ridge_combined','forest_combined'},'observed':{'persistence','ridge_price'}}

def audit(root):
    findings=[]
    def check(name, condition, detail=''):
        findings.append({'check':name,'status':'PASS' if condition else 'FAIL','detail':detail})
    for folder in [root,root/'refresh_dec05']:
        label='original' if folder==root else 'refreshed'
        out=folder/'data/processed'
        for file in ['sentiment_results.csv','features_published.csv','features_observed.csv','backtest_predictions.csv','backtest_metrics.csv','backtest_folds.csv','forecast_snapshot.csv','feature_manifest.json','backtest_manifest.json']:
            p=out/file; check(label+' '+file,p.is_file() and p.stat().st_size>0)
        for file in ['marketpulse_report.html','market_rankings.csv']:
            p=folder/'reports'/file; check(label+' '+file,p.is_file() and p.stat().st_size>0)
        try:
            metrics=pd.read_csv(out/'backtest_metrics.csv'); allm=metrics[metrics.scope.eq('all')]; snap=pd.read_csv(out/'forecast_snapshot.csv'); folds=pd.read_csv(out/'backtest_folds.csv')
            check(label+' equal sample size per mode',all(allm[allm['mode'].eq(mode)].n.nunique()==1 and set(allm[allm['mode'].eq(mode)].model)==models for mode,models in MODELS.items()))
            check(label+' chronological labels',len(folds)>0 and bool((pd.to_datetime(folds.latest_train_label,utc=True,format='mixed')<pd.to_datetime(folds.first_test_cutoff,utc=True,format='mixed')).all()))
            check(label+' forecasts',len(snap)==70 and not snap.duplicated(['mode','model','ticker']).any() and all(set(snap[(snap['mode']==m)&(snap.model==k)].ticker)==TICKERS for m,ks in MODELS.items() for k in ks))
            check(label+' forecast arithmetic',bool(np.isclose(snap.current_close*(1+snap.predicted_return),snap.predicted_close).all()))
            manifest=json.loads((out/'backtest_manifest.json').read_text(encoding='utf-8'))
            hashes=manifest['inputs_sha256']; check(label+' feature hashes',set(hashes)=={'features_published.csv','features_observed.csv'} and all(hashlib.sha256((out/name).read_bytes()).hexdigest()==digest for name,digest in hashes.items()))
        except Exception as e:
            check(label+' dataset validation',False,type(e).__name__)
    review=root/'refresh_dec05/reports/quality_review_ai/quality_review.md'
    check('AI annotation disclosure',review.exists() and 'No independent human review' in review.read_text(encoding='utf-8'))
    # Inspect source/config files only. Report paths, never contents. Not a full secret scanner.
    suspects=[]
    candidates=[p for p in root.rglob('*') if p.is_file() and p.suffix in {'.py','.md','.json','.txt','.toml','.yaml','.yml'} and not set(p.relative_to(root).parts)&{'.venv','.git','data','reports','verification_dec02','verification_dec04','pilot_phase7b','__pycache__'} and not p.name.startswith('.env')]
    pattern=re.compile(r'(?i)\b(?:apify_api_[a-z0-9]{12,}|gh[pousr]_[a-z0-9]{20,}|(?:APIFY_TOKEN|EXA_API_KEY)\s*[:=]\s*[\"\'][a-z0-9_-]{18,}[\"\'])')
    for p in candidates:
        try:
            if pattern.search(p.read_text(encoding='utf-8-sig')): suspects.append(str(p.relative_to(root)))
        except UnicodeError: pass
    check('basic source credential pattern scan',not suspects, '; '.join(suspects) if suspects else 'Heuristic only; inspect staged changes before publishing.')
    return findings

def main():
    findings=audit(ROOT); output=ROOT/'final_audit'; output.mkdir(exist_ok=True)
    pd.DataFrame(findings).to_csv(output/'technical_audit.csv',index=False)
    for row in findings: print(row['status'],row['check'],row['detail'])
    failed=sum(x['status']=='FAIL' for x in findings)
    print(f'{len(findings)-failed}/{len(findings)} checks passed; {failed} failed.')
    print('Saved final_audit/technical_audit.csv. No files in the experiments changed.')
    if failed: raise SystemExit(1)
if __name__=='__main__': main()
