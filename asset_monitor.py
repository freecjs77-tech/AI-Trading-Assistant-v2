"""asset_monitor.py — 5대 자산 고점/저점 모니터 (가격 기반, Phase 1).

자산 간 비교 없음. 각 자산의 자기 역사 내 현재 위치(고점/저점·구간)만 계산한다.
순수 계산 함수는 네트워크 없이 단위테스트 가능하도록 분리한다.
"""

from __future__ import annotations

import sys
from datetime import date, datetime, timedelta

from asset_monitor_config import (
    ASSETS, RANGE_WINDOWS_YEARS, PERCENTILE_WINDOW_YEARS, FETCH_YEARS,
    DRAWDOWN_HIGH_DAYS, DRAWDOWN_HIGH_DAYS_BTC, SMA_GAP_WINDOW,
    BLEND_W_RANGE, BLEND_W_DD, BLEND_W_GAP, BANDS,
    NEAR_HIGH_POS_PCT, NEAR_LOW_YIELD_POS_PCT, TREND_CHANGE_DAYS,
    STALE_MAX_LAG_DAYS, MIN_OBS_FOR_5Y,
)


# ── 순수 계산 함수 (오프라인 테스트) ─────────────────────────
def _clip(x: float) -> float:
    return max(0.0, min(100.0, x))


def range_pos(x: float, low: float, high: float):
    """고점~저점 범위 내 위치 %. 0=저점, 100=고점. high<=low면 None."""
    if high is None or low is None or high <= low:
        return None
    return _clip(100.0 * (x - low) / (high - low))


def percentile(values, x) -> float | None:
    """경험적 백분위 (동률 중간순위, 현재값 포함). 0~100."""
    vals = [v for v in values if v is not None]
    n = len(vals)
    if n == 0 or x is None:
        return None
    count_less = sum(1 for v in vals if v < x)
    count_equal = sum(1 for v in vals if v == x)
    return 100.0 * (count_less + 0.5 * count_equal) / n


def oriented_1y(range_pos_1y: float | None, is_yield: bool):
    """저평가 지향 1년 위치: 값이 클수록 저평가/저점권.

    가격 자산은 저가=저평가라 100-pos, 금리는 고금리=저평가라 pos 그대로.
    """
    if range_pos_1y is None:
        return None
    return range_pos_1y if is_yield else (100.0 - range_pos_1y)


def pos_internal_price(range_pos_1y, dd_pctile, gap_pctile):
    """가격 자산 구간 블렌드 (값↑ = 저평가/저점권). 결측 항목은 가중 재정규화."""
    parts = []
    if range_pos_1y is not None:
        parts.append((BLEND_W_RANGE, _clip(100.0 - range_pos_1y)))  # 저가=저평가
    if dd_pctile is not None:
        parts.append((BLEND_W_DD, _clip(dd_pctile)))                # 큰 낙폭=저평가
    if gap_pctile is not None:
        parts.append((BLEND_W_GAP, _clip(100.0 - gap_pctile)))      # 낮은 이격=저평가
    wsum = sum(w for w, _ in parts)
    if wsum == 0:
        return None
    return sum(w * v for w, v in parts) / wsum


def pos_internal_yield(rp1, rp3, rp5):
    """국채 구간 블렌드 = 금리 위치 1/3/5년 (고금리=저평가). 설계서 P_US10Y."""
    parts = []
    for w, rp in ((0.40, rp1), (0.35, rp3), (0.25, rp5)):
        if rp is not None:
            parts.append((w, _clip(rp)))
    wsum = sum(w for w, _ in parts)
    if wsum == 0:
        return None
    return sum(w * v for w, v in parts) / wsum


def band_for(pos_internal) -> dict | None:
    """pos_internal → 구간 라벨 dict. None이면 산정 불가."""
    if pos_internal is None:
        return None
    for b in BANDS:  # min 내림차순
        if pos_internal >= b["min"]:
            return b
    return BANDS[-1]


