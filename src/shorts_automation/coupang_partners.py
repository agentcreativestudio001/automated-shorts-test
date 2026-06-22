"""STEP 2 — 쿠팡 파트너스 상품 매칭.

수집된 키워드로 쿠팡 파트너스 Open API 에서 관련 상품을 검색하고
파트너스 딥링크(수수료 추적 링크)를 생성한다.
키가 없으면 카테고리 기반 목업 상품을 반환한다.
"""
from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import List
from urllib.parse import urlencode

import requests

from .config import Settings

_DOMAIN = "https://api-gateway.coupang.com"


@dataclass
class Product:
    name: str
    price: int
    category: str
    product_url: str
    partners_url: str
    image_url: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _signature(method: str, url_path_with_query: str, secret_key: str, access_key: str):
    """쿠팡 파트너스 HMAC 서명 (CEA 알고리즘)."""
    signed_date = datetime.now(timezone.utc).strftime("%y%m%dT%H%M%SZ")
    path, _, query = url_path_with_query.partition("?")
    message = signed_date + method + path + query
    signature = hmac.new(
        secret_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return (
        f"CEA algorithm=HmacSHA256, access-key={access_key}, "
        f"signed-date={signed_date}, signature={signature}"
    )


def _request(settings: Settings, method: str, path: str, query: dict | None = None,
             body: dict | None = None) -> dict:
    query = query or {}
    url_path = path
    if query:
        url_path = f"{path}?{urlencode(query)}"
    authorization = _signature(
        method, url_path, settings.coupang_secret_key, settings.coupang_access_key
    )
    resp = requests.request(
        method,
        _DOMAIN + url_path,
        headers={
            "Authorization": authorization,
            "Content-Type": "application/json;charset=UTF-8",
        },
        json=body,
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def search_products(settings: Settings, keyword: str, limit: int = 3) -> List[Product]:
    """키워드로 쿠팡 상품 TOP N 검색 + 딥링크 생성."""
    if not settings.coupang_ready:
        return _mock_products(keyword, limit)

    path = "/v2/providers/affiliate_open_api/apis/openapi/products/search"
    try:
        data = _request(
            settings, "GET", path, query={"keyword": keyword, "limit": limit}
        )
    except requests.HTTPError as exc:
        print(f"[coupang] '{keyword}' 검색 실패: {exc} → 목업으로 대체")
        return _mock_products(keyword, limit)

    raw = data.get("data", {}).get("productData", []) or data.get("data", [])
    products: List[Product] = []
    urls = [p.get("productUrl", "") for p in raw[:limit] if p.get("productUrl")]
    deeplinks = _create_deeplinks(settings, urls)
    for i, p in enumerate(raw[:limit]):
        product_url = p.get("productUrl", "")
        products.append(
            Product(
                name=p.get("productName", ""),
                price=int(p.get("productPrice", 0) or 0),
                category=p.get("categoryName", keyword),
                product_url=product_url,
                partners_url=deeplinks.get(product_url, product_url),
                image_url=p.get("productImage", ""),
            )
        )
    return products


def _create_deeplinks(settings: Settings, urls: List[str]) -> dict:
    """원본 상품 URL 목록 → 파트너스 딥링크 맵."""
    if not urls:
        return {}
    path = "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
    try:
        data = _request(
            settings,
            "POST",
            path,
            body={"coupangUrls": urls, "subId": settings.coupang_sub_id},
        )
    except requests.HTTPError as exc:
        print(f"[coupang] 딥링크 생성 실패: {exc}")
        return {}
    mapping = {}
    for item in data.get("data", []):
        mapping[item.get("originalUrl", "")] = item.get("shortenUrl") or item.get(
            "landingUrl", ""
        )
    return mapping


# 가이드 표의 카테고리 → 대표 상품 목업
_CATEGORY_MAP = {
    "신혼집 필수템": ("삼성 비스포크 에어드레서", 1290000, "의류관리기"),
    "자취 살림": ("쿠쿠 IH 압력밥솥 10인용", 189000, "주방가전"),
    "살림 꿀템": ("로보락 S8 로봇청소기", 899000, "청소가전"),
    "재테크 꿀팁": ("샤오미 BLDC 스마트 선풍기", 79000, "냉방가전"),
    "신혼 재테크": ("필립스 에어프라이어 XXL", 219000, "주방가전"),
    "2030 돈관리": ("LG 그램 27인치 모니터", 349000, "전자기기"),
    "신생아 필수템": ("삼성 갤럭시 버즈3 Pro", 279000, "전자기기"),
    "육아템": ("LG 디오스 식기세척기", 1090000, "주방가전"),
}


def _mock_products(keyword: str, limit: int) -> List[Product]:
    name, price, category = _CATEGORY_MAP.get(
        keyword, ("쿠팡 베스트셀러 가전", 99000, "생활가전")
    )
    base_id = abs(hash(keyword)) % 10_000_000
    out: List[Product] = []
    for i in range(limit):
        pid = base_id + i
        product_url = f"https://www.coupang.com/vp/products/{pid}"
        out.append(
            Product(
                name=name if i == 0 else f"{name} (대안 {i})",
                price=price + i * 10000,
                category=category,
                product_url=product_url,
                partners_url=f"https://link.coupang.com/a/MOCK{pid}",
                image_url=f"https://image.coupang.com/{pid}.jpg",
            )
        )
    return out
