#!/usr/bin/env python3
"""Build a source-backed events.csv for A-share stock visualization."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


OUTPUT_COLUMNS = [
    "date",
    "stock",
    "event_type",
    "title",
    "summary",
    "source",
    "source_url",
    "confidence",
]

EASTMONEY_CATEGORY_MAP = {
    "全部": "0",
    "财务报告": "1",
    "融资公告": "2",
    "风险提示": "3",
    "信息变更": "4",
    "重大事项": "5",
    "资产重组": "6",
    "持股变动": "7",
}

CNINFO_CATEGORY_MAP = {
    "年报": "category_ndbg_szsh",
    "半年报": "category_bndbg_szsh",
    "一季报": "category_yjdbg_szsh",
    "三季报": "category_sjdbg_szsh",
    "业绩预告": "category_yjygjxz_szsh",
    "权益分派": "category_qyfpxzcs_szsh",
    "董事会": "category_dshgg_szsh",
    "监事会": "category_jshgg_szsh",
    "股东大会": "category_gddh_szsh",
    "日常经营": "category_rcjy_szsh",
    "公司治理": "category_gszl_szsh",
    "重大事项": "category_rcjy_szsh",
    "风险提示": "category_fxts_szsh",
}


class EventBuildError(RuntimeError):
    """Raised for actionable user-facing build errors."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build events.csv from Eastmoney and CNInfo announcements."
    )
    parser.add_argument("--config", default="data/event_sources.yaml")
    parser.add_argument("--out", default="data/events.csv")
    parser.add_argument("--stocks", default="", help="Comma-separated codes or names.")
    parser.add_argument("--start-date", help="YYYY-MM-DD")
    parser.add_argument("--end-date", help="YYYY-MM-DD")
    parser.add_argument(
        "--candidate-dates",
        default="",
        help="Comma-separated YYYY-MM-DD dates to expand into query windows.",
    )
    parser.add_argument("--window-days", type=int, default=None)
    parser.add_argument(
        "--sources",
        default="",
        help="Comma-separated source names. Defaults to config sources.",
    )
    parser.add_argument("--max-pages", type=int, default=3)
    parser.add_argument("--sleep", type=float, default=0.15)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--fail-on-empty", action="store_true")
    return parser.parse_args()


def load_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise EventBuildError(f"Config not found: {path}")
    text = path.read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise EventBuildError(
            "Config must be JSON-compatible YAML because this script has no "
            f"PyYAML dependency. JSON parse failed: {exc}"
        ) from exc


def parse_date(value: str) -> dt.date:
    try:
        return dt.datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise EventBuildError(f"Invalid date {value!r}; use YYYY-MM-DD.") from exc


def date_to_yyyymmdd(value: dt.date) -> str:
    return value.strftime("%Y%m%d")