def near_high(range_pos_1y, is_yield: bool) -> bool:
    """고점 매수 주의 플래그. 가격: 1년 위치≥90%, 국채: 금리 위치≤10%."""
    if range_pos_1y is None:
        return False
    if is_yield:
        return range_pos_1y <= NEAR_LOW_YIELD_POS_PCT
    return range_pos_1y >= NEAR_HIGH_POS_PCT


# ── 시계열 지표 (pandas Series) ─────────────────────────────
def _drawdown_series(close, days: int):
    """각 시점의 낙폭 D[t]=100*(1-close/최근 days 최고). point-in-time."""
    roll_high = close.rolling(days, min_periods=1).max()
    return 100.0 * (1.0 - close / roll_high)


def _sma_gap_series(close, window: int):
    """각 시점의 이격률 G[t]=100*(close/SMA(window)-1). point-in-time."""
    sma = close.rolling(window, min_periods=window).mean()
    return 100.0 * (close / sma - 1.0)


# ── yfinance 수집 ───────────────────────────────────────────
def fetch_asset_history(symbol: str, years: int = FETCH_YEARS):
    """자산 일별 종가 Series 반환 (중복 인덱스/결측 방어). 실패 시 None."""
    try:
        import yfinance as yf
        df = yf.Ticker(symbol).history(period=f"{years}y", interval="1d", auto_adjust=True)
        if df is None or df.empty:
            return None
        if df.index.has_duplicates:
            df = df[~df.index.duplicated(keep="last")]
        close = df["Close"].dropna()
        return close if len(close) > 0 else None
    except Exception as e:  # pragma: no cover - 네트워크 경로
        print(f"  [asset_monitor fetch {symbol}] {type(e).__name__}: {e}", file=sys.stderr)
        return None


def _fmt_value(x: float, meta: dict) -> str:
    d = meta.get("decimals", 2)
    body = f"{x:,.{d}f}"
    return f"{meta.get('prefix','')}{body}{meta.get('suffix','')}"


def _normalize_close(close):
    """종가 Series 인덱스를 tz 제거 + 자정 정규화(일 단위). 날짜 기준 슬라이스를 안전하게.

    여러 자산(거래소 tz 상이)·임의 날짜 T 로 point-in-time 슬라이스를 할 때 tz 혼선을
    막는다. 롤링/최소·최대는 구성 종가 집합이 동일해 결과 불변.
    """
    idx = close.index
    try:
        if getattr(idx, "tz", None) is not None:
            idx = idx.tz_localize(None)
    except (TypeError, AttributeError):
        pass
    out = close.copy()
    out.index = idx.normalize()
    return out[~out.index.duplicated(keep="last")]


def _missing_payload(meta: dict) -> dict:
    return {
        "id": meta["id"], "name": meta["name"], "symbol": meta["symbol"],
        "is_yield": meta["is_yield"], "unit": meta["unit"],
        "value": None, "value_disp": "N/A", "as_of": None,
        "status": "MISSING", "ranges": [], "band": None,
        "near_high": False, "drawdown_pct": None, "sma_gap_pct": None,
        "above_sma200": None, "change_3m_pct": None,
    }


