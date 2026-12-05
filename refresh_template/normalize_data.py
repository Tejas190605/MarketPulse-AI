"""Normalize the frozen Dec 2 collection without calling any external APIs."""
import hashlib
import json
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import pandas as pd

START = datetime(2026, 11, 25, 12, tzinfo=timezone.utc)
END = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)
STOCKS = {
    '0700.HK': ['Tencent', '騰訊', '腾讯'],
    '9988.HK': ['Alibaba', '阿里巴巴', '阿里'],
    '3690.HK': ['Meituan', '美團', '美团'],
    '1810.HK': ['Xiaomi', '小米'],
    '1211.HK': ['BYD', '比亞迪', '比亚迪'],
    '005930.KS': ['Samsung Electronics', 'Samsung', '삼성전자', '삼성'],
    '000660.KS': ['SK Hynix', 'Hynix', '하이닉스'],
    '035420.KS': ['NAVER', '네이버'],
    '035720.KS': ['Kakao', '카카오'],
    '005380.KS': ['Hyundai Motor', '현대차', '현대자동차'],
}
CHANNELS = {'stockintelligence': 'HK', 'davidstocknew': 'KS',
            'makeit7': 'KS', 'stock_messenger': 'KS', 'hongkongstocks': 'HK', 'corevalue': 'KS', 'stockintelligencenews': 'HK'}
COLUMNS = ['ticker','source','record_id','published_at_utc','retrieved_at_utc',
           'text','url','match_type','text_type','likes','views','reposts',
           'reactions','channel_subscribers','author_followers','raw_file']


def timestamp(value):
    try:
        dt = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return dt.astimezone(timezone.utc) if dt.tzinfo is not None else None
    except (ValueError, TypeError):
        return None


def clean_text(*parts):
    text = ' '.join(dict.fromkeys(str(p).strip() for p in parts if p))
    text = unicodedata.normalize('NFKC', text)
    text = re.sub(r'https?://\S+', ' ', text, flags=re.I)
    return ' '.join(text.split())


def matches(ticker, text):
    for alias in STOCKS[ticker]:
        if alias.isascii():
            if re.search(r'(?<![A-Za-z0-9])' + re.escape(alias) + r'(?![A-Za-z0-9])', text, re.I):
                return True
        elif alias in text:
            return True
    # Do not match bare numbers: 700 may be a price rather than a ticker.
    code, exchange = ticker.split('.')
    code = code.lstrip('0')
    return bool(re.search(r'(?:\$0*' + code + r'(?!\d)|(?<!\d)0*' + code + r'\.' + exchange + r'(?!\w))', text, re.I))


def target_text(ticker, text, candidates):
    # Avoid assigning an entire multi-company message to every company.
    if len(candidates) == 1:
        return text
    clauses = re.split(r'[。！？!?;；,，\n]+', text)
    selected = []
    for part in clauses:
        part = part.strip()
        if part and matches(ticker, part) and sum(matches(t, part) for t in candidates) == 1:
            selected.append(part)
    return '。'.join(selected)


def canonical_url(value):
    if not value:
        return ''
    p = urlsplit(str(value))
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip('/'), p.query, ''))


def digest(text):
    return hashlib.sha256(text.casefold().encode('utf-8')).hexdigest()[:24]


