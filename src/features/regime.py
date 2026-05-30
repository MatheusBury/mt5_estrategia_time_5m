from __future__ import annotations

import numpy as np
import pandas as pd


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(period).mean()
    avg_loss = loss.rolling(period).mean()
    rs = avg_gain / avg_loss.replace(0, float("nan"))
    return 100 - (100 / (1 + rs))


def compute_adx(
    high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14
) -> pd.Series:
    """Average Directional Index — trending strength (0-100).
    >25: trending, <20: ranging.
    """
    prev_close = close.shift(1)
    up_move = high - prev_close
    down_move = prev_close - low

    plus_dm = pd.Series(0.0, index=high.index)
    minus_dm = pd.Series(0.0, index=high.index)

    up_gt_down = (up_move > down_move) & (up_move > 0)
    down_gt_up = (down_move > up_move) & (down_move > 0)
    plus_dm[up_gt_down] = up_move[up_gt_down]
    minus_dm[down_gt_up] = down_move[down_gt_up]

    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    atr = tr.ewm(span=period, adjust=False).mean()

    plus_di = (
        100
        * plus_dm.ewm(span=period, adjust=False).mean()
        / atr.replace(0, float("nan"))
    )
    minus_di = (
        100
        * minus_dm.ewm(span=period, adjust=False).mean()
        / atr.replace(0, float("nan"))
    )

    dx = (
        100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, float("nan"))
    )
    adx = dx.ewm(span=period, adjust=False).mean()
    return adx


def volatility_regime(
    df: pd.DataFrame,
    lookback: int = 96,
    low_threshold: float = 0.3,
    high_threshold: float = 0.7,
) -> pd.Series:
    """Classify volatility regime: -1 low, 0 normal, 1 high.
    Uses rolling percentile rank of ATR.
    """
    close = df["Close"]
    tr = pd.concat(
        [
            df["High"] - df["Low"],
            (df["High"] - close.shift(1)).abs(),
            (df["Low"] - close.shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr = tr.rolling(lookback).mean()
    pct_rank = atr.rank(pct=True)
    regime = pd.Series(0, index=df.index)
    regime[pct_rank <= low_threshold] = -1
    regime[pct_rank >= high_threshold] = 1
    return regime


def trend_regime(
    df: pd.DataFrame,
    adx_period: int = 14,
    adx_trending: float = 25.0,
    rsq_period: int = 48,
    rsq_trending: float = 0.5,
) -> pd.Series:
    """Classify trend regime: -1 ranging, 1 trending.
    Uses ADX as primary, R² as secondary when ADX is borderline.
    """
    adx = compute_adx(df["High"], df["Low"], df["Close"], adx_period)

    close_vals = df["Close"].values
    x = np.arange(rsq_period)
    rsq = pd.Series(float("nan"), index=df.index)
    for i in range(rsq_period - 1, len(df)):
        y = close_vals[i - rsq_period + 1 : i + 1]
        if np.std(y) > 0:
            corr = np.corrcoef(x, y)[0, 1]
            rsq.iloc[i] = corr * corr
        else:
            rsq.iloc[i] = 0.0

    regime = pd.Series(0, index=df.index)
    regime[adx >= adx_trending] = 1
    borderline = (adx >= adx_trending * 0.8) & (adx < adx_trending)
    regime[borderline & (rsq >= rsq_trending)] = 1
    return regime


def composite_regime(
    df: pd.DataFrame,
    vol_lookback: int = 96,
    adx_period: int = 14,
) -> pd.DataFrame:
    """Composite regime with vol_filter, trend_filter, and rsi_filter.
    Returns a DataFrame with boolean columns for each filter.
    """
    vol = volatility_regime(df, lookback=vol_lookback)
    trend = trend_regime(df, adx_period=adx_period)
    rsi = _rsi(df["Close"], period=14)

    return pd.DataFrame(
        {
            "vol_low": vol == -1,
            "vol_normal": vol == 0,
            "vol_high": vol == 1,
            "trending": trend == 1,
            "ranging": trend == -1,
            "rsi_oversold": rsi < 30,
            "rsi_overbought": rsi > 70,
        },
        index=df.index,
    )


def regime_allows_trades(
    regimes: pd.DataFrame,
    allow_trending: bool = True,
    allow_ranging: bool = True,
    allow_high_vol: bool = True,
    allow_low_vol: bool = True,
) -> pd.Series:
    mask = pd.Series(True, index=regimes.index)
    if not allow_trending:
        mask = mask & ~regimes["trending"]
    if not allow_ranging:
        mask = mask & ~regimes["ranging"]
    if not allow_high_vol:
        mask = mask & ~regimes["vol_high"]
    if not allow_low_vol:
        mask = mask & ~regimes["vol_low"]
    return mask
