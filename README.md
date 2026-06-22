# 🎬 유튜브 쇼츠 자동화 파이프라인

유튜브 인기 쇼츠 트렌드를 감지 → 쿠팡 파트너스 상품 매칭 → 힉스필드로 영상
자동 생성 → 유튜브 예약 업로드까지 한 번에 돌리는 파이프라인입니다.
([가이드: 힉스필드 MCP × 신혼테크] 의 "방법 2 — 완전 자동화" 구현체)

```
① YouTube 트렌드 감지
 → ② 쿠팡 상품 링크 매칭
 → ③ 프롬프트 자동 생성
 → ④ 힉스필드 API로 영상 제작
 → ⑤ 유튜브 업로드 스케줄링 (월/수/금 07:00)
```

> 💡 **키가 하나도 없어도** 바로 돌아갑니다. API 키가 없으면 자동으로
> **DRY-RUN(목업) 모드**로 동작해 전체 흐름·스케줄을 확인할 수 있어요.

---

## 빠른 시작

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1) 목업으로 전체 흐름 확인 (이미지 단계까지, 크레딧 0)
python main.py run --top 8

# 2) 생성된 스케줄 표로 보기
python main.py schedule

# 3) 영상까지 생성 (실제 키 연결 시 크레딧 소모)
python main.py run --top 3 --video

# 4) 예약 시각이 지난 영상 업로드
python main.py upload-due

# 5) 10분 간격으로 자동 업로드 점검(상주)
python main.py daemon
```

산출물은 `data/` 에 저장됩니다:
- `data/trending.json` — 수집된 트렌드 쇼츠
- `data/schedule.json` — 영상별 상품·프롬프트·메타데이터·업로드 일정

---

## 실제 운영 모드로 전환

`.env.example` 을 `.env` 로 복사하고 키를 채우면 해당 단계가 자동으로
LIVE 로 전환됩니다 (단계별 독립 — 채운 단계만 실제 호출).

```bash
cp .env.example .env
```

| 단계 | 필요한 키 | 발급처 |
| --- | --- | --- |
| ① 트렌드 | `YOUTUBE_API_KEY` | Google Cloud Console (무료) |
| ② 쿠팡 | `COUPANG_ACCESS_KEY`, `COUPANG_SECRET_KEY` | 쿠팡 파트너스 |
| ④ 힉스필드 | `HIGGSFIELD_API_KEY`, `HIGGSFIELD_ELEMENT_ID` | higgsfield.ai |
| ⑤ 업로드 | `client_secret.json` (OAuth) | Google Cloud Console |

`DRY_RUN=true` 로 두면 키가 있어도 강제로 목업으로 돕니다(테스트용).

---

## 크레딧 절약 설계 (가이드 원칙 반영)

> 핵심 전략: **이미지로 100% 확인 → 영상 1번에 완성**

- `python main.py run` (기본): **이미지까지만** 생성 → `status: image_ready`
  - 이미지는 저렴하니 프롬프트를 맘껏 수정/재생성하며 확인
- `python main.py run --video`: 확정 후 **영상까지** 생성 → `status: scheduled`
- Element ID(`HIGGSFIELD_ELEMENT_ID`)는 1회 생성 후 무제한 재사용
  (`higgsfield_client` 가 항상 이미지→영상 순서를 강제)

| 행동 | 크레딧 | 코드 동작 |
| --- | --- | --- |
| Element 생성 | 1회 후 재사용 | `.env` 에 ID 저장 후 자동 주입 |
| 이미지 생성 | 저렴 | `run` 기본 단계 |
| 영상 생성(8초) | 비쌈 | `--video` 일 때만 |

---

## 구조

```
.
├── main.py                       # CLI (run / schedule / upload-due / daemon)
├── src/shorts_automation/
│   ├── config.py                 # .env 로딩 + 단계별 dry-run 판정
│   ├── youtube_trends.py         # ① YouTube Data API 트렌드 수집
│   ├── coupang_partners.py       # ② 쿠팡 파트너스 검색 + 딥링크(HMAC 서명)
│   ├── prompt_builder.py         # ③ 이미지/영상 프롬프트 + 업로드 메타
│   ├── higgsfield_client.py      # ④ 이미지→영상 생성 (REST)
│   ├── youtube_upload.py         # ⑤ YouTube 예약 업로드 (publishAt)
│   ├── scheduler.py              # 업로드 슬롯 계산(월/수/금 07:00)
│   └── pipeline.py               # 전체 오케스트레이션
├── config/calendar_seed.json     # 가이드 표 기반 기획 달력
├── tests/test_pipeline.py        # 단위 테스트 (pytest)
└── data/                         # 산출물 (gitignore)
```

### 힉스필드: API vs MCP

- 이 파이프라인(배치/스케줄러)은 **Higgsfield REST API** 를 사용합니다
  (`higgsfield_client.py`). 응답 스키마가 다르면 `_extract_*` 헬퍼만 수정.
- 대화형으로 한 컷씩 만들 때는 가이드의 **"방법 1"** 처럼 Claude + Higgsfield
  **MCP 커넥터**(`generate_image` / `generate_video`)를 그대로 쓰면 됩니다.

---

## 테스트

```bash
pip install pytest
pytest -q          # 6 passed — 전부 목업 기준이라 키 불필요
```

---

## 파트너스 링크 / 고지

- 파트너스 딥링크는 영상 **설명란 첫 줄**에 자동 삽입(클릭률 최고 위치).
- `prompt_builder.build_youtube_metadata` 가 쿠팡 파트너스 **고지 문구**를
  설명란에 자동 추가합니다(필수).