def date_to_iso_from_any(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        try:
            return (
                dt.datetime.fromtimestamp(value / 1000, tz=dt.timezone.utc)
                .astimezone(dt.timezone(dt.timedelta(hours=8)))
                .date()
                .isoformat()
            )
        except (OverflowError, OSError, ValueError):
            return ""
    text = str(value).strip()
    if not text:
        return ""
    if text.isdigit() and len(text) >= 12:
        return date_to_iso_from_any(int(text))
    return text[:10].replace("/", "-")


def resolve_window(args: argparse.Namespace, config: dict[str, Any]) -> tuple[dt.date, dt.date]:
    if args.candidate_dates:
        dates = [parse_date(item.strip()) for item in args.candidate_dates.split(",") if item.strip()]
        if not dates:
            raise EventBuildError("--candidate-dates was provided but no dates were parsed.")
        window_days = args.window_days
        if window_days is None:
            window_days = int(config.get("default_window_days", 7))
        start = min(dates) - dt.timedelta(days=window_days)
        end = max(dates) + dt.timedelta(days=window_days)
        return start, end
    if not args.start_date or not args.end_date:
        raise EventBuildError("Provide --start-date/--end-date or --candidate-dates.")
    return parse_date(args.start_date), parse_date(args.end_date)


def select_stocks(config: dict[str, Any], selector: str) -> list[dict[str, Any]]:
    stocks = config.get("stocks", [])
    if not selector:
        return stocks
    wanted = {item.strip() for item in selector.split(",") if item.strip()}
    selected = []
    for stock in stocks:
        identifiers = {stock.get("code", ""), stock.get("name", "")}
        identifiers.update(stock.get("aliases", []))
        if wanted & identifiers:
            selected.append(stock)
    missing = sorted(wanted - {v for s in selected for v in [s.get("code", ""), s.get("name", ""), *s.get("aliases", [])]})
    if missing:
        raise EventBuildError(f"Unknown stock selector(s): {', '.join(missing)}")
    return selected


def request_json(url: str, params: dict[str, Any] | None = None, data: dict[str, Any] | None = None) -> dict[str, Any]:
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    body = None
    method = "GET"
    if data is not None:
        body = urllib.parse.urlencode(data).encode("utf-8")
        method = "POST"
    req = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={
            "User-Agent": "Mozilla/5.0 stock-event-timeline/1.0",
            "Referer": "https://data.eastmoney.com/",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_eastmoney(stock: dict[str, Any], start: dt.date, end: dt.date, max_pages: int, sleep: float) -> list[dict[str, str]]:
    code = stock["code"]
    rows: list[dict[str, str]] = []
    url = "https://np-anotice-stock.eastmoney.com/api/security/ann"
    params = {
        "sr": "-1",
        "page_size": "100",
        "page_index": "1",
        "ann_type": "A",
        "client_source": "web",
        "f_node": EASTMONEY_CATEGORY_MAP["全部"],
        "s_node": "0",
        "stock_list": code,
        "begin_time": start.isoformat(),
        "end_time": end.isoformat(),
    }
    for page in range(1, max_pages + 1):
        params["page_index"] = str(page)
        payload = request_json(url, params=params)
        data = payload.get("data") or {}
        items = data.get("list") or []
        for item in items:
            art_code = str(item.get("art_code") or "").strip()
            title = clean_title(item.get("title", ""))
            date = date_to_iso_from_any(item.get("notice_date") or item.get("display_time") or item.get("eiTime"))
            source_url = f"https://data.eastmoney.com/notices/detail/{code}/{art_code}.html" if art_code else ""
            rows.append(
                {
                    "date": date,
                    "stock": stock["name"],
                    "title": title,
                    "source": "东方财富公告",
                    "source_url": source_url,
                    "raw_type": extract_eastmoney_type(item),
                }
            )
        if len(items) < 100:
            break
        time.sleep(sleep)
    return rows


def extract_eastmoney_type(item: dict[str, Any]) -> str:
    columns = item.get("columns") or []
    if columns and isinstance(columns, list):
        first = columns[0]
        if isinstance(first, dict):
            return str(first.get("column_name") or "")
    return ""


def fetch_cninfo_org_map() -> dict[str, str]:
    payload = request_json("http://www.cninfo.com.cn/new/data/szse_stock.json")
    stocks = payload.get("stockList") or []
    return {str(item.get("code")): str(item.get("orgId")) for item in stocks if item.get("code")}


def fetch_cninfo(
    stock: dict[str, Any],
    start: dt.date,
    end: dt.date,
    max_pages: int,
    sleep: float,
    org_map: dict[str, str],
) -> list[dict[str, str]]:
    code = stock["code"]
    org_id = org_map.get(code)
    if not org_id:
        return []
    rows: list[dict[str, str]] = []
    url = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
    payload = {
        "pageNum": "1",
        "pageSize": "30",
        "column": "szse",
        "tabName": "fulltext",
        "plate": "",
        "stock": f"{code},{org_id}",
        "searchkey": "",
        "secid": "",
        "category": "",
        "trade": "",
        "seDate": f"{start.isoformat()}~{end.isoformat()}",
        "sortName": "",
        "sortType": "",
        "isHLtitle": "true",
    }
    for page in range(1, max_pages + 1):
        payload["pageNum"] = str(page)
        data = request_json(url, data=payload)
        items = data.get("announcements") or []
        for item in items:
            title = clean_title(item.get("announcementTitle", ""))
            announcement_id = str(item.get("announcementId") or "")
            row_date = date_to_iso_from_any(item.get("announcementTime"))
            source_url = (
                "http://www.cninfo.com.cn/new/disclosure/detail?"
                + urllib.parse.urlencode(
                    {
                        "stockCode": code,
                        "announcementId": announcement_id,
                        "orgId": str(item.get("orgId") or org_id),
                        "announcementTime": row_date,
                    }
                )
            )
            rows.append(
                {
                    "date": row_date,
                    "stock": stock["name"],
                    "title": title,
                    "source": "巨潮资讯",
                    "source_url": source_url,
                    "raw_type": "",
                }
            )
        if len(items) < 30:
            break
        time.sleep(sleep)
    return rows


def clean_title(value: Any) -> str:
    return str(value or "").replace("<em>", "").replace("</em>", "").strip()


def classify_event(row: dict[str, str], stock: dict[str, Any], config: dict[str, Any]) -> str:
    text = f"{row.get('title', '')} {row.get('raw_type', '')}"
    preferred = stock.get("preferred_event_types", [])
    best = ""
    for rule in config.get("event_type_rules", []):
        event_type = rule.get("event_type", "")
        if any(keyword in text for keyword in rule.get("keywords", [])):
            if event_type in preferred:
                return event_type
            if not best:
                best = event_type
    return best or "公司公告"


def has_stock_relevance(row: dict[str, str], stock: dict[str, Any]) -> bool:
    text = f"{row.get('title', '')} {row.get('raw_type', '')}"
    return any(keyword in text for keyword in stock.get("keywords", []))


def score_confidence(row: dict[str, str], stock: dict[str, Any], event_type: str) -> str:
    title = row.get("title", "")
    if not row.get("date") or not title or not row.get("source_url"):
        return "low"
    if has_stock_relevance(row, stock):
        return "high"
    if event_type in stock.get("preferred_event_types", []) and event_type != "公司公告":
        return "high"
    if any(token in title for token in ["公告", "报告", "董事会", "股东大会", "风险提示"]):
        return "medium"
    return "low"


def normalize_rows(rows: list[dict[str, str]], stock: dict[str, Any], config: dict[str, Any]) -> list[dict[str, str]]:
    normalized = []
    for row in rows:
        title = row.get("title", "")
        if not title:
            continue
        event_type = classify_event(row, stock, config)
        source = row.get("source", "")
        summary = f"{source}披露的「{title}」可作为该时间点附近的背景线索。"
        normalized.append(
            {
                "date": row.get("date", ""),
                "stock": stock["name"],
                "event_type": event_type,
                "title": title,
                "summary": summary,
                "source": source,
                "source_url": row.get("source_url", ""),
                "confidence": score_confidence(row, stock, event_type),
            }
        )
    return normalized


def dedupe(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[tuple[str, str, str, str]] = set()
    result = []
    for row in sorted(rows, key=lambda item: (item["stock"], item["date"], item["title"], item["source"])):
        key = (row["stock"], row["date"], row["title"], row["source_url"])
        if key in seen:
            continue
        seen.add(key)
        result.append(row)
    return result


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in OUTPUT_COLUMNS})


def main() -> int:
    args = parse_args()
    try:
        config = load_config(Path(args.config))
        stocks = select_stocks(config, args.stocks)
        if not stocks:
            raise EventBuildError("No stocks selected.")
        start, end = resolve_window(args, config)
        sources = [item.strip() for item in (args.sources or ",".join(config.get("sources", []))).split(",") if item.strip()]
        if args.dry_run:
            print(f"Config: {args.config}")
            print(f"Window: {start.isoformat()} to {end.isoformat()}")
            print(f"Sources: {', '.join(sources)}")
            print("Stocks:")
            for stock in stocks:
                print(f"- {stock['code']} {stock['name']} keywords={','.join(stock.get('keywords', [])[:4])}")
            return 0

        all_rows: list[dict[str, str]] = []
        cninfo_org_map: dict[str, str] | None = None
        for stock in stocks:
            if "eastmoney" in sources:
                try:
                    raw = fetch_eastmoney(stock, start, end, args.max_pages, args.sleep)
                    all_rows.extend(normalize_rows(raw, stock, config))
                except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                    print(f"[warn] Eastmoney failed for {stock['code']} {stock['name']}: {exc}", file=sys.stderr)
            if "cninfo" in sources:
                try:
                    if cninfo_org_map is None:
                        cninfo_org_map = fetch_cninfo_org_map()
                    raw = fetch_cninfo(stock, start, end, args.max_pages, args.sleep, cninfo_org_map)
                    all_rows.extend(normalize_rows(raw, stock, config))
                except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                    print(f"[warn] CNInfo failed for {stock['code']} {stock['name']}: {exc}", file=sys.stderr)

        rows = dedupe(all_rows)
        if not rows and args.fail_on_empty:
            raise EventBuildError("No events found.")
        write_csv(Path(args.out), rows)
        print(f"Wrote {len(rows)} events to {args.out}")
        return 0
    except EventBuildError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
