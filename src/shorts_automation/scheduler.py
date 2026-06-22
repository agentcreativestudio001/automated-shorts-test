"""STEP 5(스케줄) — 업로드 슬롯 계산 및 스케줄 파일 관리.

월/수/금(기본) 오전 7시 등 설정된 요일·시각으로 다음 업로드 슬롯을
순서대로 만들어 각 영상에 배정한다.
"""
from __future__ import annotations

import json
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Iterator, List

from .config import DATA_DIR, Settings

SCHEDULE_FILE = DATA_DIR / "schedule.json"


def upload_slots(settings: Settings, start: datetime, count: int) -> List[datetime]:
    """start 이후 첫 슬롯부터 count 개의 업로드 일시를 만든다."""
    days = set(settings.upload_days)
    hour = settings.upload_hour
    slots: List[datetime] = []
    cursor = datetime.combine(start.date(), time(hour=hour))
    if cursor <= start:
        cursor += timedelta(days=1)
        cursor = cursor.replace(hour=hour, minute=0, second=0, microsecond=0)
    while len(slots) < count:
        if cursor.weekday() in days:
            slots.append(cursor)
        cursor += timedelta(days=1)
        cursor = cursor.replace(hour=hour, minute=0, second=0, microsecond=0)
    return slots


def load_schedule() -> List[dict]:
    if SCHEDULE_FILE.exists():
        return json.loads(SCHEDULE_FILE.read_text(encoding="utf-8"))
    return []


def save_schedule(entries: List[dict]) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SCHEDULE_FILE.write_text(
        json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return SCHEDULE_FILE


def due_entries(now: datetime | None = None) -> List[dict]:
    """업로드 예정 시각이 지났는데 아직 업로드 안 된 항목."""
    now = now or datetime.now()
    out = []
    for e in load_schedule():
        if e.get("status") == "scheduled" and e.get("upload_at"):
            when = datetime.fromisoformat(e["upload_at"])
            if when <= now:
                out.append(e)
    return out
