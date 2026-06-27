---
name: stock-event-timeline
description: Build traceable external event timelines for A-share stock visualization projects. Use when Codex needs to find, classify, verify, or export industry events, social news, policy changes, product price changes, competitor launches, AI model/application updates, sector narratives, and only secondarily company announcements around stock price time nodes into events.csv.
---

# Stock Event Timeline

## Workflow

Use this skill to create or update `events.csv` for the "我不是股神" style of
stock visualization. The primary target is outside context: industry events,
social news, policy changes, price changes, competitor/product launches, and
sector narratives. Company announcements are supplemental evidence only. Treat
all events as background context; never write that an event caused a price move.

1. Read `data/event_sources.yaml` for stock codes, aliases, external keywords,
   event types, and source preferences.
2. If the user has candidate dates from volume spikes or price moves, pass them
   with `--candidate-dates` and a window. Otherwise pass an explicit
   `--start-date` and `--end-date`.
3. Search external sources first: industry news, policy releases, media reports,
   product/price changes, competitor launches, and social-news topics.
4. Use company announcements only to supplement or verify a company-specific
   clue, not as the default explanation.
5. Run `scripts/build_events.py` from the skill folder when announcement-backed
   supplemental rows are useful.
6. Review low/medium confidence rows before using them in core charts.
5. Keep the final CSV schema exactly as documented in
   `references/event-schema.md`.

## Quick Commands

Validate the config and query plan without network:

```bash
python3 <skill-dir>/scripts/build_events.py \
  --config data/event_sources.yaml \
  --start-date 2025-01-01 \
  --end-date 2025-01-31 \
  --dry-run
```

Generate events for one stock:

```bash
python3 <skill-dir>/scripts/build_events.py \
  --config data/event_sources.yaml \
  --stocks 688981 \
  --start-date 2025-01-01 \
  --end-date 2025-03-31 \
  --out data/events.csv
```

Generate around candidate dates:

```bash
python3 <skill-dir>/scripts/build_events.py \
  --config data/event_sources.yaml \
  --stocks 002230 \
  --candidate-dates 2025-02-18,2025-03-12 \
  --window-days 7 \
  --out data/events.csv
```

## Source Strategy

Prefer source-backed records over web-search snippets. Use primary or reputable
sources for external events: regulators and ministries for policy, exchange or
data-provider pages for market facts, company/product pages for launches and
prices, and reputable media for social or industry news.

The bundled script currently uses standard-library clients for Eastmoney and
CNInfo announcement endpoints, based on public interfaces also wrapped by
AKShare. Treat its output as supplemental rows, not the main event table. For
industry/social analysis, manually or programmatically collect external source
links and then normalize them to the same CSV schema.

Read `references/event-schema.md` when changing event types, confidence rules,
or output columns.
