"""STEP 4 — 힉스필드 API로 이미지 → 영상 자동 생성.

크레딧 절약 원칙(가이드)에 따라 반드시 이미지를 먼저 만들고,
확정된 이미지를 start_image 로 사용해 영상을 생성한다.

  사진 업로드(무료) → Element 생성(1회·재사용) → 이미지(저렴) → 영상(비쌈)

API 키가 없으면 목업 job 을 반환해 파이프라인 전체가 dry-run 으로 돈다.
실제 호출은 REST 기준으로 구현했으며, 응답 스키마가 다를 경우
`_extract_*` 헬퍼만 수정하면 된다. (대화형 작업은 Higgsfield MCP 툴 사용)
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Optional

import requests

from .config import Settings


@dataclass
class Job:
    id: str
    status: str  # queued | processing | completed | failed
    asset_url: str = ""
    kind: str = ""  # image | video

    @property
    def done(self) -> bool:
        return self.status in {"completed", "failed"}


class HiggsfieldClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.base = settings.higgsfield_api_base.rstrip("/")
        self.dry_run = not settings.higgsfield_ready

    # ── 내부 HTTP ──
    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.settings.higgsfield_api_key}",
            "Content-Type": "application/json",
        }

    def _post(self, path: str, payload: dict) -> dict:
        resp = requests.post(
            self.base + path, headers=self._headers(), json=payload, timeout=60
        )
        resp.raise_for_status()
        return resp.json()

    def _get(self, path: str) -> dict:
        resp = requests.get(self.base + path, headers=self._headers(), timeout=60)
        resp.raise_for_status()
        return resp.json()

    # ── 이미지 생성 (저렴 — 맘껏 테스트) ──
    def generate_image(self, prompt: str, element_id: Optional[str] = None) -> Job:
        if self.dry_run:
            return Job(
                id=f"img_{uuid.uuid4().hex[:10]}",
                status="completed",
                asset_url="https://mock.higgsfield.ai/image/sample.png",
                kind="image",
            )
        payload = {
            "prompt": prompt,
            "aspect_ratio": "9:16",
        }
        if element_id:
            payload["element_ids"] = [element_id]
        data = self._post("/v1/images/generate", payload)
        return Job(id=self._extract_id(data), status="queued", kind="image")

    # ── 영상 생성 (비쌈 — 확정 후에만) ──
    def generate_video(
        self, start_image_url: str, prompt: str, duration: Optional[int] = None
    ) -> Job:
        duration = duration or self.settings.higgsfield_video_duration
        if self.dry_run:
            return Job(
                id=f"vid_{uuid.uuid4().hex[:10]}",
                status="completed",
                asset_url="https://mock.higgsfield.ai/video/sample.mp4",
                kind="video",
            )
        payload = {
            "model": self.settings.higgsfield_video_model,
            "prompt": prompt,
            "start_image_url": start_image_url,
            "duration": duration,
            "aspect_ratio": "9:16",
        }
        data = self._post("/v1/videos/generate", payload)
        return Job(id=self._extract_id(data), status="queued", kind="video")

    # ── 작업 상태 폴링 ──
    def wait(self, job: Job, timeout: int = 600, interval: int = 10) -> Job:
        if self.dry_run or job.done:
            return job
        deadline = time.time() + timeout
        while time.time() < deadline:
            data = self._get(f"/v1/jobs/{job.id}")
            job.status = self._extract_status(data)
            if job.status == "completed":
                job.asset_url = self._extract_url(data)
                return job
            if job.status == "failed":
                return job
            time.sleep(interval)
        job.status = "failed"
        return job

    # ── 응답 파서 (스키마 변동 시 여기만 수정) ──
    @staticmethod
    def _extract_id(data: dict) -> str:
        return data.get("id") or data.get("job_id") or data.get("data", {}).get("id", "")

    @staticmethod
    def _extract_status(data: dict) -> str:
        status = data.get("status") or data.get("data", {}).get("status", "processing")
        # 다양한 표기 정규화
        return {
            "succeeded": "completed",
            "success": "completed",
            "done": "completed",
            "error": "failed",
            "in_progress": "processing",
        }.get(status, status)

    @staticmethod
    def _extract_url(data: dict) -> str:
        for key in ("output_url", "asset_url", "url", "result_url"):
            if data.get(key):
                return data[key]
        results = data.get("results") or data.get("data", {}).get("results") or []
        if results and isinstance(results, list):
            first = results[0]
            if isinstance(first, dict):
                return first.get("url", "")
        return ""


def create_short_asset(
    settings: Settings, image_prompt: str, video_prompt: str, element_id: str = ""
) -> dict:
    """이미지 → 확인 → 영상 순서로 하나의 쇼츠 영상 에셋을 만든다."""
    client = HiggsfieldClient(settings)
    eid = element_id or settings.higgsfield_element_id or None

    image = client.wait(client.generate_image(image_prompt, eid))
    if image.status != "completed" or not image.asset_url:
        return {"ok": False, "stage": "image", "job": image.__dict__}

    video = client.wait(client.generate_video(image.asset_url, video_prompt))
    if video.status != "completed" or not video.asset_url:
        return {"ok": False, "stage": "video", "job": video.__dict__}

    return {
        "ok": True,
        "image_url": image.asset_url,
        "video_url": video.asset_url,
        "dry_run": client.dry_run,
    }
