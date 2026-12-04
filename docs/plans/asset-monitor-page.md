# 5대 자산 고점/저점 모니터 페이지 Implementation Plan

**Goal:** 주요 5개 자산(S&P 500 · Nasdaq 100 · 미국 10년 국채 금리 · 비트코인 · 금)의 **자기 역사 내 현재 위치(고점/저점·고평가/저평가 구간)**를 일별로 모니터링하는 독립 페이지를 이 프로젝트에 추가한다. 목적은 고점/과열 구간에서의 신규 매수를 피하고, 저점/조정 구간에서 분할매수 시작 타이밍을 참고하는 것이다.

**명시적 비(非)목표 (스코프 고정):**
- 자산 **간** 순위·비교·종합 점수·"투자 매력도" 노출 **안 함** → 각 자산을 독립적으로 표시.
- 단일 종합 점수(0~100) 숫자 노출 **안 함** → 게이지 + 구간 라벨만.
- AI 코멘트 **없음** (Phase 2+ 선택).
- 밸류에이션(Forward PER·MVRV·실질금리) **없음** → 가격 기반만 (Phase 2+ 선택).
- 바닥 예측·반등 확인·자동주문 없음. 추세는 참고 정보로만 표시(점수/판정에 영향 없음).

**Architecture:**
- 데이터 수집: `asset_monitor.py` 신규 — yfinance로 5자산 6년치 일봉 수집, 자산별 지표 계산. (포트폴리오 티커 수집과 완전 분리.)
- 파이프라인: `pipeline.py`에 Step 4e(스캐너 이후) 신규 — `SKIP_SCANNERS`와 동일하게 `SKIP_ASSET_MONITOR=1` 로컬 스킵 지원. 결과 JSON을 `screenshots/asset_monitor_{date}.json`에 저장(선택), 렌더에 바로 전달.
- 렌더: `report_generator.generate_asset_monitor_page(...)` 신규 + `templates/asset_monitor.html` 신규. 기존 다크 테마·레인지 바 스타일 재활용.
- nav: 각 템플릿 nav에 "자산 모니터"(`asset_monitor_{date}.html`) 링크 추가(스캐너와 동일 패턴).
- 배포: `generate_site.py`가 `reports/` 복사 시 자동 포함. 별도 변경 불필요(확인만).
- 이력 저장: **Phase 1은 현재 스냅샷만** (과거 신호 마커/이력 차트는 미구현). `history/` 쓰기 없음 → pre-commit 가드 무관.

**Tech Stack:** Python 3.10+, yfinance, pandas/numpy, Jinja2. 추가 의존성 없음.

**자산/심볼:**
| asset_id | 심볼 | 단위 | 방향 |
|---|---|---|---|
| SPX | `^GSPC` | index | 저가=저평가(초록) |
| NDX | `^NDX` | index | 저가=저평가(초록) |
| US10Y | `^TNX` | percent(금리) | **반전**: 고금리=저평가(초록) |
| BTC | `BTC-USD` | USD | 저가=저평가(초록) |
| GOLD | `GC=F` | USD/oz | 저가=저평가(초록) |

**지표 계산 (가격 기반, 자산별 자기 역사):**
- `range_pos(window)` = 100×(x−low)/(high−low), window ∈ {1Y, 3Y, 5Y}. high==low면 None. 금리(^TNX)는 값 그대로 사용(반전은 표시/라벨에서 처리).
- `drawdown` D = 100×(1 − close/최근 252일 최고); BTC는 365일.
- `이격률` G = 100×(close/SMA200 − 1); BTC도 200 일봉.
- **구간 라벨 결정(내부 블렌드, 숫자 비노출):** 설계서 가격점수 블렌드를 재사용 —
  `pos_internal = 0.40×(100−clip(range_pos_1y)) + 0.35×percentile_5y(D) + 0.25×(100−percentile_5y(G))`
  (가격 자산: 값이 클수록 "저평가/저점권". 국채는 `range_pos_1y`를 반전해 동일 스케일로 매핑.)
  라벨 구간(설정 파일 `asset_monitor_config.py`의 임계값):
  - `pos_internal` ≥ 80 → **저평가권** (분할매수 참고, 초록)
  - 60~80 → **저점권** (관찰·분할 참고)
  - 40~60 → **중립**
  - 20~40 → **고점권** (관망)
  - < 20 → **과열·고점권** (신규 매수 주의, 빨강)
