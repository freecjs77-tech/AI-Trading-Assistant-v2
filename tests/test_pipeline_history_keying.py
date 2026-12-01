"""회귀 가드: signals_history 기록이 '실행일(UTC)'이 아니라 '실제 거래 세션
(data_date)' 키로, is_trading_day 게이트 없이 이뤄지는지 소스 수준에서 확인.

배경: 과거 Step 6은 `if is_trading_day:` (= yfinance 마지막 봉 == date.today()
UTC) 로 게이트돼 있었다. 스케줄 잡이 UTC 00~05시(미국 세션 기준 다음 UTC
날짜)에 돌면서 실행일이 세션보다 하루 앞서 항상 False가 되어 signals_history
가 2026-10-30에서 멈췄다(portfolio_daily 는 영향 없이 계속 갱신). 이 테스트는
그 게이트가 되살아나지 않도록 막는다.
"""
import os
import re

PIPELINE = os.path.join(os.path.dirname(__file__), "..", "pipeline.py")


def _source():
    return open(PIPELINE, encoding="utf-8").read()


def test_history_update_uses_data_date_not_run_date():
    src = _source()
    # primary + owner 둘 다 data_date 기준 신규-세션 가드를 사용
    assert "data_date = meta.get(\"date\", today)" in src
    assert "if data_date not in history:" in src
    assert "_owner_data_date" in src
    assert "if _owner_data_date not in _owner_history:" in src


def test_history_update_not_gated_by_is_trading_day():
    """Step 6/owner 이력 기록이 `if is_trading_day:` 로 다시 게이트되지 않도록."""
    src = _source()
    # save_today 호출이 is_trading_day 조건 블록 안에 있지 않아야 한다.
    # (is_trading_day 자체는 fetch 메시지/표시용으로 남아있을 수 있음)
    for m in re.finditer(r"if is_trading_day:", src):
        window = src[m.end():m.end() + 400]
        assert "save_today(" not in window, (
            "signals_history write must not be gated by is_trading_day"
        )
