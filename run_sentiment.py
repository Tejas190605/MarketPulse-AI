"""Score the normalized text with the existing local FLAME2 implementation."""
import argparse
from pathlib import Path
import pandas as pd


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--batch-size',type=int,default=4)
    parser.add_argument('--limit',type=int,default=0,help='Run a small stratified preview without overwriting full outputs')
    args = parser.parse_args()
    if args.batch_size < 1 or args.limit < 0:
        parser.error('batch-size must be positive; limit must be nonnegative')
    from financial_sentiment import FinancialSentimentAnalyzer
    out = Path('data/processed')
    df = pd.concat([pd.read_csv(out/name, dtype={'record_id':str}) for name in ('social_clean.csv','news_clean.csv')],ignore_index=True)
    if df.empty:
        raise RuntimeError('No normalized records')
    if args.limit:
        df = df.groupby(['source','ticker'],group_keys=False).head(args.limit).reset_index(drop=True)
    analyzer = FinancialSentimentAnalyzer()
    results = []
    for start in range(0,len(df),args.batch_size):
        chunk = df.iloc[start:start+args.batch_size]
        scored = analyzer.analyze(chunk.text.tolist())
        if len(scored) != len(chunk):
            raise RuntimeError('Sentiment count mismatch')
        results.extend(scored)
        if len(results) == len(df) or start % (args.batch_size*10) == 0:
            print(f'Scored {len(results)}/{len(df)}')
    result = pd.concat([df.reset_index(drop=True), pd.DataFrame(results)],axis=1)
    assert result.sentiment_score.between(-1,1).all()
    assert result.confidence.between(0,1).all()
    assert result.sentiment.isin(['positive','negative','neutral']).all()
    name = 'sentiment_preview.csv' if args.limit else 'sentiment_results.csv'
    result.to_csv(out/name,index=False,encoding='utf-8-sig')
    print(result.groupby(['source','language','sentiment']).size().to_string())
    if not args.limit:
        # Keep board-only posts separate; no missing-source sentiment is imputed.
        coverage = result.groupby(['ticker','source','match_type']).agg(records=('record_id','size'),mean_sentiment=('sentiment_score','mean'),mean_confidence=('confidence','mean')).reset_index()
        coverage.to_csv(out/'sentiment_coverage.csv',index=False)
        sample = pd.concat([g.sample(n=min(5,len(g)),random_state=42) for _,g in result.groupby(['source','language'])],ignore_index=True)
        review = sample[['ticker','source','language','record_id','text']].copy()
        review['human_relevance']=''
        review['human_sentiment']=''
        review.to_csv(out/'manual_review.csv',index=False,encoding='utf-8-sig')
    print('Saved',out/name)

if __name__ == '__main__':
    main()
