import numpy as np
import pandas as pd
import pytest

from src.features.atr import atr, stop_price, take_profit_price, trailing_stop


def _make_ohlc(periods=100):
    idx = pd.date_range("2024-01-01", periods=periods, freq="5min", tz="UTC")
    close = 100 + np.cumsum(np.random.default_rng(42).normal(0, 0.1, periods))
    return pd.DataFrame(
        {
            "Open": close - 0.05,
            "High": close + 0.2,
            "Low": close - 0.2,
            "Close": close,
            "Tick_volume": [1000] * periods,
        },
        index=idx,
    )


def test_atr_returns_series():
    df = _make_ohlc(100)
    atr_vals = atr(df, period=14)
    assert isinstance(atr_vals, pd.Series)
    assert len(atr_vals) == 100
    assert atr_vals.isna().sum() == 13


def test_atr_values_are_positive():
    df = _make_ohlc(200)
    atr_vals = atr(df, period=14).dropna()
    assert (atr_vals > 0).all()


def test_stop_price_long():
    stop = stop_price(100.0, 1, atr_value=2.0, stop_multiple=2.0)
    assert stop == pytest.approx(96.0)


def test_stop_price_short():
    stop = stop_price(100.0, -1, atr_value=2.0, stop_multiple=2.0)
    assert stop == pytest.approx(104.0)


def test_take_profit_long():
    tp = take_profit_price(100.0, 1, atr_value=2.0, tp_multiple=3.0)
    assert tp == pytest.approx(106.0)


def test_take_profit_short():
    tp = take_profit_price(100.0, -1, atr_value=2.0, tp_multiple=3.0)
    assert tp == pytest.approx(94.0)


def test_trailing_stop_long_first():
    stop = trailing_stop(100.0, 1, atr_value=2.0, trail_multiple=3.0, current_stop=None)
    assert stop == pytest.approx(94.0)


def test_trailing_stop_long_locks_in():
    first = trailing_stop(
        100.0, 1, atr_value=2.0, trail_multiple=3.0, current_stop=None
    )
    second = trailing_stop(
        102.0, 1, atr_value=2.0, trail_multiple=3.0, current_stop=first
    )
    assert second > first


def test_trailing_stop_short_locks_in():
    first = trailing_stop(
        100.0, -1, atr_value=2.0, trail_multiple=3.0, current_stop=None
    )
    second = trailing_stop(
        98.0, -1, atr_value=2.0, trail_multiple=3.0, current_stop=first
    )
    assert second < first


def test_trailing_stop_does_not_loosen():
    first = trailing_stop(
        100.0, 1, atr_value=2.0, trail_multiple=3.0, current_stop=None
    )
    second = trailing_stop(
        99.0, 1, atr_value=2.0, trail_multiple=3.0, current_stop=first
    )
    assert second == first



