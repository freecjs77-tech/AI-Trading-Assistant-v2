"""트렌드 Total Assets — 어제 대비 증감 테스트."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import report_generator as rg  # noqa: E402


# ── 포맷 ──────────────────────────────────────────────
def test_fmt_krw_delta_man():
    assert rg._fmt_krw_delta(12340000) == "+₩1,234만"
    assert rg._fmt_krw_delta(-15750000) == "-₩1,575만"


def test_fmt_krw_delta_eok():
    assert rg._fmt_krw_delta(135000000) == "+₩1.35억"
    assert rg._fmt_krw_delta(-250000000) == "-₩2.50억"


def test_fmt_krw_delta_small_and_none():
    assert rg._fmt_krw_delta(5000) == "+₩5,000"
    assert rg._fmt_krw_delta(None) is None
    assert rg._fmt_krw_delta(0) == "+₩0"


# ── payload day_change ────────────────────────────────
def _daily(total_prev, total_now, rest_prev=None, rest_now=None):
    d = {
        "2026-06-01": {"total_value_krw": total_prev, "cost_basis_krw": 0, "pnl_krw": 0},
        "2026-06-02": {"total_value_krw": total_now, "cost_basis_krw": 0, "pnl_krw": 0},
    }
    if rest_prev is not None:
        d["2026-06-01"]["rest_now_krw"] = rest_prev
        d["2026-06-02"]["rest_now_krw"] = rest_now
    return d


def test_day_change_from_last_two_snapshots():
    p = rg._build_owner_payload(_daily(1_000_000_000, 1_050_000_000))
    assert round(p["latest"]["day_change_krw"]) == 50_000_000
    assert p["latest"]["day_change_disp"] == "+₩5,000만"  # 5천만 < 1억 → 만 포맷


def test_day_change_negative():
    p = rg._build_owner_payload(_daily(1_000_000_000, 970_000_000))
    assert round(p["latest"]["day_change_krw"]) == -30_000_000
    assert p["latest"]["day_change_disp"] == "-₩3,000만"


def test_day_change_ex_dit_uses_rest():
    # 디아이티 제외 증감은 rest_now_krw 차이
    p = rg._build_owner_payload(
        _daily(1_000_000_000, 1_050_000_000, rest_prev=400_000_000, rest_now=410_000_000)
    )
    assert round(p["latest"]["day_change_ex_dit_krw"]) == 10_000_000
    assert p["latest"]["day_change_ex_dit_disp"] == "+₩1,000만"


def test_day_change_none_when_single_snapshot():
    d = {"2026-06-02": {"total_value_krw": 1_000_000_000, "cost_basis_krw": 0, "pnl_krw": 0}}
    p = rg._build_owner_payload(d)
    assert p["latest"]["day_change_krw"] is None
    assert p["latest"]["day_change_disp"] is None
