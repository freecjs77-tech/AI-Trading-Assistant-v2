"""asset_monitor 페이지 렌더 테스트 (합성 데이터, 네트워크 없음)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from report_generator import generate_asset_monitor_page  # noqa: E402


def _card(**kw):
    base = {
        "id": "SPX", "name": "S&P 500", "symbol": "^GSPC", "is_yield": False,
        "unit": "index", "value": 6810.0, "value_disp": "6,810.00",
        "as_of": "2026-12-04", "status": "OK",
        "ranges": [
            {"years": 1, "pos": 92.0, "low": "5,000", "high": "6,900"},
            {"years": 3, "pos": 94.0, "low": "4,000", "high": "6,900"},
            {"years": 5, "pos": 96.0, "low": "3,500", "high": "6,900"},
        ],
        "band": {"key": "overheated", "min": 0, "label": "과열·고점권", "tone": "red", "action": "신규 매수 주의"},
        "near_high": True, "drawdown_pct": 1.3, "sma_gap_pct": 5.2,
        "above_sma200": True, "change_3m_pct": 8.1,
    }
    base.update(kw)
    return base


def _render(cards):
    with tempfile.TemporaryDirectory() as d:
        out = generate_asset_monitor_page(cards, d, "2026-12-04")
        return open(out, encoding="utf-8").read()


def test_renders_all_cards_and_labels():
    cards = [
        _card(),
        _card(id="US10Y", name="미국 10년 국채", symbol="^TNX", is_yield=True,
              value_disp="5.31%",
              ranges=[{"years": 1, "pos": 100.0, "low": "3.5", "high": "5.3"}],
              band={"key": "undervalued", "min": 80, "label": "저평가권", "tone": "green", "action": "분할매수 참고"},
              near_high=False, drawdown_pct=None, sma_gap_pct=None),
    ]
    html = _render(cards)
    assert "S&P 500" in html and "미국 10년 국채" in html
    assert "과열·고점권" in html and "저평가권" in html
    assert "고점 매수 주의" in html          # SPX near_high
    # 리디자인: 구간은 존 색(z-*)으로, 국채 반전은 축 라벨/금리 위치 표기로 표현
    assert "z-hot" in html and "z-cheap" in html   # 과열(red)·저평가(green) 존
    assert "고금리 (저평가)" in html                # 국채 축 반전 라벨
    assert "금리 100.0%" in html                    # 국채 금리 위치 표기


def test_missing_status_shows_unavailable():
    cards = [_card(status="MISSING", band=None, value_disp="N/A", ranges=[])]
    html = _render(cards)
    assert "산정 불가" in html


def test_near_high_yield_warning():
    cards = [_card(id="US10Y", name="미국 10년 국채", is_yield=True, near_high=True,
                   band={"key": "overheated", "min": 0, "label": "과열·고점권", "tone": "red", "action": "주의"})]
    html = _render(cards)
    assert "저금리(고평가) 주의" in html