def _compute_at(meta: dict, close, ref_ts, dd_ser=None, gap_ser=None) -> dict | None:
    """정규화된 종가 Series + 기준일 ref_ts(Timestamp) → 그 시점 카드 페이로드.

    close/dd_ser/gap_ser 는 _normalize_close 로 정규화된 전체 시계열(미래 포함 가능).
    ref_ts 이하 데이터만 사용해 point-in-time 평가한다. ref_ts 이하 데이터가 없으면 None.
    신선도(STALE)는 ref_ts 기준(선택일에 데이터가 붙어있는지)으로 판정한다.
    """
    is_yield = meta["is_yield"]
    sub = close[close.index <= ref_ts]
    if len(sub) == 0:
        return None
    last = float(sub.iloc[-1])
    last_ts = sub.index[-1]
    last_date = last_ts.date()
    lag_days = (ref_ts.normalize() - last_ts).days
    status = "STALE" if lag_days > STALE_MAX_LAG_DAYS else "OK"

    # 1/3/5년 range position (앵커 = 선택일의 마지막 종가일)
    ranges = []
    rp = {}
    for yrs in RANGE_WINDOWS_YEARS:
        cutoff = last_ts - timedelta(days=int(yrs * 365.25))
        win = sub[sub.index >= cutoff]
        lo, hi = (float(win.min()), float(win.max())) if len(win) >= 2 else (None, None)
        pos = range_pos(last, lo, hi)
        rp[yrs] = pos
        ranges.append({
            "years": yrs,
            "pos": round(pos, 1) if pos is not None else None,
            "low": _fmt_value(lo, meta) if lo is not None else None,
            "high": _fmt_value(hi, meta) if hi is not None else None,
        })

    # 5년 분포 기반 D/G 백분위 (가격 자산만) — 각 과거일은 그날까지의 분포로 point-in-time
    dd_now = gap_now = dd_pctile = gap_pctile = None
    if not is_yield and dd_ser is not None and gap_ser is not None:
        dd_sub = dd_ser[dd_ser.index <= ref_ts]
        gap_sub = gap_ser[gap_ser.index <= ref_ts]
        cutoff5 = last_ts - timedelta(days=int(PERCENTILE_WINDOW_YEARS * 365.25))
        dd_5y = dd_sub[dd_sub.index >= cutoff5].dropna().tolist()
        gap_5y = gap_sub[gap_sub.index >= cutoff5].dropna().tolist()
        dd_now = float(dd_sub.iloc[-1]) if len(dd_sub) and dd_sub.notna().iloc[-1] else None
        gap_now = float(gap_sub.iloc[-1]) if len(gap_sub) and gap_sub.notna().iloc[-1] else None
        if len(dd_5y) >= MIN_OBS_FOR_5Y and dd_now is not None:
            dd_pctile = percentile(dd_5y, dd_now)
        if len(gap_5y) >= MIN_OBS_FOR_5Y and gap_now is not None:
            gap_pctile = percentile(gap_5y, gap_now)

    if is_yield:
        pos_internal = pos_internal_yield(rp.get(1), rp.get(3), rp.get(5))
    else:
        pos_internal = pos_internal_price(rp.get(1), dd_pctile, gap_pctile)
    band = band_for(pos_internal) if status == "OK" else None

    # 추세 참고 (ref_ts 이하만)
    sma200 = sub.rolling(SMA_GAP_WINDOW, min_periods=SMA_GAP_WINDOW).mean()
    above_sma = (last > float(sma200.iloc[-1])) if len(sma200) and sma200.notna().iloc[-1] else None
    chg_3m = None
    if len(sub) > TREND_CHANGE_DAYS:
        base = float(sub.iloc[-1 - TREND_CHANGE_DAYS])
        if base != 0:
            chg_3m = round((last / base - 1.0) * 100.0, 1)

    return {
        "id": meta["id"],
        "name": meta["name"],
        "symbol": meta["symbol"],
        "is_yield": is_yield,
        "unit": meta["unit"],
        "value": last,
        "value_disp": _fmt_value(last, meta),
        "as_of": str(last_date),
        "status": status,
        "ranges": ranges,                       # 1/3/5Y 게이지
        "band": band,                           # 구간 라벨 (None=산정 불가)
        "near_high": near_high(rp.get(1), is_yield),
        "drawdown_pct": round(dd_now, 1) if dd_now is not None else None,
        "sma_gap_pct": round(gap_now, 1) if gap_now is not None else None,
        "above_sma200": above_sma,
        "change_3m_pct": chg_3m,
    }


def _rolls_for(meta: dict, close):
    """가격 자산의 낙폭/이격 시계열(정규화 close 기준). 금리형은 (None, None)."""
    if meta["is_yield"]:
        return None, None
    dd_days = DRAWDOWN_HIGH_DAYS_BTC if meta["id"] == "BTC" else DRAWDOWN_HIGH_DAYS
    return _drawdown_series(close, dd_days), _sma_gap_series(close, SMA_GAP_WINDOW)


