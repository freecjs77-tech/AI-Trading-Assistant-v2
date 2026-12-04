"""asset_monitor 순수 계산 함수 테스트 (네트워크 없음)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import asset_monitor as am  # noqa: E402


# ── range_pos ─────────────────────────────────────────
def test_range_pos_basic():
    assert am.range_pos(60, 50, 100) == 20.0
    assert am.range_pos(50, 50, 100) == 0.0
    assert am.range_pos(100, 50, 100) == 100.0


def test_range_pos_degenerate():
    assert am.range_pos(100, 100, 100) is None
    assert am.range_pos(50, None, 100) is None


def test_range_pos_clips():
    assert am.range_pos(120, 50, 100) == 100.0
    assert am.range_pos(10, 50, 100) == 0.0


# ── percentile ────────────────────────────────────────
def test_percentile_tie_midrank():
    assert am.percentile([1, 2, 2, 3], 2) == 50.0


def test_percentile_empty_or_none():
    assert am.percentile([], 2) is None
    assert am.percentile([1, 2, 3], None) is None


# ── oriented_1y (가격 vs 금리 방향) ───────────────────
def test_oriented_price_inverts():
    # 가격 고점(90%) → 저평가 지향 낮음(10)
    assert am.oriented_1y(90.0, is_yield=False) == 10.0


def test_oriented_yield_keeps():
    # 고금리(90%) → 저평가 지향 높음(90)
    assert am.oriented_1y(90.0, is_yield=True) == 90.0


def test_oriented_none():
    assert am.oriented_1y(None, False) is None


# ── pos_internal (가격) ───────────────────────────────
def test_pos_internal_price_cheap():
    # 1년 저점(range_pos_1y=5) + 큰 낙폭(dd pctile 95) + 낮은 이격(gap pctile 5)
    v = am.pos_internal_price(5.0, 95.0, 5.0)
    # 0.40*(95) + 0.35*(95) + 0.25*(95) = 95
    assert round(v, 1) == 95.0


def test_pos_internal_price_expensive():
    v = am.pos_internal_price(95.0, 5.0, 95.0)
    # 0.40*5 + 0.35*5 + 0.25*5 = 5
    assert round(v, 1) == 5.0


def test_pos_internal_price_renormalizes_on_missing():
    # 이격 결측 → range+dd 가중치로 재정규화
    v = am.pos_internal_price(10.0, 80.0, None)
    # (0.40*90 + 0.35*80) / 0.75
    assert round(v, 2) == round((0.40 * 90 + 0.35 * 80) / 0.75, 2)


def test_pos_internal_price_all_missing():
    assert am.pos_internal_price(None, None, None) is None


# ── pos_internal (금리) ───────────────────────────────
def test_pos_internal_yield_high():
    # 금리 1/3/5년 모두 100% → 저평가 100
    assert am.pos_internal_yield(100.0, 100.0, 100.0) == 100.0


def test_pos_internal_yield_weighted():
    v = am.pos_internal_yield(100.0, 0.0, 0.0)
    assert round(v, 2) == 40.0  # 0.40*100


# ── band_for ──────────────────────────────────────────
def test_band_boundaries():
    assert am.band_for(85)["key"] == "undervalued"
    assert am.band_for(80)["key"] == "undervalued"
    assert am.band_for(70)["key"] == "low"
    assert am.band_for(50)["key"] == "neutral"
    assert am.band_for(30)["key"] == "high"
    assert am.band_for(10)["key"] == "overheated"
    assert am.band_for(None) is None


# ── near_high ─────────────────────────────────────────
def test_near_high_price():
    assert am.near_high(95.0, is_yield=False) is True
    assert am.near_high(80.0, is_yield=False) is False


def test_near_high_yield_inverted():
    # 국채: 금리 위치 ≤10% (저금리=고평가) → 경고
    assert am.near_high(5.0, is_yield=True) is True
    assert am.near_high(50.0, is_yield=True) is False


# ── 시계열 지표 ───────────────────────────────────────
def test_drawdown_series():
    import pandas as pd
    close = pd.Series([100, 120, 90], index=pd.date_range("2026-01-01", periods=3))
    dd = am._drawdown_series(close, days=10)
    # 마지막: 100*(1 - 90/120) = 25
    assert round(float(dd.iloc[-1]), 1) == 25.0


def test_sma_gap_series():
    import pandas as pd
    close = pd.Series([10.0] * 199 + [11.0], index=pd.date_range("2026-01-01", periods=200))
    gap = am._sma_gap_series(close, window=200)
    # sma ≈ (199*10+11)/200 = 10.005, gap = 100*(11/10.005-1) ≈ 9.95
    assert 9.0 < float(gap.iloc[-1]) < 11.0
