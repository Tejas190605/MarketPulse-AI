"""Small live integration probes. No market forecasts are generated here."""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / '.env')


def utc_window(days=10):
    end = datetime.now(timezone.utc)
    return (end - timedelta(days=days)).isoformat(), end.isoformat()


def asset_for(ticker):
    assets = json.loads((ROOT / 'assets.json').read_text(encoding='utf-8'))
    return next(a for a in assets if a['ticker'] == ticker)


def key(name):
    value = os.environ.get(name, '').strip()
    if not value:
        raise ValueError(f'{name} is missing. Add it to your local .env file.')
    return value


def save_json(filename, records):
    folder = ROOT / 'data' / 'raw'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / filename
    path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Saved {path.relative_to(ROOT)}')


def exa_probe(ticker):
    asset = asset_for(ticker)
    start, end = utc_window()
    response = requests.post('https://api.exa.ai/search',
        headers={'x-api-key': key('EXA_API_KEY')},
        json={'query': f"{asset['name']} {ticker} stock financial news",
              'category': 'news', 'numResults': 5,
              'startPublishedDate': start, 'endPublishedDate': end,
              'contents': {'highlights': True}}, timeout=60)
    response.raise_for_status()
    result = response.json()
    save_json(f'exa_{ticker}.json', {'retrieved_at': end, 'start': start, 'result': result})
    print('News results:', len(result.get('results', [])))


def actor_probe(actor, input_file, max_charge):
    # Input is supplied by the user from the actor's own current input page.
    # Never assume all actors accept the same input fields.
    if max_charge <= 0:
        raise ValueError('Charge cap must be positive.')
    actor_id = quote(actor.replace('/', '~'), safe='~')
    payload = json.loads(Path(input_file).read_text(encoding='utf-8-sig'))
    response = requests.post(
        f'https://api.apify.com/v2/acts/{actor_id}/run-sync-get-dataset-items',
        headers={'Authorization': f"Bearer {key('APIFY_TOKEN')}"},
        params={'maxTotalChargeUsd': max_charge, 'timeout': 120},
        json=payload, timeout=150)
    response.raise_for_status()
    records = response.json()
    _, end = utc_window()
    safe_name = actor.replace('/', '_').replace('~', '_')
    save_json(f'{safe_name}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json',
              {'actor': actor, 'retrieved_at': end, 'items': records})
    print('Rows:', len(records))
    if isinstance(records, list) and records and isinstance(records[0], dict):
        print('First record fields:', ', '.join(records[0]))


def price_probe(ticker):
    import yfinance as yf
    asset_for(ticker)
    prices = yf.Ticker(ticker).history(period='1mo', interval='1h', auto_adjust=False)
    if prices.empty:
        raise RuntimeError(f'No hourly bars returned for {ticker}')
    if prices.index.tz is None:
        raise RuntimeError('Price timestamps have no time zone; inspect before using them.')
    prices.index = prices.index.tz_convert('UTC')
    prices.index.name = 'bar_start_utc'
    folder = ROOT / 'data' / 'raw'
    folder.mkdir(parents=True, exist_ok=True)
    prices.to_csv(folder / f'price_{ticker}.csv')
    print(f'Saved {len(prices)} hourly bars for {ticker}. Inspect session boundaries before modeling.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('check')
    for name in ('exa', 'price'):
        p = sub.add_parser(name)
        p.add_argument('ticker')
    p = sub.add_parser('actor')
    p.add_argument('actor')
    p.add_argument('input_file')
    p.add_argument('--max-charge', type=float, default=0.1)
    args = parser.parse_args()
    try:
        if args.command == 'check':
            for name in ('APIFY_TOKEN', 'EXA_API_KEY'):
                print(f'{name}: {"configured" if os.environ.get(name, "").strip() else "missing"}')
        elif args.command == 'exa':
            exa_probe(args.ticker)
        elif args.command == 'price':
            price_probe(args.ticker)
        else:
            actor_probe(args.actor, args.input_file, args.max_charge)
    except requests.HTTPError as exc:
        # Do not echo headers or credentials into logs.
        parser.exit(1, f'API returned HTTP {exc.response.status_code}. Check key, input and credits.\n')
    except (ValueError, RuntimeError, StopIteration, OSError, requests.RequestException) as exc:
        parser.exit(1, f'Probe failed: {type(exc).__name__}. Check configuration and connectivity.\n')


if __name__ == '__main__':
    main()
