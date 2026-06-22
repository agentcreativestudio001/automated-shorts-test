"""파이프라인 오케스트레이터 — 5단계를 순서대로 실행한다.

크레딧 절약 원칙(가이드):
  이미지로 100% 확인 → 영상 1번에 완성.
  이 모듈은 영상 생성 직전까지(트렌드/상품/프롬프트/이미지)는 항상 돌고,
  영상 생성은 `generate_video=True` 일 때만 호출한다.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from typing import List

from . import higgsfield_client, prompt_builder
from . import coupang_partners as coupang
from . import youtube_trends as trends
from .config import DATA_DIR, Settings
from .scheduler import save_schedule, upload_slots


def run(
    settings: Settings | None = None,
    top_n: int = 8,
    generate_video: bool = False,
) -> List[dict]:
    """전체 파이프라인 실행. 스케줄 항목 리스트를 반환하고 파일로 저장."""
    settings = settings or Settings.from_env()
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    mode = "LIVE" if settings.higgsfield_ready else "DRY-RUN(목업)"
    print(f"=== 쇼츠 자동화 파이프라인 시작 [{mode}] ===")

    # ① 트렌드 수집
    trending = trends.fetch_trending_shorts(settings, top_n=top_n)
    print(f"[1] 트렌드 쇼츠 {len(trending)}개 수집")
    _dump("trending.json", [t.to_dict() for t in trending])

    # ⑤(슬롯) 업로드 일정 미리 계산
    slots = upload_slots(settings, datetime.now(), len(trending))

    schedule: List[dict] = []
    for i, trend in enumerate(trending):
        # ② 쿠팡 상품 매칭 (TOP1 사용)
        products = coupang.search_products(settings, trend.keyword, limit=3)
        product = products[0]

        # ③ 프롬프트 생성
        prompt = prompt_builder.build_prompt(
            trend, product, settings.higgsfield_element_id
        )
        meta = prompt_builder.build_youtube_metadata(trend, product)

        entry = {
            "index": i + 1,
            "upload_at": slots[i].isoformat(),
            "trend": trend.to_dict(),
            "product": product.to_dict(),
            "prompt": asdict(prompt),
            "youtube": meta,
            "image_url": "",
            "video_url": "",
            "status": "draft",
        }

        # ④ 힉스필드 생성 (이미지는 항상, 영상은 옵션)
        if generate_video:
            result = higgsfield_client.create_short_asset(
                settings,
                prompt.image_prompt,
                prompt.video_prompt,
                settings.higgsfield_element_id,
            )
            if result.get("ok"):
                entry["image_url"] = result["image_url"]
                entry["video_url"] = result["video_url"]
                entry["status"] = "scheduled"
            else:
                entry["status"] = "failed"
                entry["error"] = result
        else:
            # 크레딧 절약: 이미지만 생성해서 확인
            client = higgsfield_client.HiggsfieldClient(settings)
            img = client.wait(
                client.generate_image(
                    prompt.image_prompt, settings.higgsfield_element_id or None
                )
            )
            entry["image_url"] = img.asset_url
            entry["status"] = "image_ready"

        schedule.append(entry)
        print(
            f"  [{i+1}/{len(trending)}] {trend.title[:24]}… "
            f"→ {product.name[:18]}… ({entry['status']}) "
            f"예약 {slots[i]:%m/%d %H:%M}"
        )

    save_schedule(schedule)
    print(f"[5] 스케줄 {len(schedule)}건 저장 → data/schedule.json")
    return schedule


def _dump(name: str, obj) -> None:
    (DATA_DIR / name).write_text(
        json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8"
    )
