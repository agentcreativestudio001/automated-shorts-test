"""유튜브 쇼츠 자동화 파이프라인 (힉스필드 MCP/API 연동).

전체 흐름:
  ① YouTube 트렌드 수집  (youtube_trends)
  → ② 쿠팡 상품 매칭      (coupang_partners)
  → ③ 프롬프트 자동 생성   (prompt_builder)
  → ④ 힉스필드 영상 제작   (higgsfield_client)
  → ⑤ 업로드 스케줄링      (scheduler + youtube_upload)
"""
from .config import Settings

__all__ = ["Settings"]
__version__ = "0.1.0"
