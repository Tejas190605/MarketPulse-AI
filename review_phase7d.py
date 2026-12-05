"""Prepare a blind relevance/sentiment review and evaluate only human-entered labels."""
import argparse
from pathlib import Path
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'refresh_dec05' / 'data' / 'processed'
OUT = ROOT / 'refresh_dec05' / 'reports' / 'quality_review'
KEY = ['ticker', 'source', 'record_id']
LABELS = ['negative', 'neutral', 'positive']

def read(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding='utf-8-sig')

def prepare():
    df = read(DATA / 'sentiment_results.csv')
    if df.duplicated(KEY).any():
        raise ValueError('Duplicate record keys in sentiment results')
    # Include the sparse LIHKG / Telegram sources and contrasting review candidates.
    pieces = []
    for (source, kind), group in df.groupby(['source','match_type'], sort=True):
        cap = 10 if kind == 'explicit_mention' else 5
        if source == 'LIHKG': cap = 15
        pieces.append(group.sample(n=min(cap,len(group)),random_state=42))
    review = pd.concat(pieces,ignore_index=True).sample(frac=1,random_state=2026).reset_index(drop=True)
    cols = KEY + ['language','text','url','text_type']
    review = review[cols].copy()
    review.insert(0,'review_id',range(1,len(review)+1))
    for col in ['human_relevance','human_sentiment','notes']: review[col] = ''
    OUT.mkdir(parents=True,exist_ok=True)
    path = OUT / 'blind_review.csv'
    if path.exists():
        print('Existing review preserved:',path); return
    review.to_csv(path,index=False,encoding='utf-8-sig')
    print('Review rows:',len(review)); print(review.groupby('source').size().to_string()); print('Saved',path)

def evaluate():
    df = read(DATA / 'sentiment_results.csv')
    review = read(OUT / 'blind_review.csv')
    if review.duplicated(KEY).any(): raise ValueError('Duplicate review keys')
    for c, options in [('human_relevance',{'yes','no','unsure',''}),('human_sentiment',set(LABELS)|{'unsure',''})]:
        review[c] = review[c].str.strip().str.lower()
        if not set(review[c]).issubset(options): raise ValueError('Invalid labels in '+c)
    joined = review.merge(df[KEY+['match_type','sentiment','sentiment_score','confidence']],on=KEY,how='left',validate='one_to_one',indicator=True)
    if not joined['_merge'].eq('both').all(): raise ValueError('Review keys not found in scored data')
    judged = joined[joined.human_relevance.isin(['yes','no'])].copy()
    explicit = judged[judged.match_type.eq('explicit_mention')]
    valid = judged[judged.human_relevance.eq('yes') & judged.human_sentiment.isin(LABELS)]
    rows = []
    for name,g in [('all',valid)]+list(valid.groupby('language')):
        if g.empty: continue
        rows.append({'language':name,'n':len(g),'accuracy':accuracy_score(g.human_sentiment,g.sentiment),'macro_f1':f1_score(g.human_sentiment,g.sentiment,labels=LABELS,average='macro',zero_division=0)})
    pd.DataFrame(rows,columns=['language','n','accuracy','macro_f1']).to_csv(OUT/'sentiment_review_metrics.csv',index=False)
    matrix = confusion_matrix(valid.human_sentiment,valid.sentiment,labels=LABELS) if len(valid) else [[0]*3 for _ in LABELS]
    pd.DataFrame(matrix,index=LABELS,columns=LABELS).to_csv(OUT/'confusion_matrix.csv')
    joined.drop(columns='_merge').to_csv(OUT/'review_with_predictions.csv',index=False,encoding='utf-8-sig')
    lines=['# Manual quality review','',f'Sampled: {len(review)}',f'Relevance judgments (yes/no): {len(judged)}',f'Explicit matches with relevance judgments: {len(explicit)}',f'Human-confirmed relevant with sentiment labels: {len(valid)}']
    if len(explicit): lines.append(f'Explicit-match precision in reviewed subset: {explicit.human_relevance.eq("yes").mean():.3f}')
    else: lines.append('Explicit-match precision: not evaluated.')
    if len(valid): lines.append(f'Sentiment accuracy in reviewed subset: {rows[0]["accuracy"]:.3f}')
    else: lines.append('Sentiment accuracy: not evaluated.')
    lines += ['', 'This is a small stratified diagnostic sample, not a representative accuracy estimate. Uncertain and blank labels are excluded. Macro-F1 includes all three labels (absent classes get zero). Human labels are not generated automatically.']
    (OUT/'quality_review.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('\n'.join(lines))

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['prepare','evaluate']); a=p.parse_args(); {'prepare':prepare,'evaluate':evaluate}[a.action]()
