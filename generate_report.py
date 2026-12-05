"""Generate a standalone interactive HTML report; no API calls."""
from pathlib import Path
import argparse
from html import escape
from report_data import load, rank_market, sort_rank, overall, display_table, LIMITATIONS, NAMES
from report_charts import error_chart,direction_chart,mentions_chart,sentiment_chart,price_chart
from plotly.offline import get_plotlyjs

def generate(root=Path('.')):
    data=load(root); rank=rank_market(data); metrics=overall(data)
    cov=data['feature_coverage']; p=cov[cov['mode'].eq('published')]; o=cov[cov['mode'].eq('observed')]
    best=metrics.iloc[0]; direction=metrics.loc[metrics.direction_accuracy_pct.idxmax()]
    out=Path(root)/'reports'; out.mkdir(exist_ok=True,parents=True)
    rank.to_csv(out/'market_rankings.csv',index=False)
    def table(df): return display_table(df).to_html(index=False,escape=True,na_rep='Unavailable',border=0)
    def chart(fig): return fig.to_html(full_html=False,include_plotlyjs=False,config={'responsive':True,'displaylogo':False})
    sections=[f'<h1>MarketPulse</h1><p class="lead">HKEX &amp; KRX | Historical sentiment and next-bar price research</p><p class="warning">Frozen collection. Not live market data. Forecast snapshots are unverified.</p>',
        f'<div class="stats"><div><small>Assets</small><b>{len(rank)}</b></div><div><small>Evaluated rows per model</small><b>{int(best.n)}</b></div><div><small>Lowest MAE (bps)</small><b>{best.return_mae_bps:.2f}</b></div><div><small>Best directional agreement</small><b>{direction.direction_accuracy_pct:.1f}%</b></div></div>',
        f'<h2>Market rankings</h2><p>Social counts are explicit-match stock-record pairs over the frozen collection, not unique people or live mention volumes. No matches means missing sentiment. News is shown separately. Snapshot timestamps refer to the last available price bar; sentiment rankings may include later collection-window posts. Support/resistance = minimum low / maximum high of the last six available bars. Position is not tracked.</p>']
    for exchange in ['HKEX','KRX']:
        d=rank[rank.exchange.eq(exchange)]
        sections += [f'<h3>{exchange} · by social mentions</h3>',table(sort_rank(d,'mentions')),f'<h3>{exchange} · by social sentiment</h3>',table(sort_rank(d,'sentiment'))]
    sections += [chart(mentions_chart(rank)),chart(sentiment_chart(rank)), '<h2>Model evaluation · publication-time retrospective</h2>', table(metrics[['model','n','return_mae_bps','return_rmse_bps','direction_accuracy_pct','price_mape_pct']]),chart(error_chart(data,'published')),chart(direction_chart(data,'published')),
        '<h3>Subset with social sentiment</h3>',table(overall(data,'published','social_present')[['model','n','return_mae_bps','return_rmse_bps','direction_accuracy_pct']]),'<h3>Observed retrieval-time evaluation · price only</h3>',table(overall(data,'observed')[['model','n','return_mae_bps','return_rmse_bps','direction_accuracy_pct']]),'<h2>Data coverage</h2>',f'<p>Published: {int(p.rows_with_social.sum())} social-covered model rows, {int(p.rows_with_two_social_sources.sum())} two-source rows. Observed: {int(o.rows_with_social.sum())} social-covered model rows.</p>',table(cov),'<h2>Chronological folds</h2>',table(data['backtest_folds']),'<h2>Actual vs. predicted · combined Ridge</h2>']
    sections += [chart(price_chart(data,t,'ridge_combined','published')) for t in NAMES if t in set(rank.ticker)]
    sections += ['<h2>Limitations</h2><ul>'+''.join(f'<li>{escape(x)}</li>' for x in LIMITATIONS)+'</ul>','<p>Source: local Phase 3–5 CSV outputs. No API calls or model retraining performed by this report.</p>']
    css='body{font:15px/1.55 Arial,sans-serif;color:#183344;background:#f4f7f9;margin:0}main{max-width:1200px;margin:auto;background:white;padding:32px}h1{font-size:38px;margin:0}h2{margin-top:40px;border-bottom:1px solid #ccd9df;padding-bottom:8px}h3{margin-top:24px}.lead{color:#527080}.warning{border-left:4px solid #b67a33;padding:10px;background:#faf6ee}.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}.stats div{background:#edf4f6;padding:16px}.stats b,.stats small{display:block}.stats b{font-size:28px}table{font-size:12px;border-collapse:collapse;width:100%;white-space:nowrap}th,td{padding:8px;text-align:left;border-bottom:1px solid #dde6ea}th{background:#eaf1f4} .scroll{overflow:auto;margin:12px 0}li{margin:8px 0}'
    body='\n'.join(f'<div class="scroll">{s}</div>' if s.startswith('<table') else s for s in sections)
    path=out/'marketpulse_report.html'; path.write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MarketPulse | Historical research</title><style>{css}</style><script>{get_plotlyjs()}</script></head><body><main>{body}</main></body></html>',encoding='utf-8')
    print('Saved',path); print('Saved',out/'market_rankings.csv'); return path
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--root',type=Path,default=Path('.')); generate(p.parse_args().root)
