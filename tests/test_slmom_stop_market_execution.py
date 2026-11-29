import pytest

from research.sandbox.sandbox_strategy_slmom import stop_market_fill


def test_long_stop_market_fills_at_stop_without_gap():
    assert stop_market_fill(85.0, 90.0, is_sell=True) == 85.0


def test_long_stop_market_fills_at_open_after_down_gap():
    assert stop_market_fill(85.0, 80.0, is_sell=True) == 80.0


def test_short_cover_stop_fills_at_stop_without_gap():
    assert stop_market_fill(115.0, 110.0, is_sell=False) == 115.0


def test_short_cover_stop_fills_at_open_after_up_gap():
    assert stop_market_fill(115.0, 120.0, is_sell=False) == 120.0


def test_invalid_stop_price_is_rejected():
    with pytest.raises(ValueError):
        stop_market_fill(0.0, 100.0, is_sell=True)
