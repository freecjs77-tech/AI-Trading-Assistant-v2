"""asset_monitor 날짜 슬라이더용 point-in-time 히스토리 테스트 (네트워크 없음).

build_asset_monitor_history 는 자산별 전체 시계열을 1회 받아 날짜별로 슬라이스해
그날 기준 평가를 재계산한다. 여기서는 fetch_asset_history 를 합성 시계열로
monkeypatch 하여 네트워크 없이 구조·시점일치·슬라이더 렌더를 검증한다.
"""
import math
import os
import sys
import tempfile

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import asset_monitor as am  # noqa: E402
from report_generator import generate_asset_monitor_page  # noqa: E402

TODAY = "2026-12-04"


def _synth_series(symbol: str) -> pd.Series:
    """약 6.5년치 영업일 합성 종가 (추세+사인, 자산별 상이)."""
    idx = pd.bdate_range(end=TODAY, periods=1650)
    base = {"^GSPC": 5000, "^NDX": 18000, "^TNX": 4.0, "BTC-USD": 60000, "GC=F": 2500}.get(symbol, 100)
    vals = []
    for i in range(len(idx)):
        drift = 1.0 + 0.00025 * i
        wave = 1.0 + 0.12 * math.sin(i / 55.0)
        vals.append(base * drift * wave)
    return pd.Series(vals, index=idx)


@pytest.fixture
def patched_fetch(monkeypatch):
    monkeypatch.setattr(am, "fetch_asset_history", lambda symbol, years=6: _synth_series(symbol))


def test_history_structure(patched_fetch):
    h = am.build_asset_monitor_history(TODAY, lookback_days=365)
    assert h["dates"], "날짜 축이 비어 있음"
    # 오름차순 정렬 + latest == 마지막
    assert h["dates"] == sorted(h["dates"])
    assert h["latest"] == h["dates"][-1]
    # 대략 1년치 영업일 (여유 범위)
    assert 230 <= len(h["dates"]) <= 262
    # 모든 날짜 키가 by_date 에 있고 자산 5개
    for d in h["dates"]:
        cards = h["by_date"][d]
        assert len(cards) == len(am.ASSETS)


def test_history_point_in_time(patched_fetch):
    """각 날짜 카드의 as_of 는 그 선택일을 넘지 않는다 (미래 데이터 누출 없음)."""
    h = am.build_asset_monitor_history(TODAY, lookback_days=365)
    mid = h["dates"][len(h["dates"]) // 2]
    for card in h["by_date"][mid]:
        if card["as_of"]:
            assert card["as_of"] <= mid, f"{card['id']} as_of {card['as_of']} > 선택일 {mid}"


def test_history_evaluation_varies_by_date(patched_fetch):
    """서로 다른 두 날짜의 평가(가격/밴드 등)가 달라질 수 있다 (슬라이더 효과)."""
    h = am.build_asset_monitor_history(TODAY, lookback_days=365)
    first, last = h["dates"][0], h["dates"][-1]
    v_first = {c["id"]: c["value_disp"] for c in h["by_date"][first]}
    v_last = {c["id"]: c["value_disp"] for c in h["by_date"][last]}
    assert v_first != v_last, "모든 자산 값이 날짜와 무관하게 동일 (point-in-time 아님)"


def test_slider_rendered_with_history(patched_fetch):
    h = am.build_asset_monitor_history(TODAY, lookback_days=365)
    latest_cards = h["by_date"][h["latest"]]
    with tempfile.TemporaryDirectory() as d:
        out = generate_asset_monitor_page(latest_cards, d, TODAY, history=h)
        html = open(out, encoding="utf-8").read()
    # 슬라이더 UI + 임베드 데이터 + 재렌더 엔진 존재
    assert 'id="dsRange"' in html
    assert "const ASSET_HISTORY" in html
    assert "function renderDate" in html or "renderDate(" in html
    assert 'id="assetGrid"' in html and 'id="ovAxis"' in html


def test_no_slider_without_history():
    """history 미전달 시 슬라이더/임베드 없이 단일일 페이지 (하위호환)."""
    cards = am.build_asset_monitor.__wrapped__ if hasattr(am.build_asset_monitor, "__wrapped__") else None
    # 합성 카드 1개로 충분
    card = {
        "id": "SPX", "name": "S&P 500", "symbol": "^GSPC", "is_yield": False,
        "unit": "index", "value": 5000.0, "value_disp": "5,000.00", "as_of": TODAY,
        "status": "OK", "ranges": [{"years": 1, "pos": 50.0, "low": "4,000", "high": "6,000"}],
        "band": {"key": "neutral", "min": 40, "label": "중립", "tone": "neutral", "action": "관망"},
        "near_high": False, "drawdown_pct": 3.0, "sma_gap_pct": 1.0,
        "above_sma200": True, "change_3m_pct": 2.0,
    }
    with tempfile.TemporaryDirectory() as d:
        out = generate_asset_monitor_page([card], d, TODAY)
        html = open(out, encoding="utf-8").read()
    assert 'id="dsRange"' not in html
    assert "const ASSET_HISTORY" not in html
