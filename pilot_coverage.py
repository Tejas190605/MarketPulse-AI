"""Bounded Phase 7B collection pilot, isolated from existing model inputs."""
import argparse
import json
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

from normalize_data import STOCKS, clean_text, matches, timestamp

ROOT = Path(__file__).resolve().parent
PILOT = ROOT / 'pilot_phase7b'
START = datetime(2026, 11, 25, 12, tzinfo=timezone.utc)
END = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)
CONFIG = {
    'telegram': ('lautarodelgado/telegram-channel-scraper', {
        'channels': ['hongkongstocks'], 'maxMessages': 50,
        'dateFrom': '2026-11-25', 'dateTo': '2026-12-06',
        'includeKeywords': ['騰訊','腾讯','Tencent','阿里巴巴','Alibaba','美團','美团','Meituan','小米','Xiaomi','比亞迪','比亚迪','BYD']}, .20),
    'lihkg': ('claude_code_reviewer/lihkg-scraper-en', {
        'mode': 'search', 'keywords': ['騰訊','阿里巴巴','美團','小米','比亞迪'],
        'order': 'desc_create_time', 'maxItems': 15}, .25),
    'korea': ('lautarodelgado/telegram-channel-scraper', {
        'channels': ['davidstocknew','stock_messenger'], 'maxMessages': 25,
        'dateFrom': '2026-11-25', 'dateTo': '2026-12-06',
        'includeKeywords': ['네이버','NAVER','카카오','Kakao']}, .20),
}


def collect(source):
    import probe
    actor, payload, cap = CONFIG[source]
    folder = PILOT / source
    folder.mkdir(parents=True, exist_ok=True)
    input_file = folder / 'input.json'
    input_file.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding='utf-8')
    print(f'Pilot: {source}; requested actor charge limit: USD {cap:.2f}')
    old_root = probe.ROOT
    try:
        probe.ROOT = folder
        probe.actor_probe(actor, input_file, cap)
    finally:
        probe.ROOT = old_root


def audit(base=PILOT):
    counts, seen = Counter(), set()
    for folder in sorted(base.glob('*')):
        if not folder.is_dir():
            continue
        for path in sorted((folder/'data/raw').glob('*.json')):
            data = json.loads(path.read_text(encoding='utf-8-sig'))
            items = data.get('items', [])
            if not isinstance(items, list):
                raise ValueError(f'Unexpected dataset in {path.name}')
            local = Counter()
            samples = []
            for item in items:
                local['raw'] += 1
                source = 'LIHKG' if folder.name == 'lihkg' else 'Telegram'
                exchange = '.KS' if folder.name == 'korea' else '.HK'
                dt = timestamp(item.get('created_at') if source == 'LIHKG' else item.get('date'))
                retrieved = timestamp(item.get('scraped_at') or item.get('scrapedAt') or data.get('retrieved_at'))
                if not dt or not START <= dt < END or (retrieved and dt > retrieved):
                    local['outside_or_invalid'] += 1
                    continue
                local['in_window'] += 1
                body = clean_text(item.get('own_text') or item.get('content')) if source == 'LIHKG' else clean_text(item.get('text'))
                text = clean_text(item.get('title'), body) if source == 'LIHKG' else body
                if not text or not any(c.isalpha() for c in text) or '即時排行' in text or '二十大成交額' in text:
                    local['excluded_empty_or_ranking'] += 1
                    continue
                candidates = [t for t in STOCKS if t.endswith(exchange) and matches(t, text)]
                if not candidates:
                    local['no_stock_match'] += 1
                    continue
                local['matched_records'] += 1
                local['matched_with_body'] += bool(body)
                rid = str(item.get('reply_id') or item.get('thread_id') or item.get('messageId') or text)
                if len(samples) < 5:
                    samples.append((dt.isoformat(), rid, ','.join(candidates), 'body' if body else 'title-only', text[:160]))
                for ticker in candidates:
                    key = (ticker, source, str(item.get('channel') or ''), rid)
                    if key in seen:
                        continue
                    seen.add(key)
                    counts[ticker, source] += 1
            print('\n', folder.name, path.name, dict(local))
            for sample in samples:
                print(' | '.join(sample))
    print('\nUnique candidate stock-record pairs (not manually verified)')
    for ticker in STOCKS:
        primary = 'LIHKG' if ticker.endswith('.HK') else 'Naver'
        print(ticker, primary, counts[ticker, primary], 'Telegram', counts[ticker, 'Telegram'])
    print('Pilot only: existing processed data and predictions were not modified.')
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collect', choices=CONFIG)
    args = parser.parse_args()
    if args.collect:
        try:
            collect(args.collect)
        except Exception as exc:
            print('Collection failed:', type(exc).__name__, '(check actor input, connectivity and credits).')
            raise SystemExit(1) from None
    audit()


if __name__ == '__main__':
    main()
