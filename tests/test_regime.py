"""Tests for src/features/regime.py."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.features.regime import (
    composite_regime,
    regime_allows_trades,
    trend_regime,
    volatility_regime,
)


@pytest.fixture
def sample_df():
    n = 500
    idx = pd.date_range("2025-01-01", periods=n, freq="5min", tz="UTC")
    close = 100 + np.cumsum(np.random.default_rng(42).normal(0, 0.1, n))
    high = close + np.abs(np.random.default_rng(42).normal(0, 0.05, n))
    low = close - np.abs(np.random.default_rng(42).normal(0, 0.05, n))
    vol = np.random.default_rng(42).poisson(1000, n)
    return pd.DataFrame(
        {"Open": close, "High": high, "Low": low, "Close": close, "Tick_volume": vol},
        index=idx,
    )


class TestVolatilityRegime:
    def test_output_shape(self, sample_df):
        r = volatility_regime(sample_df)
        assert len(r) == len(sample_df)
        assert r.dtype == int

    def test_values_are_neg1_0_1(self, sample_df):
        r = volatility_regime(sample_df)
        assert set(r.dropna().unique()).issubset({-1, 0, 1})

    def test_high_vol_when_spike(self):
        idx = pd.date_range("2025-01-01", periods=200, freq="5min", tz="UTC")
        close = np.ones(200) * 100
        high = close + 0.1
        low = close - 0.1
        high[100:] = 110
        low[100:] = 90
        df = pd.DataFrame(
            {
                "Open": close,
                "High": high,
                "Low": low,
                "Close": close,
                "Tick_volume": np.ones(200) * 1000,
            },
            index=idx,
        )
        r = volatility_regime(df, lookback=96)
        last_vals = r.iloc[150:].value_counts()
        assert last_vals.get(1, 0) >= len(r.iloc[150:]) * 0.5


class TestTrendRegime:
    def test_output_shape(self, sample_df):
        r = trend_regime(sample_df)
        assert len(r) == len(sample_df)
        assert r.dtype == int

    def test_values_are_neg1_0_1(self, sample_df):
        r = trend_regime(sample_df)
        assert set(r.dropna().unique()).issubset({-1, 0, 1})


class TestCompositeRegime:
    def test_output_columns(self, sample_df):
        r = composite_regime(sample_df)
        expected = {
            "vol_low",
            "vol_normal",
            "vol_high",
            "trending",
            "ranging",
            "rsi_oversold",
            "rsi_overbought",
        }
        assert set(r.columns) == expected

    def test_all_bool(self, sample_df):
        r = composite_regime(sample_df)
        assert r.dtypes.eq(bool).all()


class TestRegimeAllowsTrades:
    def test_default_allows_all(self, sample_df):
        reg = composite_regime(sample_df)
        mask = regime_allows_trades(reg)
        assert mask.all()

    def test_block_trending(self, sample_df):
        reg = composite_regime(sample_df)
        mask = regime_allows_trades(reg, allow_trending=False)
        assert not mask[reg["trending"]].any()
        assert mask[~reg["trending"]].all()

    def test_block_high_vol(self, sample_df):
        reg = composite_regime(sample_df)
        mask = regime_allows_trades(reg, allow_high_vol=False)
        assert not mask[reg["vol_high"]].any()
        assert mask[~reg["vol_high"]].all()
