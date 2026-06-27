# Stock Event Timeline Skill

A Codex skill for building traceable external event timelines around A-share
stock price nodes. It is designed for data visualization and research projects
that need to ask:

> What industry events, social news, policy changes, product/price changes, or
> competitor events happened near this stock's price or volume turning point?

The skill outputs event rows in this CSV schema:

```csv
date,stock,event_type,title,summary,source,source_url,confidence
```

## What It Is For

- Mapping stock turning points to external event candidates.
- Building `events.csv` for visualization pages and event timelines.
- Keeping event interpretation cautious: events are clues, not proof of
  causality.
- Supporting Chinese stock storytelling projects such as "我不是股神".

## What It Is Not

- It is not an investment recommendation tool.
- It does not prove that an event caused a price movement.
- It should not be used to produce buy/sell advice.

## Repository Layout

```text
stock-event-timeline/
  SKILL.md
  agents/openai.yaml
  references/event-schema.md
  scripts/build_events.py
examples/
  event_sources.yaml
  kdx-external-event-notes.csv
```

## Install In Codex

After this repository is on GitHub, install the skill with Codex's skill
installer:

```bash
python3 ~/.codex/skills/.system/skill-installer/scripts/install-skill-from-github.py \
  --repo <owner>/stock-event-timeline-skill \
  --path stock-event-timeline
```

Restart Codex after installing.

## Quick Use

Copy `examples/event_sources.yaml` into your project, then ask Codex:

```text
Use $stock-event-timeline to find external events around 科大讯飞 2024-11-11 and 2026-01-12, and output events.csv rows.
```

For announcement-backed supplemental rows, run:

```bash
python3 stock-event-timeline/scripts/build_events.py \
  --config examples/event_sources.yaml \
  --stocks 002230 \
  --candidate-dates 2024-11-11,2026-01-12 \
  --window-days 14 \
  --out events.csv
```

The bundled script uses only Python standard-library modules.

## Example Rows

```csv
date,stock,event_type,title,summary,source,source_url,confidence
2024-11-11,科大讯飞,竞品事件,字节跳动豆包加入 AI 视频生成功能,豆包强化 AI 视频生成能力，可作为科大讯飞 AI 应用叙事的外部竞品和行业热度线索。,Reuters,https://www.reuters.com/technology/artificial-intelligence/bytedance-adds-video-generator-chinas-most-popular-ai-app-2024-11-11/,中
2026-01-09,科大讯飞,行业事件,MiniMax 港股上市首日大涨,中国 AI 公司密集上市提高市场对大模型应用商业化的关注，可作为 AI 应用股热度背景。,Financial Times,https://www.ft.com/content/a4fc6106-5a61-4a89-9400-c17c87fb1920,中
```

## Event Types

Common event types include:

- `行业事件`
- `社会新闻`
- `政策变化`
- `价格变化`
- `竞品事件`
- `AI产品`
- `市场情绪`
- `公司公告` as supplemental evidence only

## License

MIT.
