"""Cross-sectional momentum signal (Jegadeesh & Titman 1993)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import pandas as pd


@dataclass
class MomentumSignal:
    rank_date: datetime
    long_symbols: list[str]
    short_symbols: list[str]
    n_long: int
    n_short: int
    lookback_days: int = 252
    hold_months: int = 6


def compute_momentum_returns(
    daily_prices: pd.DataFrame,
    lookback_days: int = 252,
) -> pd.Series:
    """Compute 12-month momentum returns for each stock.

    Args:
        daily_prices: DataFrame with daily close prices, columns = symbols.
        lookback_days: Number of trading days for lookback (default 252 = 12 months).

    Returns:
        Series with last symbol's momentum return.
    """
    rets = daily_prices.pct_change(fill_method=None)
    return rets.iloc[-lookback_days:].sum()


def rank_momentum(
    momentum_returns: pd.Series,
    n_long: int = 5,
    n_short: int = 5,
) -> MomentumSignal:
    """Rank stocks by momentum and identify top/bottom N.

    Args:
        momentum_returns: Series of momentum returns indexed by symbol.
        n_long: Number of top stocks to go long.
        n_short: Number of bottom stocks to go short.

    Returns:
        MomentumSignal with ranked symbols.
    """
    valid = momentum_returns.dropna().sort_values()
    n_long = min(n_long, len(valid))
    n_short = min(n_short, len(valid))

    long_symbols = valid.index[-n_long:].tolist()
    short_symbols = valid.index[:n_short].tolist()

    return MomentumSignal(
        rank_date=pd.Timestamp.now(),
        long_symbols=long_symbols,
        short_symbols=short_symbols,
        n_long=n_long,
        n_short=n_short,
    )


def generate_rebalance_signals(
    daily_prices: pd.DataFrame,
    rebalance_freq: str = "ME",
    lookback_days: int = 252,
    n_long: int = 5,
    n_short: int = 5,
    min_history_days: int = 365,
) -> list[MomentumSignal]:
    """Generate monthly rebalance signals for momentum strategy.

    On each rebalance date, ranks all stocks by trailing 12-month return
    and selects top/bottom N for long/short.

    Args:
        daily_prices: DataFrame with daily close prices, columns=symbols.
        rebalance_freq: Pandas resample frequency ('ME' = month end).
        lookback_days: Momentum lookback period.
        n_long: Number of top stocks to long.
        n_short: Number of bottom stocks to short.
        min_history_days: Minimum days of history required.

    Returns:
        List of MomentumSignal, one per rebalance date.
    """
    signals: list[MomentumSignal] = []
    rebalance_dates = daily_prices.resample(rebalance_freq).last().index

    for rdate in rebalance_dates:
        past_data = daily_prices.loc[:rdate]
        if len(past_data) < min_history_days:
            continue

        rets = past_data.pct_change(fill_method=None)
        momentum = rets.iloc[-lookback_days:].sum().dropna()
        ranked = momentum.sort_values()

        n_long_actual = min(n_long, len(ranked))
        n_short_actual = min(n_short, len(ranked))

        signals.append(
            MomentumSignal(
                rank_date=rdate.to_pydatetime(),
                long_symbols=ranked.index[-n_long_actual:].tolist(),
                short_symbols=ranked.index[:n_short_actual].tolist(),
                n_long=n_long_actual,
                n_short=n_short_actual,
                lookback_days=lookback_days,
                hold_months=6,
            )
        )

    return signals