- `NEAR_HIGH` 경고: 가격 자산 1년 위치 ≥90%, 국채는 1년 금리 위치 ≤10%.
- 추세 참고: close vs SMA200(위/아래), 3개월(63일) 변화율.

**결측/신선도:** 핵심 가격 시계열 없음 또는 최신 2거래일 초과 지연 → 해당 자산 `status=STALE/MISSING`, 구간 라벨 '산정 불가'. 5년 분포 산출 위해 6년치 수집(워밍업 포함).

**Scope 가드레일:**
- 기존 포트폴리오/스캐너/stop/trend 로직·파일 **무변경**. 새 모듈/템플릿/파이프라인 스텝만 추가.
- `signal_judge.py`, `strategy.md`, `history/*` 손대지 않음.
- 순수 계산 함수는 오프라인 단위테스트, yfinance fetch는 파이프라인/CI에서 실행.

---

### Task 1: 설정 + 지표 계산 코어 (오프라인 테스트 가능)

**Files:** `asset_monitor_config.py`(신규), `asset_monitor.py`(신규, 계산 함수부), `tests/test_asset_monitor.py`(신규)

- [ ] **Step 1:** `asset_monitor_config.py` — ASSETS(심볼·단위·방향·라벨), 블렌드 가중치, 구간 임계값, NEAR_HIGH 임계값, 결측 정책 상수 정의.
- [ ] **Step 2:** `asset_monitor.py` 순수 계산 함수: `range_pos`, `percentile`, `drawdown`, `sma_gap`, `blend_position`, `band_label`, `near_high`. 금리 반전 처리 포함.
- [ ] **Step 3:** 단위테스트 — range_pos(50/100/60→20), 금리 반전, 백분위 동률, 구간 경계, NEAR_HIGH, 결측(None). 네트워크 없음.

### Task 2: yfinance 수집 + 자산별 페이로드

**Files:** `asset_monitor.py`(수집부), `tests/test_asset_monitor.py`

- [ ] **Step 1:** `fetch_asset_history(symbol)` — 6년 일봉 수집, 중복 인덱스/결측 방어(fetch_market_data 패턴 재사용).
- [ ] **Step 2:** `build_asset_monitor(today)` — 5자산 순회, 지표·구간·게이지(1/3/5Y)·추세·status 조립해 리스트 반환.
- [ ] **Step 3:** 수집 함수는 monkeypatch mock으로 조립 로직만 테스트.

### Task 3: 템플릿 + 렌더

**Files:** `templates/asset_monitor.html`(신규), `report_generator.py`(함수 추가), `tests/test_asset_monitor_render.py`

- [ ] **Step 1:** `templates/asset_monitor.html` — 5카드, 자산별 1/3/5Y 레인지 게이지(마커), 구간 라벨 배지, 52주 하락률·이격률·추세, NEAR_HIGH 경고, 국채 색/방향 반전·"금리 위치" 명시. 다크 테마·nav 재활용.
- [ ] **Step 2:** `generate_asset_monitor_page(assets, output_dir, date_str)` — 컨텍스트 주입·렌더·저장.
- [ ] **Step 3:** 렌더 테스트 — 템플릿 컴파일 + 대표 데이터로 카드/라벨/반전 마커 존재 확인.

### Task 4: 파이프라인 + nav + 배포

**Files:** `pipeline.py`, 각 nav 템플릿, `generate_site.py`(확인)

- [ ] **Step 1:** `pipeline.py` Step 4e — `SKIP_ASSET_MONITOR` 가드, `build_asset_monitor` → `generate_asset_monitor_page` 호출.
- [ ] **Step 2:** nav 링크 "자산 모니터" 추가(report/scanner/trend 템플릿). `active_nav` 컨텍스트 처리.
- [ ] **Step 3:** 로컬 파이프라인 1회 실행으로 페이지 생성·내용 검증 후 생성물 원복. `generate_site.py` 배포 포함 확인.

**완료 조건:** 5자산 고정, 가격 기반 구간 라벨+게이지만 표시, 자산 간 순위/점수 없음, 추세-판정 분리, 결측 명시, 기존 기능 무영향, 테스트 통과. 밸류에이션/AI/이력차트는 Phase 2+.
