"""Regression guard — all user-facing pages share the single sidebar partial.

목적: 사이드바가 페이지마다 하드코딩돼 메뉴가 drift 하던 문제(자산 모니터/Wife Risk
누락 등)를 방지한다. 메뉴 추가/변경은 templates/_sidebar.html 한 곳에서만 이뤄져야 한다.

검증 2축:
  (1) 소스 수준 — 각 페이지 템플릿이 {% include "_sidebar.html" %} 를 쓰고,
      자체 인라인 <nav id="sidebar"> 하드코딩을 갖지 않는다.
  (2) 렌더 수준 — _sidebar.html 이 7개 메뉴를 모두 내고, nav_prefix 가 모든
      내부 href 에 올바르게 적용된다(상세 페이지의 '../' 경로).
"""
import os
import re

import pytest
from jinja2 import Environment, FileSystemLoader

PROJECT_DIR = os.path.join(os.path.dirname(__file__), "..")
TEMPLATES_DIR = os.path.join(PROJECT_DIR, "templates")

# 공유 사이드바를 반드시 include 해야 하는 페이지 템플릿
PAGES_USING_SIDEBAR = [
    "report_template.html",
    "portfolio_stops.html",
    "trend_template.html",
    "scanner_unified_template.html",
    "asset_monitor.html",
    "detail_template.html",
]

# 사이드바에 반드시 존재해야 하는 7개 메뉴 (라벨·순서·링크 대상은 영어 유지)
EXPECTED_MENUS = [
    "My Portfolio",
    "Wife Portfolio",
    "Scanner",
    "My Risk",
    "Wife Risk",
    "Trend",
    "Asset monitor",
]


def _read(name: str) -> str:
    with open(os.path.join(TEMPLATES_DIR, name), encoding="utf-8") as f:
        return f.read()


@pytest.mark.parametrize("template_name", PAGES_USING_SIDEBAR)
def test_page_includes_shared_sidebar(template_name):
    """각 페이지 템플릿은 공유 사이드바 파셜을 include 해야 한다."""
    content = _read(template_name)
    assert re.search(r'{%\s*include\s*"_sidebar\.html"\s*%}', content), (
        f"{template_name}: 공유 사이드바 include 가 없음 (인라인 사이드바로 drift 위험)"
    )


@pytest.mark.parametrize("template_name", PAGES_USING_SIDEBAR)
def test_page_has_no_inline_sidebar_nav(template_name):
    """페이지 템플릿에 자체 인라인 <nav id="sidebar"> 하드코딩이 없어야 한다."""
    content = _read(template_name)
    assert 'id="sidebar"' not in content, (
        f"{template_name}: 인라인 <nav id=\"sidebar\"> 가 남아 있음 — _sidebar.html 로 통일 필요"
    )


def _sidebar_env() -> Environment:
    return Environment(loader=FileSystemLoader(TEMPLATES_DIR), autoescape=False)


def _base_ctx(nav_prefix: str = "") -> dict:
    """7개 메뉴가 모두 렌더되도록 wife 링크 포함한 완전한 context."""
    return {
        "nav_prefix": nav_prefix,
        "active_nav": "portfolio",
        "date": "2026-12-03",
        "date_ko": "2026년 12월 3일 (목요일)",
        "nav_portfolio": "report_2026-12-03.html",
        "nav_wife": "report_wife_2026-12-03.html",
        "nav_scanner": "scanner_2026-12-03.html",
        "nav_trend": "trend_2026-12-03.html",
        "portfolio_stop_page_me": "portfolio_stops_2026-12-03.html",
        "portfolio_stop_page_wife": "portfolio_stops_wife_2026-12-03.html",
        "portfolio_stop_summary": None,
    }


def test_sidebar_renders_all_seven_menus():
    """_sidebar.html 렌더 출력에 7개 메뉴가 모두 존재해야 한다."""
    tmpl = _sidebar_env().get_template("_sidebar.html")
    html = tmpl.render(**_base_ctx())
    for label in EXPECTED_MENUS:
        assert f">{label}</span>" in html, f"사이드바에 '{label}' 메뉴 누락"


@pytest.mark.parametrize("active,label", [
    ("portfolio", "My Portfolio"),
    ("wife", "Wife Portfolio"),
    ("scanner", "Scanner"),
    ("trend", "Trend"),
    ("risk_me", "My Risk"),
    ("risk_wife", "Wife Risk"),
    ("asset_monitor", "Asset monitor"),
])
def test_sidebar_active_highlight(active, label):
    """active_nav 에 맞는 메뉴 하나만 하이라이트(bg-[#141f38]) 돼야 한다."""
    ctx = _base_ctx()
    ctx["active_nav"] = active
    html = _sidebar_env().get_template("_sidebar.html").render(**ctx)
    # 하이라이트된 anchor 들의 라벨만 추출
    highlighted = []
    for m in re.finditer(r'<a class="([^"]*)"[^>]*>(.*?)</a>', html, re.S):
        cls, inner = m.group(1), m.group(2)
        labs = re.findall(r"<span>([^<]+)</span>", inner)
        if "bg-[#141f38]" in cls and labs:
            highlighted.append(labs[-1])
    assert highlighted == [label], (
        f"active_nav={active!r}: 기대 하이라이트 [{label}], 실제 {highlighted}"
    )


def test_sidebar_nav_prefix_applied_for_detail_pages():
    """nav_prefix='../' 이면 모든 내부 href 가 '../' 로 시작해야 한다 (details/ 하위용)."""
    html = _sidebar_env().get_template("_sidebar.html").render(**_base_ctx(nav_prefix="../"))
    internal = re.findall(r'href="([^"]+)"', html)
    # github Run Workflow(절대 URL) 는 제외, 내부 페이지 링크만 검사
    page_links = [h for h in internal if not h.startswith("http")]
    assert page_links, "내부 페이지 링크가 하나도 없음"
    for h in page_links:
        assert h.startswith("../"), f"nav_prefix 미적용 링크: {h}"


def test_sidebar_no_prefix_by_default():
    """nav_prefix 기본('')이면 내부 href 가 '../' 로 시작하지 않아야 한다 (루트 페이지)."""
    html = _sidebar_env().get_template("_sidebar.html").render(**_base_ctx())
    internal = [h for h in re.findall(r'href="([^"]+)"', html) if not h.startswith("http")]
    assert internal, "내부 페이지 링크가 하나도 없음"
    for h in internal:
        assert not h.startswith("../"), f"기본 렌더인데 '../' 접두사가 붙음: {h}"
