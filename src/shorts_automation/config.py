"""환경설정 로딩.

`.env` 파일과 OS 환경변수에서 설정을 읽어 `Settings` 로 묶는다.
필수 키가 비어 있으면 자동으로 dry-run(목업) 모드로 떨어진다.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # python-dotenv 미설치 시에도 동작
    pass


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
CONFIG_DIR = PROJECT_ROOT / "config"


def _bool(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _int_list(value: str | None, default: List[int]) -> List[int]:
    if not value:
        return default
    out: List[int] = []
    for part in value.split(","):
        part = part.strip()
        if part:
            out.append(int(part))
    return out or default


@dataclass
class Settings:
    # STEP 1 — YouTube 트렌드
    youtube_api_key: str = ""

    # STEP 2 — 쿠팡 파트너스
    coupang_access_key: str = ""
    coupang_secret_key: str = ""
    coupang_sub_id: str = "automated-shorts"

    # STEP 3/4 — 힉스필드
    higgsfield_api_key: str = ""
    higgsfield_api_base: str = "https://platform.higgsfield.ai"
    higgsfield_element_id: str = ""
    higgsfield_video_model: str = "seedance-2.0"
    higgsfield_video_duration: int = 8

    # STEP 5 — 업로드
    youtube_client_secret_file: str = "client_secret.json"
    youtube_token_file: str = "token.json"
    upload_days: List[int] = field(default_factory=lambda: [0, 2, 4])
    upload_hour: int = 7
    upload_timezone: str = "Asia/Seoul"

    force_dry_run: bool = False

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            youtube_api_key=os.getenv("YOUTUBE_API_KEY", "").strip(),
            coupang_access_key=os.getenv("COUPANG_ACCESS_KEY", "").strip(),
            coupang_secret_key=os.getenv("COUPANG_SECRET_KEY", "").strip(),
            coupang_sub_id=os.getenv("COUPANG_SUB_ID", "automated-shorts").strip(),
            higgsfield_api_key=os.getenv("HIGGSFIELD_API_KEY", "").strip(),
            higgsfield_api_base=os.getenv(
                "HIGGSFIELD_API_BASE", "https://platform.higgsfield.ai"
            ).strip(),
            higgsfield_element_id=os.getenv("HIGGSFIELD_ELEMENT_ID", "").strip(),
            higgsfield_video_model=os.getenv(
                "HIGGSFIELD_VIDEO_MODEL", "seedance-2.0"
            ).strip(),
            higgsfield_video_duration=int(os.getenv("HIGGSFIELD_VIDEO_DURATION", "8")),
            youtube_client_secret_file=os.getenv(
                "YOUTUBE_CLIENT_SECRET_FILE", "client_secret.json"
            ).strip(),
            youtube_token_file=os.getenv("YOUTUBE_TOKEN_FILE", "token.json").strip(),
            upload_days=_int_list(os.getenv("UPLOAD_DAYS"), [0, 2, 4]),
            upload_hour=int(os.getenv("UPLOAD_HOUR", "7")),
            upload_timezone=os.getenv("UPLOAD_TIMEZONE", "Asia/Seoul").strip(),
            force_dry_run=_bool(os.getenv("DRY_RUN")),
        )

    # ── dry-run 판정: 각 단계별로 키가 있는지 본다 ──
    @property
    def youtube_ready(self) -> bool:
        return bool(self.youtube_api_key) and not self.force_dry_run

    @property
    def coupang_ready(self) -> bool:
        return (
            bool(self.coupang_access_key)
            and bool(self.coupang_secret_key)
            and not self.force_dry_run
        )

    @property
    def higgsfield_ready(self) -> bool:
        return bool(self.higgsfield_api_key) and not self.force_dry_run

    @property
    def upload_ready(self) -> bool:
        return (
            Path(self.youtube_client_secret_file).exists() and not self.force_dry_run
        )