def collect(raw):
    rows, audit = [], Counter()
    for path in sorted(raw.glob('*.json')):
        name = path.name
        if name.startswith('exa_extended_'):
            source = 'Exa'
        elif 'naver-stock' in name:
            source = 'Naver'
        elif 'lihkg' in name:
            source = 'LIHKG'
        elif 'telegram' in name:
            source = 'Telegram'
        else:
            continue
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        for item in data.get('results' if source == 'Exa' else 'items', []):
            audit[source, 'raw'] += 1
            date = timestamp(item.get({'Exa':'publishedDate','Naver':'writtenAt','LIHKG':'created_at','Telegram':'date'}[source]))
            if date is None or not START <= date < END:
                audit[source, 'invalid_or_outside_window'] += 1
                continue
            retrieved = timestamp(item.get('scrapedAt') or item.get('scraped_at') or data.get('retrieved_at'))
            if retrieved and date > retrieved:
                audit[source, 'future_timestamp'] += 1
                continue
            if source == 'Exa':
                text = clean_text(item.get('title'))
                kind = 'headline'
                ticker = data.get('ticker') or name.removeprefix('exa_extended_').removesuffix('.json')
                candidates = [ticker] if ticker in STOCKS and matches(ticker, text) else []
                match_type = 'explicit_mention'
                record_id = canonical_url(item.get('url')) or str(item.get('id') or digest(text))
            elif source == 'Naver':
                text = clean_text(item.get('title'), item.get('text'))
                kind = 'post'
                ticker = str(item.get('stockCode', '')).zfill(6) + '.KS'
                candidates = [ticker] if ticker in STOCKS else []
                match_type = 'explicit_mention' if candidates and matches(ticker, text) else 'board_only'
                record_id = str(item.get('postId') or digest(text))
            elif source == 'LIHKG':
                body = clean_text(item.get('own_text') or item.get('content'))
                text = body if item.get('reply_id') else clean_text(item.get('title'), body)
                kind = 'post' if body else 'headline'
                candidates = [t for t in STOCKS if t.endswith('.HK') and matches(t, text)]
                match_type = 'explicit_mention'
                record_id = ('reply:' + str(item['reply_id'])) if item.get('reply_id') else str(item.get('thread_id') or digest(text))
            else:
                text = clean_text(item.get('text'))
                if '即時排行' in text or '二十大成交額' in text:
                    audit[source, 'automated_ranking'] += 1
                    continue
                channel = str(item.get('channel') or '').lstrip('@').casefold()
                # Portal names in syndicated headlines are not stock mentions.
                text = re.sub(r'(?i)\bnaver\s+news\b|네이버\s*뉴스', '', text).strip()
                exchange = CHANNELS.get(channel)
                candidates = [t for t in STOCKS if exchange and t.endswith('.' + exchange) and matches(t, text)]
                match_type = 'news_or_research_channel' if channel in {'stockintelligencenews','corevalue'} else 'explicit_mention'
                kind = 'message'
                record_id = channel + ':' + str(item.get('messageId') or digest(text))
            if not text or not any(c.isalpha() for c in text):
                audit[source, 'empty_or_link_only'] += 1
                continue
            if not candidates:
                audit[source, 'no_explicit_stock_match'] += 1
                continue
            for ticker in candidates:
                scoped = target_text(ticker, text, candidates)
                if not scoped:
                    audit[source, 'ambiguous_multi_stock'] += 1
                    continue
                rows.append(dict(ticker=ticker, source=source, record_id=record_id,
                    published_at_utc=date.isoformat(), retrieved_at_utc=retrieved.isoformat() if retrieved else None,
                    text=scoped, url=item.get('url') or item.get('thread_url'), match_type=match_type,
                    text_type=kind, likes=item.get('likes', item.get('like_count')),
                    views=item.get('views'), reposts=item.get('reposts'), reactions=item.get('reactionsTotal'),
                    channel_subscribers=item.get('channelSubscribers'), author_followers=item.get('authorFollowers'), raw_file=name))
    df = pd.DataFrame(rows, columns=COLUMNS)
    if not df.empty:
        # Prefer full bodies over listings; among equivalent records use earliest retrieval. Preserve actual retrieval timestamp.
        df['_body_priority'] = df.text_type.eq('headline').astype(int)
        df = df.sort_values(['_body_priority','retrieved_at_utc','raw_file'], na_position='last').drop(columns='_body_priority')
        df = df.drop_duplicates(['ticker','source','record_id'])
        df['_text_key'] = df.text.map(digest)
        df = df.drop_duplicates(['ticker','source','_text_key']).drop(columns='_text_key')
        df = df.sort_values(['ticker','source','published_at_utc']).reset_index(drop=True)
    return df, audit


def coverage(df):
    rows = []
    for ticker in STOCKS:
        for source in (('LIHKG','Telegram','Exa') if ticker.endswith('.HK') else ('Naver','Telegram','Exa')):
            group = df[(df.ticker == ticker) & (df.source == source)]
            explicit = group[group.match_type == 'explicit_mention']
            rows.append({'ticker':ticker,'source':source,'records':len(group),
                         'explicit_matches':len(explicit),'board_only':int(group.match_type.eq('board_only').sum()),'other_review':int(group.match_type.eq('news_or_research_channel').sum()),
                         'utc_days':group.published_at_utc.str[:10].nunique(),
                         'explicit_utc_days':explicit.published_at_utc.str[:10].nunique()})
    return pd.DataFrame(rows)


def main():
    out = Path('data/processed')
    out.mkdir(parents=True, exist_ok=True)
    df, audit = collect(Path('data/raw'))
    if df.empty:
        raise RuntimeError('No eligible records. Check data/raw and the frozen window.')
    social = df[df.source != 'Exa']
    news = df[df.source == 'Exa']
    social.to_csv(out/'social_clean.csv', index=False, encoding='utf-8-sig')
    news.to_csv(out/'news_clean.csv', index=False, encoding='utf-8-sig')
    report = coverage(df)
    report.to_csv(out/'sentiment_input_coverage.csv', index=False)
    pd.DataFrame([{'source':s,'event':e,'count':n} for (s,e),n in sorted(audit.items())]).to_csv(out/'normalization_audit.csv',index=False)
    print(report.to_string(index=False))
    print('\nSocial candidates:',len(social),'News candidates:',len(news))
    print('Board-only rows are candidates for review, not verified relevance.')
    print('Saved normalized datasets. No API calls made.')

if __name__ == '__main__':
    main()
