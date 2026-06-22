"""STEP 1 — YouTube 인기 쇼츠 트렌드 수집.

YouTube Data API v3(search.list + videos.list)로 카테고리별 인기 쇼츠를
조회한다. API 키가 없으면 목업 데이터를 반환한다.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import List

import requests

from .config import Settings

# 가이드 기준 타깃 카테고리 → 검색 키워드
DEFAULT_CATEGORIES = {
    "재테크": ["신혼 재테크", "2030 돈관리", "재테크 꿀팁"],
    "살림": ["살림 꿀템", "신혼집 필수템", "자취 살림"],
    "육아": ["육아템", "신생아 필수템", "육아 꿀팁"],
}

# ISO8601 duration → 초
_DUR_RE = re.compile(r"PT(?:(\d+)M)?(?:(\d+)S)?")


def _iso_duration_to_seconds(value: str) -> int:
    m = _DUR_RE.fullmatch(value or "")
    if not m:
        return 0
    minutes = int(m.group(1) or 0)
    seconds = int(m.group(2) or 0)
    return minutes * 60 + seconds


@dataclass
class TrendingVideo:
    video_id: str
    title: str
    channel: str
    category: str
    keyword: str
    view_count: int
    duration_sec: int
    thumbnail_url: str
    url: str

    def to_dict(self) -> dict:
        return asdict(self)


def _search_video_ids(api_key: str, keyword: str, max_results: int) -> List[str]:
    resp = requests.get(
        "https://www.googleapis.com/youtube/v3/search",
        params={
            "part": "id",
            "q": keyword,
            "type": "video",
            "videoDuration": "short",  # < 4분 (쇼츠 후보)
            "order": "viewCount",
            "regionCode": "KR",
            "relevanceLanguage": "ko",
            "maxResults": max_results,
            "key": api_key,
        },
        timeout=30,
    )
    resp.raise_for_status()
    return [
        item["id"]["videoId"]
        for item in resp.json().get("items", [])
        if item.get("id", {}).get("videoId")
    ]


def _fetch_video_details(
    api_key: str, video_ids: List[str], category: str, keyword: str
) -> List[TrendingVideo]:
    if not video_ids:
        return []
    resp = requests.get(
        "https://www.googleapis.com/youtube/v3/videos",
        params={
            "part": "snippet,statistics,contentDetails",
            "id": ",".join(video_ids),
            "key": api_key,
        },
        timeout=30,
    )
    resp.raise_for_status()
    videos: List[TrendingVideo] = []
    for item in resp.json().get("items", []):
        snippet = item.get("snippet", {})
        stats = item.get("statistics", {})
        content = item.get("contentDetails", {})
        duration = _iso_duration_to_seconds(content.get("duration", ""))
        # 쇼츠만: 60초 이하
        if duration == 0 or duration > 60:
            continue
        thumbs = snippet.get("thumbnails", {})
        thumb = (
            thumbs.get("maxres")
            or thumbs.get("high")
            or thumbs.get("medium")
            or thumbs.get("default")
            or {}
        )
        videos.append(
            TrendingVideo(
                video_id=item["id"],
                title=snippet.get("title", ""),
                channel=snippet.get("channelTitle", ""),
                category=category,
                keyword=keyword,
                view_count=int(stats.get("viewCount", 0)),
                duration_sec=duration,
                thumbnail_url=thumb.get("url", ""),
                url=f"https://www.youtube.com/shorts/{item['id']}",
            )
        )
    return videos


def _mock_trending(top_n: int) -> List[TrendingVideo]:
    samples = [
        ("신혼집 필수템 TOP5 살림 끝판왕", "신혼테크", "살림", "신혼집 필수템", 482000),
        ("요리 초보도 되는 자취 밥솥 추천", "자취요리", "살림", "자취 살림", 351000),
        ("자는 동안 집안일 끝내는 법", "살림의신", "살림", "살림 꿀템", 298000),
        ("여름 전기세 아끼는 꿀팁", "절약왕", "재테크", "재테크 꿀팁", 256000),
        ("신혼 재테크 이것만은 꼭", "머니로그", "재테크", "신혼 재테크", 412000),
        ("2030 돈관리 루틴 공개", "돈공부", "재테크", "2030 돈관리", 188000),
        ("신생아 필수템 진짜 쓰는 것만", "육아일기", "육아", "신생아 필수템", 233000),
        ("육아 꿀템 모음", "초보맘", "육아", "육아템", 176000),
        ("주방 혁명 에어프라이어 비교", "주방연구소", "살림", "살림 꿀템", 305000),
        ("집중력 높이는 홈오피스 셋업", "워크룸", "재테크", "재테크 꿀팁", 142000),
    ]
    out: List[TrendingVideo] = []
    for i, (title, ch, cat, kw, views) in enumerate(samples):
        vid = f"mock{i:03d}"
        out.append(
            TrendingVideo(
                video_id=vid,
                title=title,
                channel=ch,
                category=cat,
                keyword=kw,
                view_count=views,
                duration_sec=45,
                thumbnail_url=f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg",
                url=f"https://www.youtube.com/shorts/{vid}",
            )
        )
    out.sort(key=lambda v: v.view_count, reverse=True)
    return out[:top_n]


def fetch_trending_shorts(
    settings: Settings,
    categories: dict | None = None,
    top_n: int = 10,
    min_views: int = 100_000,
) -> List[TrendingVideo]:
    """카테고리별 인기 쇼츠를 모아 조회수순 TOP N 반환."""
    if not settings.youtube_ready:
        print("[trends] YouTube API 키 없음 → 목업 데이터 사용")
        return _mock_trending(top_n)

    cats = categories or DEFAULT_CATEGORIES
    collected: List[TrendingVideo] = []
    seen: set[str] = set()
    for category, keywords in cats.items():
        for keyword in keywords:
            try:
                ids = _search_video_ids(settings.youtube_api_key, keyword, 10)
                for v in _fetch_video_details(
                    settings.youtube_api_key, ids, category, keyword
                ):
                    if v.video_id in seen or v.view_count < min_views:
                        continue
                    seen.add(v.video_id)
                    collected.append(v)
            except requests.HTTPError as exc:
                print(f"[trends] '{keyword}' 조회 실패: {exc}")

    collected.sort(key=lambda v: v.view_count, reverse=True)
    return collected[:top_n]
