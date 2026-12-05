import json
import re
import pandas as pd

from pathlib import Path
from collections import defaultdict

RAW = Path("data/raw")
START = pd.Timestamp("2026-11-22T18:00:00Z")
END = pd.Timestamp("2026-12-02T18:00:00Z")

STOCKS = {
    "0700.HK": ["Tencent", "騰訊", "腾讯"],
    "9988.HK": ["Alibaba", "阿里巴巴", "阿里"],
    "3690.HK": ["Meituan", "美團", "美团"],
    "1810.HK": ["Xiaomi", "小米"],
    "1211.HK": ["BYD", "比亞迪", "比亚迪"],
    "005930.KS": ["Samsung", "삼성전자"],
    "000660.KS": ["SK Hynix", "하이닉스"],
    "035420.KS": ["NAVER", "네이버"],
    "035720.KS": ["Kakao", "카카오"],
    "005380.KS": ["Hyundai Motor", "현대차", "현대자동차"]
}

counts = defaultdict(set)


def valid_date(value):
    if not value:
        return False

    try:
        dt = pd.Timestamp(value)

        if dt.tzinfo is None:
            return False

        return START <= dt <= END
    except (ValueError, TypeError):
        return False


def matches(ticker, aliases, text):
    code = ticker.split(".")[0].lstrip("0")

    return (
        any(alias.casefold() in text.casefold()
            for alias in aliases)
        or bool(re.search(
            r"(?<!\d)0*" + code + r"(?!\d)", text
        ))
    )


for path in RAW.glob("*.json"):

    if path.name.startswith("exa_"):
        continue

    data = json.loads(path.read_text(encoding="utf-8"))

    for item in data.get("items", []):

        timestamp = (
            item.get("writtenAt")
            or item.get("created_at")
            or item.get("date")
        )

        if not valid_date(timestamp):
            continue

        text = " ".join(
            str(item.get(k) or "")
            for k in ["title", "text", "content"]
        ).strip()

        text = re.sub(r"https?://\S+", "", text).strip()

        if not text:
            continue

        if "naver-stock" in path.name:
            source = "Naver"
            ticker = str(item.get("stockCode", "")) + ".KS"

            if ticker in STOCKS:
                counts[ticker, source].add(
                    str(item.get("postId") or text)
                )

        elif "lihkg" in path.name:
            source = "LIHKG"

            for ticker, aliases in STOCKS.items():
                if ticker.endswith(".HK") and matches(
                    ticker, aliases, text
                ):
                    counts[ticker, source].add(
                        str(item.get("reply_id")
                            or item.get("thread_id")
                            or text)
                    )

        elif "telegram" in path.name:
            source = "Telegram"

            # Exclude automated stock ranking messages
            if "即時排行" in text or "二十大成交額" in text:
                continue

            channel = item.get("channel", "")
            exchange = ".HK" if channel == "StockIntelligence" else ".KS"

            for ticker, aliases in STOCKS.items():
                if ticker.endswith(exchange) and matches(
                    ticker, aliases, text
                ):
                    counts[ticker, source].add(
                        str(channel) + ":" +
                        str(item.get("messageId") or text)
                    )


rows = []

for ticker in STOCKS:

    price_file = RAW / f"price_{ticker}.csv"
    news_file = RAW / f"exa_extended_{ticker}.json"

    price_count = 0
    window_prices = 0
    news_count = 0
    valid_news = 0

    if price_file.exists():
        prices = pd.read_csv(price_file)
        price_count = len(prices)

        dates = pd.to_datetime(
            prices["bar_start_utc"],
            utc=True,
            errors="coerce"
        )

        window_prices = int(
            ((dates >= START) & (dates <= END)).sum()
        )

    if news_file.exists():
        news = json.loads(
            news_file.read_text(encoding="utf-8")
        ).get("results", [])

        news_count = len(news)

        valid_news = sum(
            valid_date(n.get("publishedDate"))
            for n in news
        )

    primary = "LIHKG" if ticker.endswith(".HK") else "Naver"

    rows.append({
        "Ticker": ticker,
        "Price bars": price_count,
        "Window bars": window_prices,
        "News": news_count,
        "Dated news": valid_news,
        primary: len(counts[ticker, primary]),
        "Telegram": len(counts[ticker, "Telegram"])
    })


summary = pd.DataFrame(rows).fillna(0)

print("\nFINAL DATA COLLECTION SUMMARY\n")
print(summary.to_string(index=False))

output = Path("data/processed")
output.mkdir(parents=True, exist_ok=True)

summary.to_csv(
    output / "collection_summary.csv",
    index=False
)

print("\nSummary saved successfully.")
print("Phase 2 collection checkpoint saved.")
