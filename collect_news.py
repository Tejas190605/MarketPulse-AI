import os
import json
import time
import requests

from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("EXA_API_KEY")

if not API_KEY:
    raise RuntimeError("EXA_API_KEY is missing")

OUTPUT = Path("data/raw")
OUTPUT.mkdir(parents=True, exist_ok=True)

STOCKS = {
    "0700.HK": "Tencent Holdings",
    "9988.HK": "Alibaba Group",
    "3690.HK": "Meituan",
    "1810.HK": "Xiaomi Corporation",
    "1211.HK": "BYD Company",
    "005930.KS": "Samsung Electronics",
    "000660.KS": "SK Hynix",
    "035420.KS": "NAVER Corporation",
    "035720.KS": "Kakao Corporation",
    "005380.KS": "Hyundai Motor"
}

START = "2026-11-22T18:00:00Z"
END = "2026-12-02T18:00:00Z"

headers = {
    "x-api-key": API_KEY,
    "Content-Type": "application/json"
}

total = 0

for ticker, company in STOCKS.items():

    payload = {
        "query": f"{company} {ticker} stock financial news earnings outlook",
        "type": "auto",
        "category": "news",
        "numResults": 15,
        "startPublishedDate": START,
        "endPublishedDate": END,
        "contents": {
            "text": True
        }
    }

    try:
        response = requests.post(
            "https://api.exa.ai/search",
            headers=headers,
            json=payload,
            timeout=60
        )

        response.raise_for_status()

        data = response.json()
        results = data.get("results", [])

        output = {
            "ticker": ticker,
            "company": company,
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "results": results
        }

        path = OUTPUT / f"exa_extended_{ticker}.json"

        path.write_text(
            json.dumps(
                output,
                ensure_ascii=False,
                indent=2
            ),
            encoding="utf-8"
        )

        total += len(results)

        print(f"{ticker}: {len(results)} news articles")

    except requests.RequestException as error:
        print(f"{ticker}: Failed - {type(error).__name__}")

        status = getattr(error.response, "status_code", None)

        if status in (401, 403, 429):
            print(f"HTTP {status}. Stopping collection.")
            break

    time.sleep(1)

print(f"\nTotal news articles: {total}")
print("News collection completed.")
