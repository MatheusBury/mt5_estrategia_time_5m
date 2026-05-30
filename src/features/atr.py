from __future__ import annotations

import pandas as pd


def true_range(df: pd.DataFrame) -> pd.Series:
    high = df["High"]
    low = df["Low"]
    close = df["Close"].shift(1)
    tr1 = high - low
    tr2 = (high - close).abs()
    tr3 = (low - close).abs()
    return pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    return true_range(df).rolling(period).mean()


def stop_price(
    entry_price: float,
    direction: int,
    atr_value: float,
    stop_multiple: float = 2.0,
) -> float:
    return entry_price - direction * atr_value * stop_multiple


def take_profit_price(
    entry_price: float,
    direction: int,
    atr_value: float,
    tp_multiple: float = 3.0,
) -> float:
    return entry_price + direction * atr_value * tp_multiple


def trailing_stop(
    current_price: float,
    direction: int,
    atr_value: float,
    trail_multiple: float = 3.0,
    current_stop: float | None = None,
) -> float:
    raw = current_price - direction * atr_value * trail_multiple
    if current_stop is None:
        return raw
    if direction == 1:
        return max(raw, current_stop)
    return min(raw, current_stop)
