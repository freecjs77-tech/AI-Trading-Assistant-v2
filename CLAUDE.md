# AI Trading Assistant v3.0

## 프로젝트 개요
개인 미국 주식 포트폴리오(18종목, ~$440K)의 일일 기술적 분석 및 시그널 리포트 자동 생성 시스템.
GitHub Pages에서 리포트를 서빙하고, GitHub Actions로 파이프라인을 자동/수동 실행한다.

## 진행 중인 계획
- [Capitol Trades 의원 거래 보조 지표 통합 V2c](docs/plans/capitol-trades-integration.md) — Politician Watchlist 독립 섹션 · Capitol Trades 스크랩 · 가중 스코어 + 별점 0-5 + 색상 (파랑=매수/빨강=매도) · 시그널 로직 불변
- [SP100 + NDX100 통합 + 섹터 표시](docs/plans/sp100-ndx-merge-with-sectors.md) — SP100_TICKERS 50→~169 (S&P 100 ∪ NASDAQ 100) · GICS 섹터 매핑(Tech/Comm/금융/헬스케어 등 11분류) · 스캐너 표에 Sector 컬럼 추가 · 시그널 로직/캐시키/히스토리 불변 (2026-07-27: 아래 항목으로 169→50 재축소, 섹터 매핑 인프라는 유지)
- [Politician Watchlist McCaul 전용 필터](docs/plans/politician-mccaul-only.md) — `data/politician_filter.json` 설정으로 Michael McCaul 거래만 timeline 표시 · 별점·consensus 제거, raw 수치 우선 · config 부재 시 기존 consensus 모드 fallback
- [Portfolio history rebuild 2026-01-02~](docs/superpowers/plans/2026-04-28-portfolio-history-rebuild.md) — me/wife/합산 트렌드 1월 2일까지 확장 · TTM 배당 단일 진실의 원천(`portfolio_history_core.py`) · 하드코딩 배당(₩42M base, ₩16M base, div=0) 제거 · 현재 보유 동결 후 가격 replay · `SKIP_SCANNERS=1` 로컬 테스트 옵션 추가
- [Portfolio Stop Signal System v1.0](docs/superpowers/plans/2026-05-07-portfolio-stop-signal.md) — Pipeline Step 4c3 신규 · 4-state trailing stop (HOLD/TIGHT/EXIT_READY/EXIT) · me/wife 양쪽 적용 · 종가 기준 2-consecutive-close-breach EXIT · positions/snapshots 분리 schema · 신규 진입 종목 display downgrade · MOMENTUM/HIGH_VOL ATR 기반 + min/max% clamp · `fetch_market_data.py`에 `atr14`/`atr14_pct` 추가 · Telegram 합산 알림 · 자동매매 ❌ / 매도 판단 보조 ✅
- [Trend Page YTD 디아이티/나머지 Decomposition](docs/superpowers/plans/2026-05-11-trend-dit-decomposition.md) — 트렌드 페이지 `포트폴리오 vs S&P 500 (₩) — 2026 YTD` 차트에 디아이티(110990) 단독 + 나머지(110990 제외) 라인 2개 추가 · me/wife/합산 3 owner 뷰 모두 지원 · 1/2 anchor 전체 backfill · 단일 Y축 4 라인 · Y토글 0~80% · 신규 6 필드 (`dit_ytd_pct`, `rest_ytd_pct`, `dit_v0_krw`, `dit_now_krw`, `rest_v0_krw`, `rest_now_krw`) 합산 뷰 KRW 합산 후 % 재계산
- [Archive Navigation Hide](docs/superpowers/plans/2026-05-27-archive-nav-hide.md) — 6개 template (`_sidebar.html` partial 포함)에서 Archive nav 링크 제거 · `_generate_archive()` 함수 + `deploy/archive.html` 페이지는 유지 (URL 직접 접근 가능) · `detail_template`의 `nav_archive` ctx 변수 유지 (defensive) · 모든 백엔드/시그널 무영향
- Momentum Scanner (Step 4c2) + Trade Lifecycle (Step 4c4/4c5) 기능 및 UI 전체 제거 — 관련 모듈/템플릿/테스트/Telegram brief/CI restore 목록 삭제, `fetch_market_data.py`의 EMA9/21/65 lifecycle 전용 필드도 함께 제거. Sister-Repo JSON(`lifecycle_{market}_latest.json`) 소비자(외부 Telegram bot)는 더 이상 데이터를 받지 못함(사용자 확인 완료). gh-pages에 이미 배포된 과거 momentum/lifecycle 파일은 그대로 방치.
- 스캐너 유니버스 재축소 (2026-07-27) — SP100_TICKERS 169→실제 시가총액 상위 50개, KOSPI_TICKERS 101→실제 시가총액 상위 10개로 재선정 (yfinance 실시간 시총 기준; 기존 리스트는 알파벳/업종 그룹 순서라 위치 기준 자르기로는 실제 상위 종목과 불일치했음). `SP100_NAMES`/`TICKER_SECTORS`/`KOSPI_NAMES`/`KOSPI_SECTORS` 동기 축소. Capitol Trades 매칭 유니버스(`politician_trades_fetcher.py`)도 축소된 SP100_TICKERS를 그대로 사용 — 매칭되는 의원 거래 범위가 좁아짐(의도된 부수효과).
- Backtest 페이지 기능 및 UI 전체 제거 — Pipeline Step 6b, `backtest_evaluator.py`(엔진), `rerun_backtest.py`(유지보수 스크립트), `templates/backtest_template.html`, 전 템플릿의 nav 링크 삭제. `history/outcomes.json`·`history/backtest_analysis.json`은 소비자가 없어져 방치(gh-pages 과거 파일도 동일). 수동 CLI 도구인 `historical_backtest.py`/`backtest_1y.py`는 파이프라인/페이지와 무관하여 유지.

