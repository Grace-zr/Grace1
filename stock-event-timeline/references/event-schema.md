# Event Schema And Rules

## Output Columns

Write CSV files with exactly these columns:

```csv
date,stock,event_type,title,summary,source,source_url,confidence
```

- `date`: `YYYY-MM-DD`, the announcement or event date.
- `stock`: stock display name, not only the code.
- `event_type`: one of the configured event types. Prefer external categories
  such as `行业事件`, `社会新闻`, `政策变化`, `价格变化`, `竞品事件`, `AI产品`,
  or `市场情绪`. Use `公司公告` only for supplemental disclosure rows.
- `title`: concise source title.
- `summary`: one neutral sentence. Do not claim causality.
- `source`: human-readable source name, such as `东方财富公告` or `巨潮资讯`.
- `source_url`: link to the source detail page.
- `confidence`: `high`, `medium`, or `low`.

## Confidence

Use `high` when the source is a primary or reputable source and the event is
clearly connected to the stock's observation logic. Examples: an AI model launch
for an AI application stock, a regulator policy for a regulated industry, or a
commodity/product price change for a price-system stock.

Use `medium` when the event is industry-wide or narrative-level but plausibly
relevant, such as a competitor launch, broad sector rally, or social-news item
that raises attention without a direct link to the company.

Use `low` for generic market commentary, loosely related news, routine company
announcements, or records with incomplete date/title/source information. Do not
include low confidence events in core charts without manual review.

## Language Guardrails

Use neutral phrasing:

- "provides background for this time point"
- "is near the selected observation window"
- "may be useful as a follow-up clue"

Avoid causal or investment phrasing:

- "caused the stock price to rise"
- "proves the market confirmed the story"
- "should buy" or "should sell"
- "一定", "必然", "证明"
