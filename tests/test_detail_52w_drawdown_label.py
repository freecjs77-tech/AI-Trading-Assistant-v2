"""상세 페이지 52주 레인지 라벨 — '52주 고점 대비 N% 하락' 표시 회귀 테스트.

기존엔 '현재 위치 {range_pct}%'(52주 범위 내 위치)를 보여줬으나, 52주 고점
대비 하락률(drawdown_52w)로 변경. detail_template.html 의 실제 <span class=
"current"> 표현식을 추출해 렌더함으로써 템플릿 내용을 직접 검증한다.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from jinja2 import Environment  # noqa: E402

TEMPLATE = os.path.join(os.path.dirname(__file__), "..", "templates", "detail_template.html")


def _current_label_expr():
    html = open(TEMPLATE, encoding="utf-8").read()
    m = re.search(r'<span class="current">(.*?)</span>', html, re.S)
    assert m, "current label span not found in detail_template.html"
    return m.group(1)


def _render(expr, drawdown_52w):
    env = Environment(autoescape=False)
    env.filters["f0"] = lambda x: f"{x:.0f}" if isinstance(x, (int, float)) else str(x)
    env.filters["f1"] = lambda x: f"{x:.1f}" if isinstance(x, (int, float)) else str(x)
    return env.from_string(expr).render(drawdown_52w=drawdown_52w, range_pct=50)


def test_template_uses_drawdown_not_position():
    expr = _current_label_expr()
    assert "drawdown_52w" in expr, "label should be driven by drawdown_52w"
    assert "현재 위치" not in expr, "old position wording should be gone"


def test_drawdown_label_when_below_high():
    expr = _current_label_expr()
    assert _render(expr, -15.23).strip() == "52주 고점 대비 15.2% 하락"


def test_near_high_label():
    expr = _current_label_expr()
    assert _render(expr, -0.01).strip() == "52주 신고가 근접"
    assert _render(expr, 0.0).strip() == "52주 신고가 근접"


def test_deep_drawdown_label():
    expr = _current_label_expr()
    assert _render(expr, -40.87).strip() == "52주 고점 대비 40.9% 하락"


def test_none_safe():
    expr = _current_label_expr()
    assert _render(expr, None).strip() == "N/A"


def test_range_bar_markup_retained():
    # 저점/고점 레인지 바 자체는 유지 (시각 맥락)
    html = open(TEMPLATE, encoding="utf-8").read()
    assert "range-bar" in html
    assert "range-marker" in html
