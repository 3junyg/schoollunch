# -*- coding: utf-8 -*-
"""D-day 일정: 설정에 적은 '날짜 이름' 목록에서 다가오는 일정을 골라 'D-12' 형태로 만든다."""
import datetime
import re

MAX_EVENTS = 20
MAX_NAME = 30
_LINE = re.compile(r"^\s*(\d{4})[-./](\d{1,2})[-./](\d{1,2})\.?\s+(.+?)\s*$")


def parse_line(line: str):
    """'2026-12-15 기말고사' / '2026.12.15 기말고사' → {"date": "2026-12-15", "name": "기말고사"}."""
    match = _LINE.match(str(line))
    if not match:
        return None
    try:
        day = datetime.date(int(match[1]), int(match[2]), int(match[3]))
    except ValueError:
        return None
    return {"date": day.isoformat(), "name": match[4][:MAX_NAME]}


def normalize(events) -> list:
    """설정 파일에서 읽은 값을 안전한 목록으로 정리한다 (깨진 항목은 버림)."""
    if not isinstance(events, list):
        return []
    result = []
    for item in events:
        if isinstance(item, str):
            item = parse_line(item)
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).strip()[:MAX_NAME]
        try:
            day = datetime.date.fromisoformat(str(item.get("date", "")))
        except ValueError:
            continue
        if name:
            result.append({"date": day.isoformat(), "name": name})
    result.sort(key=lambda e: e["date"])
    return result[:MAX_EVENTS]


def label(days: int) -> str:
    return "D-DAY" if days == 0 else f"D-{days}"


def upcoming(events, today: datetime.date = None, limit: int = 2) -> list:
    """오늘 이후(오늘 포함) 일정 중 가까운 순서로 [(\"D-12\", \"기말고사\"), ...]."""
    today = today or datetime.date.today()
    items = []
    for event in normalize(events):
        days = (datetime.date.fromisoformat(event["date"]) - today).days
        if days >= 0:
            items.append((label(days), event["name"]))
    return items[:limit]


def text(events, today: datetime.date = None, limit: int = 2) -> str:
    return "  ·  ".join(f"{tag} {name}" for tag, name in upcoming(events, today, limit))
