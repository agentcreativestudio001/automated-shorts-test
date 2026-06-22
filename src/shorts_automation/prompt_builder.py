"""STEP 3 — 힉스필드 이미지/영상 프롬프트 자동 생성.

유튜브 트렌드 제목의 '분위기'와 매칭된 쿠팡 상품을 결합해
힉스필드에 넣을 이미지 프롬프트 / 영상 모션 프롬프트를 만든다.
"""
from __future__ import annotations

from dataclasses import dataclass

from .coupang_partners import Product
from .youtube_trends import TrendingVideo

# 카테고리별 배경/무드 힌트
_MOOD = {
    "재테크": ("따뜻한 거실, 노트북과 가계부", "차분하고 신뢰감 있는"),
    "살림": ("깔끔한 모던 주방/거실", "밝고 생활감 있는"),
    "육아": ("포근한 아기방", "부드럽고 다정한"),
}


@dataclass
class GenerationPrompt:
    image_prompt: str
    video_prompt: str
    overlay_text: str


def build_prompt(
    trend: TrendingVideo, product: Product, element_id: str | None = None
) -> GenerationPrompt:
    background, tone = _MOOD.get(trend.category, ("밝은 실내", "깔끔한"))
    who = "내 얼굴(Element)" if element_id else "한국인 크리에이터"

    image_prompt = (
        f"세로 9:16 쇼츠 썸네일. {who}이(가) 정면을 보며 {product.name}을(를) "
        f"손으로 가리키는 구도. 배경은 {background}. {tone} 분위기. "
        f"상단에 큰 한글 자막 '{trend.title}'. 선명한 조명, 고화질, 실사풍."
    )
    video_prompt = (
        f"{tone} 분위기로 카메라가 천천히 줌인하며 {product.name}을(를) 자연스럽게 "
        f"소개하는 8초 쇼츠. 인물은 가볍게 제품을 들어 보이고 미소. "
        f"부드러운 핸드헬드 움직임, 세로 9:16."
    )
    overlay_text = trend.title
    return GenerationPrompt(
        image_prompt=image_prompt,
        video_prompt=video_prompt,
        overlay_text=overlay_text,
    )


def build_youtube_metadata(trend: TrendingVideo, product: Product) -> dict:
    """업로드용 제목/설명/태그. 파트너스 링크를 설명란 상단에 삽입."""
    title = trend.title if len(trend.title) <= 90 else trend.title[:87] + "..."
    description = (
        f"👉 {product.name} 최저가 보러가기: {product.partners_url}\n\n"
        f"오늘 소개한 '{trend.title}'에 딱 맞는 {product.category} 추천템!\n"
        f"가격: {product.price:,}원\n\n"
        f"#쇼츠 #{trend.category} #{product.category} #쿠팡추천\n\n"
        f"이 포스팅은 쿠팡 파트너스 활동의 일환으로, "
        f"이에 따른 일정액의 수수료를 제공받습니다."
    )
    tags = [trend.category, product.category, "쇼츠", "shorts", "쿠팡추천", "꿀템"]
    return {"title": title, "description": description, "tags": tags}
