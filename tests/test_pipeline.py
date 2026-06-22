"""파이프라인 단위 테스트 (모두 dry-run/목업 기준)."""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from shorts_automation import coupang_partners, prompt_builder, youtube_trends  # noqa: E402
from shorts_automation.config import Settings  # noqa: E402
from shorts_automation.higgsfield_client import HiggsfieldClient, create_short_asset  # noqa: E402
from shorts_automation.scheduler import upload_slots  # noqa: E402


def _dry_settings() -> Settings:
    s = Settings()  # 키 없음 → dry-run
    s.force_dry_run = True
    return s


def test_trends_mock_returns_topn():
    vids = youtube_trends.fetch_trending_shorts(_dry_settings(), top_n=5)
    assert len(vids) == 5
    # 조회수 내림차순 정렬
    views = [v.view_count for v in vids]
    assert views == sorted(views, reverse=True)


def test_coupang_mock_products():
    products = coupang_partners.search_products(_dry_settings(), "신혼집 필수템", limit=3)
    assert len(products) == 3
    assert products[0].partners_url.startswith("https://link.coupang.com")


def test_prompt_includes_product_and_title():
    s = _dry_settings()
    trend = youtube_trends.fetch_trending_shorts(s, top_n=1)[0]
    product = coupang_partners.search_products(s, trend.keyword, limit=1)[0]
    prompt = prompt_builder.build_prompt(trend, product, element_id="elem_123")
    assert product.name in prompt.image_prompt
    assert trend.title in prompt.image_prompt
    assert "9:16" in prompt.video_prompt


def test_youtube_metadata_has_partners_link_on_top():
    s = _dry_settings()
    trend = youtube_trends.fetch_trending_shorts(s, top_n=1)[0]
    product = coupang_partners.search_products(s, trend.keyword, limit=1)[0]
    meta = prompt_builder.build_youtube_metadata(trend, product)
    # 설명 첫 줄에 파트너스 링크
    assert product.partners_url in meta["description"].splitlines()[0]
    assert "쿠팡 파트너스" in meta["description"]  # 고지 문구


def test_higgsfield_dry_run_image_then_video():
    s = _dry_settings()
    client = HiggsfieldClient(s)
    assert client.dry_run is True
    img = client.generate_image("test prompt", element_id="elem_1")
    assert img.kind == "image" and img.status == "completed"
    result = create_short_asset(s, "img prompt", "vid prompt", "elem_1")
    assert result["ok"] is True
    assert result["video_url"].endswith(".mp4")


def test_upload_slots_respect_days_and_hour():
    s = _dry_settings()  # 기본 월/수/금 7시
    slots = upload_slots(s, datetime(2026, 6, 22, 9, 0), 3)  # 6/22=월
    assert len(slots) == 3
    for slot in slots:
        assert slot.weekday() in {0, 2, 4}
        assert slot.hour == 7
    # 6/22 9시 이후 첫 슬롯은 6/24(수)
    assert slots[0].month == 6 and slots[0].day == 24