## 배포 (GitHub Pages + Actions)
- **리포트 URL**: https://freecjs77-tech.github.io/AI-Trading-Assistant-v2/
- **자동 실행**: 평일 UTC 22:07 (KST 07:07, EST 17:07 / EDT 18:07) 미국 장마감 후 — GitHub schedule 지연으로 실제 실행은 수 시간 늦어질 수 있음
- **수동 실행**: GitHub Actions 탭 → Daily Trading Report → Run workflow
- **워크플로우**: `.github/workflows/daily-report.yml`
- **배포 스크립트**: `generate_site.py` → `deploy/` 디렉토리 생성 → gh-pages 브랜치 배포
- **히스토리 영속성**: gh-pages 브랜치에 `history/` 저장, 워크플로우 시작 시 복원
- **GitHub Secrets 필요**: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`

## 로컬 개발
```bash
# 의존성 설치
pip install -r requirements.txt

# Flask 서버 시작 (로컬 개발용)
python app.py
# → http://localhost:5000 접속
```

## 파이프라인 흐름
1. portfolio.md 읽기 (수동 유지)
2. fetch_market_data.py → yfinance에서 기술지표 수집 → screenshots/market_data_YYYY-MM-DD.json
3. signal_judge.py → strategy.md v5.0 규칙으로 시그널 판정
4. report_generator.py → Jinja2 템플릿으로 HTML 리포트 생성 → reports/
5. history_manager.py → signals_history.json 이력 업데이트

## 핵심 파일 구조
```
├── app.py                    # Flask 웹서버 (GET / , POST /api/run-pipeline)
├── pipeline.py               # 파이프라인 오케스트레이터
├── signal_judge.py           # 시그널 판정 엔진 (strategy.md v5.0 코드화)
├── report_generator.py       # Jinja2 기반 HTML 리포트 생성
├── history_manager.py        # 시그널 이력 관리 (30일 유지)
├── portfolio_data.py         # 종목 메타데이터, 한글→Ticker 변환맵
├── fetch_market_data.py      # yfinance 데이터 수집기
├── portfolio_history_core.py # 히스토리 재계산 코어 (Yahoo v8 + TTM 배당 + me/wife 스냅샷 빌더)
├── rebuild_portfolio_history.py  # me+wife daily 일괄 재생성 (--start-date 2026-01-02)
├── screenshot_ocr.py         # 스크린샷 OCR (현재 미사용, 수동 portfolio.md 운영)
├── strategy.md               # 시그널 판정 규칙 문서 v5.3
├── portfolio.md              # 보유 종목 현황 (수동 유지)
├── templates/report_template.html  # Jinja2 리포트 템플릿
├── reports/                  # 생성된 HTML 리포트
├── screenshots/              # market_data JSON + 스크린샷 이미지
└── history/signals_history.json    # 시그널 이력
```

## 시그널 판정 규칙 (strategy.md v5.3 주요 변경사항)
- TOP_SIGNAL: 1개 충족 → **3개 중 2개 충족** (과민 반응 해소)
- BUY 2일차 확인: **거래량 조건 면제** (추세 지속성 집중)
- Exit을 익절 전용으로 재설계: L3→TAKE_PROFIT_2, L2→TAKE_PROFIT_1
- 고점 영역 게이트 추가 (DD > -5% 일 때만 TP 발동, 하락장에서는 HOLD)
- Drawdown 손절 조건 완전 삭제, MACD<0 조건 삭제 (조기 감지)
- MACD 상승 가드: 골든크로스+hist증가 시 TP 전체 면제
- L1_WARNING 삭제 (RSI≥60 과민 발동 해소)
- L3 MACD 데스크로스 강화: MACD < 0 실제 하회 + hist 3일감소 필요
- L2 RSI 다이버전스 구현 (전일 RSI 비교), 이중천장 조건 삭제 → 3개 중 2개
- Growth 거부 RSI>55 (기존 50), 2nd/3rd BUY ALL 유지
- **v5.3c 노이즈 감소**: 2nd_BUY volume 1.2x→1.5x, 3rd_BUY volume 1.3x→1.5x (백테스트 검증)
- **v5.3d 2nd BUY 재설계**: 이중바닥→MA20 돌파 확인 교체 · RSI > 35→40 · MACD 골든크로스+hist 2일증가(페이크아웃 방지) · 거래량 1.5x · 3rd BUY volume 판정 1.3x→1.5x 불일치 해소 · 1st(바닥)→2nd(MA20 돌파)→3rd(추세 확립) 계단식 구조 명확화
- **v5.3e 3rd_BUY momentum reject**: Growth/ETF 3rd_BUY에 `macd_hist_trend == "decreasing_2d"` 거부 필터 추가 · increasing_2d/mixed/N/A 통과 · PARAMS toggle (`entry_*.3rd_buy.reject_decreasing_hist`, default `true`)로 즉시 롤백 가능 · 2nd_BUY/1st_BUY/Exit 무변경
- **스캐너 종목 축소**: SP100 101→50, ETF 20→10, KOSPI 101→50 (대형주 집중)
- Value Entry 독립화 (거부 RSI>70)
- **1st BUY 통합 (v5.3b)**: Growth/ETF 동일 — 필수 4개 ALL(RSI≤45 + 가격<MA20 + MACD hist 2일증가 + DD_52w≤-15%), 선택 면제
- ~~스캐너(SP100/ETF)에 Exit 판정 추가~~ → **롤백**: 마켓 스캐너는 Exit(TOP_SIGNAL/TAKE_PROFIT) 무시하고 Entry 조건만 평가 (과열 종목도 BUY 후보로 노출). Portfolio Exit 로직은 유지.
- fetch_market_data: change_3d_pct 3일 누적 변동률 추가
- history: bb_pct 필드 추가 저장

## 리포트 UI 기능
- 💱 원화 보기: USD↔KRW 통화 토글 (JS 클라이언트 사이드)
- 🔄 업데이트: Flask API 호출 → 전체 파이프라인 실행 → 자동 리로드
- Signal Reference Index: 모든 시그널의 상세 판정 조건 테이블

## 포트폴리오 업데이트 방법
### 방법 A — 편집기 UI (권장, 로컬 전용)
`python app.py` 실행 후 http://localhost:5000/edit 접속 → 종목 추가·삭제, 수량·매수 평균가 수정.
- 코어: `portfolio_store.py` (parse→변경→재작성). API: `/api/portfolio[/add|/update|/remove]`.
- 저장은 로컬 `portfolios/<owner>.md`만 수정 (GitHub Pages 배포본은 백엔드 없음).
- 반영 흐름: 편집 → "변경 반영"(파이프라인 재실행) → git commit/push → Actions 재배포.

### 방법 B — md 직접 편집
`portfolios/<owner>.md` 표를 직접 편집한다. 형식 (2026-11 `평균단가` 컬럼 추가):
```
| Ticker | 종목명 | 보유수량 | 평균단가 | 평가금액 | 수익금액 | 수익률 |
```
- **평균단가**: 파서(`portfolio_store.parse_holdings_from_path`, `pipeline._parse_portfolio_for_report`)는
  `평균단가` 컬럼이 있으면 그 값을 avg_cost로 쓰고, 없으면 `(평가금액−수익금액)/보유수량`으로 역산한다(하위 호환).
- 리포트/텔레그램/stop은 avg_cost+보유수량과 실시간가로 모든 값을 재계산하므로 평가금액·수익금액은 참고용이다.
- 맨 아래 Ticker 목록은 편집기가 자동 재생성한다(직접 편집 시에도 동기 권장).

## 로컬 테스트 옵션
```bash
# 빠른 회귀: 스캐너(S&P100+ETF+KOSPI+Watchlist) 스킵 → ~5분 → ~1분
SKIP_SCANNERS=1 python pipeline.py
# Windows PowerShell:
$env:SKIP_SCANNERS=1; python pipeline.py