def _compute_one(meta: dict, close, today_str: str) -> dict:
    """단일 자산 종가 Series → 오늘 기준 카드 페이로드 dict (하위호환 래퍼)."""
    import pandas as pd
    closeN = _normalize_close(close)
    dd_ser, gap_ser = _rolls_for(meta, closeN)
    ref_ts = pd.Timestamp(datetime.strptime(today_str, "%Y-%m-%d").date())
    payload = _compute_at(meta, closeN, ref_ts, dd_ser, gap_ser)
    return payload if payload is not None else _missing_payload(meta)


def build_asset_monitor(today: str | None = None) -> list[dict]:
    """5자산 순회 → 오늘 기준 카드 페이로드 리스트. 수집 실패 자산은 MISSING."""
    today_str = today or date.today().strftime("%Y-%m-%d")
    out = []
    for meta in ASSETS:
        close = fetch_asset_history(meta["symbol"])
        if close is None or len(close) < SMA_GAP_WINDOW:
            out.append(_missing_payload(meta))
            continue
        out.append(_compute_one(meta, close, today_str))
    return out


def build_asset_monitor_history(today: str | None = None,
                                lookback_days: int = 365) -> dict:
    """지난 lookback_days(기본 1년) 거래일별 시점일치 평가를 미리 계산.

    반환: {"dates": ["YYYY-MM-DD", ...오름차순],
            "latest": "YYYY-MM-DD",
            "by_date": {"YYYY-MM-DD": [자산 페이로드 5개], ...}}

    - 추가 네트워크 없음: 자산별 6년 시계열을 1회 fetch 후 날짜별 슬라이스로 재계산.
    - 마스터 축: 지수(^GSPC 우선) 거래일 1년치. 각 자산은 해당일 이하 마지막 종가 사용
      (주말/휴장 공백은 자산별로 흡수). 데이터 없는 자산·날짜는 MISSING.
    """
    import pandas as pd
    today_str = today or date.today().strftime("%Y-%m-%d")
    today_ts = pd.Timestamp(datetime.strptime(today_str, "%Y-%m-%d").date())
    start_ts = today_ts - timedelta(days=int(lookback_days))

    series: dict = {}
    rolls: dict = {}
    for meta in ASSETS:
        close = fetch_asset_history(meta["symbol"])
        if close is None or len(close) < SMA_GAP_WINDOW:
            series[meta["id"]] = None
            rolls[meta["id"]] = (None, None)
            continue
        cN = _normalize_close(close)
        series[meta["id"]] = cN
        rolls[meta["id"]] = _rolls_for(meta, cN)

    # 마스터 거래일 축 — 지수 우선, 없으면 가용 자산 순
    master_idx = None
    for pref in ("SPX", "NDX", "GOLD", "BTC", "US10Y"):
        s = series.get(pref)
        if s is not None:
            master_idx = s.index
            break
    if master_idx is None:
        return {"dates": [], "latest": today_str, "by_date": {}}

    master_dates = [d for d in master_idx if start_ts <= d <= today_ts]
    master_dates = sorted(set(master_dates))
    if not master_dates:
        return {"dates": [], "latest": today_str, "by_date": {}}

    by_date: dict = {}
    for T in master_dates:
        key = T.strftime("%Y-%m-%d")
        cards = []
        for meta in ASSETS:
            cN = series.get(meta["id"])
            if cN is None:
                cards.append(_missing_payload(meta))
                continue
            dd_ser, gap_ser = rolls.get(meta["id"], (None, None))
            payload = _compute_at(meta, cN, T, dd_ser, gap_ser)
            cards.append(payload if payload is not None else _missing_payload(meta))
        by_date[key] = cards

    dates = [T.strftime("%Y-%m-%d") for T in master_dates]
    return {"dates": dates, "latest": dates[-1], "by_date": by_date}
