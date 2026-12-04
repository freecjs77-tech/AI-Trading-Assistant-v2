"""asset_monitor_config.py — 5대 자산 고점/저점 모니터 상수 단일 진입점.

가격 기반만 사용(Phase 1). 자산 간 비교·종합 점수 없음. 모든 임계값/가중치는
여기서만 정의해 버전 재현성을 보장한다.
"""

VERSION = "AssetMonitor v1.0"

# ── 자산 정의 ──────────────────────────────────────────────
# id: 내부 키, symbol: yfinance, unit: 표시 단위, is_yield: 금리형(방향 반전),
# decimals: 표시 소수 자릿수, prefix/suffix: 값 표기.
ASSETS = [
    {"id": "SPX",   "symbol": "^GSPC",   "name": "S&P 500",       "unit": "index",   "is_yield": False, "decimals": 2, "prefix": "",  "suffix": ""},
    {"id": "NDX",   "symbol": "^NDX",    "name": "Nasdaq 100",    "unit": "index",   "is_yield": False, "decimals": 2, "prefix": "",  "suffix": ""},
    {"id": "US10Y", "symbol": "^TNX",    "name": "미국 10년 국채", "unit": "percent", "is_yield": True,  "decimals": 2, "prefix": "",  "suffix": "%"},
    {"id": "BTC",   "symbol": "BTC-USD", "name": "비트코인",       "unit": "USD",     "is_yield": False, "decimals": 0, "prefix": "$", "suffix": ""},
    {"id": "GOLD",  "symbol": "GC=F",    "name": "금",            "unit": "USD/oz",  "is_yield": False, "decimals": 2, "prefix": "$", "suffix": ""},
]

# ── 기간 창 (달력 연수) ─────────────────────────────────────
RANGE_WINDOWS_YEARS = (1, 3, 5)
PERCENTILE_WINDOW_YEARS = 5     # D/G 백분위 분포 기준
FETCH_YEARS = 6                 # 5년 분포 + 워밍업

# ── 낙폭(D)·이격률(G) 파라미터 ──────────────────────────────
DRAWDOWN_HIGH_DAYS = 252        # 최근 N거래일 최고 대비
DRAWDOWN_HIGH_DAYS_BTC = 365    # BTC는 365일
SMA_GAP_WINDOW = 200            # 200일 이동평균 이격률

# ── 구간 라벨 결정 블렌드 가중치 (설계서 가격점수 재사용) ────
#   pos_internal = W_RANGE*(100-clip(range_pos_1y_oriented))
#                + W_DD*percentile(D) + W_GAP*(100-percentile(G))
#   값이 클수록 "저평가/저점권". (화면엔 숫자 비노출, 라벨 결정용)
BLEND_W_RANGE = 0.40
BLEND_W_DD = 0.35
BLEND_W_GAP = 0.25

# ── 구간 라벨 임계값 (pos_internal 기준) ───────────────────
#   라벨: key, 최소 pos_internal, 한국어, 색 토큰, 행동 힌트
BANDS = [
    {"key": "undervalued", "min": 80, "label": "저평가권",      "tone": "green",  "action": "분할매수 참고"},
    {"key": "low",         "min": 60, "label": "저점권",        "tone": "teal",   "action": "관찰·분할 참고"},
    {"key": "neutral",     "min": 40, "label": "중립",          "tone": "neutral","action": "관망"},
    {"key": "high",        "min": 20, "label": "고점권",        "tone": "amber",  "action": "신규 매수 신중"},
    {"key": "overheated",  "min": 0,  "label": "과열·고점권",   "tone": "red",    "action": "신규 매수 주의"},
]

# ── NEAR_HIGH 경고 (1년 위치 기준) ─────────────────────────
NEAR_HIGH_POS_PCT = 90.0        # 가격 자산: 1년 가격 위치 ≥ 90%
NEAR_LOW_YIELD_POS_PCT = 10.0   # 국채: 1년 금리 위치 ≤ 10% (저금리=고평가)

# ── 추세 참고 ──────────────────────────────────────────────
TREND_CHANGE_DAYS = 63          # 3개월(≈63거래일) 변화율

# ── 결측/신선도 ────────────────────────────────────────────
STALE_MAX_LAG_DAYS = 2          # 최신 거래일 대비 2거래일 초과 지연 → STALE
MIN_OBS_FOR_5Y = 600            # 5년 분포 최소 관측수(없으면 백분위 결측)