# 히스토리 전체 재생성 (1월 2일~ 현재 보유 기준 가격 replay)
python rebuild_portfolio_history.py --start-date 2026-01-02
python rebuild_portfolio_history.py --owner me --dry-run    # 검증 모드
```

## Windows 인코딩 주의
- print 문에 이모지/특수문자 사용 시 cp949 에러 발생
- pipeline.py, app.py에 `sys.stdout.reconfigure(encoding="utf-8")` 적용됨
- subprocess 실행 시 `env["PYTHONIOENCODING"] = "utf-8"` 필요

## 다른 PC에서 실행 시 필요사항
1. Python 3.10+ 설치
2. pip install yfinance pandas numpy flask jinja2
3. run_server.bat의 Python 경로를 로컬 환경에 맞게 수정 (또는 python이 PATH에 있으면 자동 탐색)
4. **pre-commit 가드 활성화**: `git config core.hooksPath .githooks` (clone 직후 1회)

## Pre-commit 가드 (`.githooks/`)
- `history/*.json` (dict 형태) commit 시 top-level key 개수가 줄면 abort.
- 1a320422류 사고(strategy 변경 commit에 데이터 손실 동반) 재발 방지.
- 의도적 정리 시 우회: `ALLOW_HISTORY_SHRINK=1 git commit ...`
- 활성화 확인: `git config --get core.hooksPath` → `.githooks` 출력
