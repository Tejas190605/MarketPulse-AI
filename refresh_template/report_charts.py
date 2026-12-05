"""Plotly visualizations shared by the dashboard and portable HTML report."""
import plotly.express as px
import plotly.graph_objects as go
from report_data import MODEL_NAMES, prediction_series, overall

def polish(fig):
    return fig.update_layout(template='plotly_white',height=350,margin=dict(l=30,r=25,t=55,b=35),font=dict(family='Arial',size=13),legend_title_text='')

def error_chart(data,mode,scope='all'):
    d=overall(data,mode,scope).copy(); d['Model']=d.model.map(MODEL_NAMES)
    fig=px.bar(d,x='return_mae_bps',y='Model',orientation='h',text_auto='.2f',title='Mean absolute return error · lower is better',labels={'return_mae_bps':'Basis points'},color_discrete_sequence=['#366d8c'])
    return polish(fig.update_yaxes(autorange='reversed'))

def direction_chart(data,mode,scope='all'):
    d=overall(data,mode,scope).copy(); d['Model']=d.model.map(MODEL_NAMES)
    fig=px.bar(d,x='direction_accuracy_pct',y='Model',orientation='h',text_auto='.1f',title='Exact three-way directional agreement',labels={'direction_accuracy_pct':'Percent'},color_discrete_sequence=['#168479'])
    return polish(fig.update_xaxes(range=[0,100]))

def mentions_chart(rank):
    return polish(px.bar(rank,x='asset',y='social_mentions',color='exchange',title='Matched social records by asset',labels={'social_mentions':'Record count','asset':'Asset'},color_discrete_sequence=['#366d8c','#168479']))

def sentiment_chart(rank):
    d=rank.dropna(subset=['social_sentiment'])
    fig=px.bar(d,x='asset',y='social_sentiment',color='exchange',title='Mean social sentiment · assets with matches only',labels={'social_sentiment':'Score (−1 to +1)','asset':'Asset'},color_discrete_sequence=['#366d8c','#168479'])
    return polish(fig.update_yaxes(range=[-1,1]))

def price_chart(data,ticker,model,mode):
    g=prediction_series(data,ticker,model,mode); fig=go.Figure()
    for col,label,color in [('target_close','Actual','#183d55'),('predicted_close','Predicted','#e68a45')]:
        fig.add_trace(go.Scatter(x=g.target_cutoff_utc,y=g[col],name=label,mode='lines+markers',line=dict(color=color)))
    fig.update_layout(title=f'{ticker} · out-of-sample next-bar close',xaxis_title='Target cutoff (UTC)',yaxis_title='HKD' if ticker.endswith('.HK') else 'KRW')
    return polish(fig)
