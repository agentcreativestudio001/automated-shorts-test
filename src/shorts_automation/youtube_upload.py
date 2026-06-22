"""STEP 5 — YouTube Data API 영상 업로드 (예약 발행).

생성된 영상 파일을 YouTube 에 비공개로 올리면서 publishAt 을 지정하면
해당 시각에 자동 공개된다. 제목/설명(파트너스 링크 포함)도 함께 설정.

OAuth 클라이언트 시크릿(client_secret.json)이 없으면 dry-run 으로
업로드를 시뮬레이션한다.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from .config import Settings

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def _get_service(settings: Settings):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds: Optional[Credentials] = None
    token_path = Path(settings.youtube_token_file)
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                settings.youtube_client_secret_file, SCOPES
            )
            creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def upload_video(
    settings: Settings,
    video_path_or_url: str,
    title: str,
    description: str,
    tags: list,
    publish_at_iso: str,
) -> dict:
    """영상을 예약 발행으로 업로드. dry-run 시 시뮬레이션 결과 반환."""
    if not settings.upload_ready:
        print(f"[upload] (dry-run) '{title}' → {publish_at_iso} 예약 시뮬레이션")
        return {
            "ok": True,
            "dry_run": True,
            "video_id": "dryrun_" + os.urandom(4).hex(),
            "publish_at": publish_at_iso,
        }

    # URL 인 경우 먼저 내려받아야 함 (Higgsfield 결과 URL)
    local_path = video_path_or_url
    if video_path_or_url.startswith("http"):
        local_path = _download(video_path_or_url)

    from googleapiclient.http import MediaFileUpload

    service = _get_service(settings)
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": "26",  # Howto & Style
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at_iso,  # RFC3339 UTC, 예: 2026-06-23T22:00:00Z
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(local_path, chunksize=-1, resumable=True, mimetype="video/*")
    request = service.videos().insert(
        part="snippet,status", body=body, media_body=media
    )
    response = None
    while response is None:
        _status, response = request.next_chunk()
    return {
        "ok": True,
        "dry_run": False,
        "video_id": response.get("id", ""),
        "publish_at": publish_at_iso,
    }


def _download(url: str) -> str:
    import requests

    from .config import DATA_DIR

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    dest = DATA_DIR / ("upload_" + url.rsplit("/", 1)[-1])
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 16):
                f.write(chunk)
    return str(dest)
