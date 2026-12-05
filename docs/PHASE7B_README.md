# Phase 7B collection pilot

This isolated pilot uses the existing probe.py and normalize_data.py. It does not replace the original December 2 data, reports or forecast verification. The pilot window is November 25, 2026 12:00 UTC through December 5, 2026 12:00 UTC (exclusive). Actor date filters are deliberately broader; local audit applies the exact UTC window.

Run one collection at a time; inspect Apify pricing/credits first. The requested charge caps are not guarantees against every type of platform cost. No API calls occur without --collect. Do not retry empty results repeatedly. Raw responses remain under pilot_phase7b/<source>/data/raw. Do not merge them into the frozen original analysis. LIHKG title-only matches are not full discussion text, and Telegram commentary may be publisher news rather than retail investor opinion. Review real examples before integrating. Naver is not collected in this pilot, so its zero counts in the pilot are not evidence of zero existing coverage.

The next step after actual pilot results is to select useful sources, collect full relevant LIHKG threads with bounded charges where necessary, update the channel allowlist, and refresh the full pipeline in a separate dataset with a consistent ten-day cutoff. No live scraping or real-data validation was performed while preparing this patch.
