#!/usr/bin/env python3
"""유튜브 쇼츠 자동화 CLI.

사용 예:
  python main.py run                 # 트렌드→상품→프롬프트→이미지(목업 가능)
  python main.py run --video         # 영상까지 생성 (크레딧 소모)
  python main.py run --top 5         # 상위 5개만
  python main.py schedule            # 현재 스케줄 표로 출력
  python main.py upload-due          # 예약시각 지난 항목 업로드
  python main.py daemon              # 스케줄러 상주(자동 업로드)
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from shorts_automation import pipeline  # noqa: E402
from shorts_automation.config import Settings  # noqa: E402
from shorts_automation.scheduler import due_entries, load_schedule, save_schedule  # noqa: E402
from shorts_automation import youtube_upload  # noqa: E402

_WD = ["월", "화", "수", "목", "금", "토", "일"]


def cmd_run(args):
    pipeline.run(top_n=args.top, generate_video=args.video)


def cmd_schedule(args):
    rows = load_schedule()
    if not rows:
        print("스케줄이 비어 있습니다. 먼저 `python main.py run` 을 실행하세요.")
        return
    print(f"{'날짜':<16}{'주제':<28}{'상품':<22}{'상태'}")
    print("-" * 78)
    for e in rows:
        when = datetime.fromisoformat(e["upload_at"])
        label = f"{when:%m/%d}({_WD[when.weekday()]}) {when:%H:%M}"
        title = e["trend"]["title"][:24]
        product = e["product"]["name"][:18]
        print(f"{label:<16}{title:<28}{product:<22}{e['status']}")


def cmd_upload_due(args):
    settings = Settings.from_env()
    rows = load_schedule()
    due = due_entries()
    if not due:
        print("업로드할 예정 항목이 없습니다.")
        return
    for e in due:
        if not e.get("video_url"):
            print(f"  [skip] 영상 미생성: {e['trend']['title'][:20]}")
            continue
        res = youtube_upload.upload_video(
            settings,
            e["video_url"],
            e["youtube"]["title"],
            e["youtube"]["description"],
            e["youtube"]["tags"],
            _to_rfc3339(e["upload_at"]),
        )
        if res.get("ok"):
            e["status"] = "uploaded"
            e["youtube_video_id"] = res["video_id"]
            print(f"  [ok] {e['trend']['title'][:20]} → {res['video_id']}")
    save_schedule(rows)


def cmd_daemon(args):
    from apscheduler.schedulers.blocking import BlockingScheduler

    settings = Settings.from_env()
    sched = BlockingScheduler(timezone=settings.upload_timezone)

    @sched.scheduled_job("interval", minutes=10)
    def _tick():
        print(f"[daemon] {datetime.now():%H:%M} 업로드 예정 점검")
        cmd_upload_due(args)

    print("[daemon] 10분 간격 업로드 점검 시작 (Ctrl+C 종료)")
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        print("[daemon] 종료")


def _to_rfc3339(iso: str) -> str:
    """로컬 ISO → UTC RFC3339 (YouTube publishAt 형식)."""
    from datetime import timezone

    dt = datetime.fromisoformat(iso).astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def main():
    p = argparse.ArgumentParser(description="유튜브 쇼츠 자동화")
    sub = p.add_subparsers(dest="command", required=True)

    r = sub.add_parser("run", help="파이프라인 실행")
    r.add_argument("--top", type=int, default=8, help="상위 N개 트렌드")
    r.add_argument("--video", action="store_true", help="영상까지 생성(크레딧 소모)")
    r.set_defaults(func=cmd_run)

    s = sub.add_parser("schedule", help="스케줄 표 출력")
    s.set_defaults(func=cmd_schedule)

    u = sub.add_parser("upload-due", help="예약시각 지난 항목 업로드")
    u.set_defaults(func=cmd_upload_due)

    d = sub.add_parser("daemon", help="스케줄러 상주")
    d.set_defaults(func=cmd_daemon)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
