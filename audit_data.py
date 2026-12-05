import json
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

RAW_DIR = Path("data/raw")

# Fixed collection window for reproducible analysis
END = datetime(2026, 12, 2, 18, 0, tzinfo=timezone.utc)
START = datetime(2026, 11, 22, 18, 0, tzinfo=timezone.utc)


def parse_date(value):
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return None
        return dt.astimezone(timezone.utc)
    except (ValueError, TypeError):
        return None


for path in sorted(RAW_DIR.glob("*.json")):
    if path.name.startswith("exa_"):
        continue

    data = json.loads(path.read_text(encoding="utf-8"))
    items = data.get("items", [])

    dates = []
    valid_dates = []
    sources = Counter()
    missing_text = 0
    valid_samples = []

    for item in items:
        timestamp = (
            item.get("writtenAt")
            or item.get("created_at")
            or item.get("date")
        )

        dt = parse_date(timestamp)

        text = " ".join(
            str(item.get(k) or "")
            for k in ["title", "text", "content"]
        ).strip()

        source = (
            item.get("stockCode")
            or item.get("channel")
            or item.get("source_query")
            or "Unknown"
        )

        sources[str(source)] += 1

        if not text:
            missing_text += 1

        if dt:
            dates.append(dt)

            if START <= dt <= END:
                valid_dates.append(dt)
                if text and len(valid_samples) < 3:
                    valid_samples.append(text[:160])

    print("\n" + "=" * 65)
    print("File:", path.name)
    print("Total records:", len(items))
    print("Sources:", dict(sources))
    print("Valid timestamps:", len(dates))
    print("Records within window:", len(valid_dates))
    print("Outside window:", len(dates) - len(valid_dates))
    print("Missing text:", missing_text)

    if dates:
        print("Earliest UTC:", min(dates))
        print("Latest UTC:", max(dates))

    print("Daily coverage:",
          dict(sorted(Counter(
              d.date().isoformat() for d in valid_dates
          ).items())))

    print("Sample text:")
    for sample in valid_samples:
        print("-", sample)

print("\nData quality check completed.")
