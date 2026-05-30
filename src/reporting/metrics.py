from __future__ import annotations

import numpy as np
import pandas as pd

from src.common.types import BacktestResult


def summary(result: BacktestResult) -> dict:
    return {
        "symbol": result.symbol,
        "period": f"{result.start.date()} a {result.end.date()}",
        "total_return_pct": round(result.total_return * 100, 2),
        "annualized_return_pct": round(result.annualized_return * 100, 2),
        "annualized_vol_pct": round(result.annualized_volatility * 100, 2),
        "sharpe": round(result.sharpe, 3),
        "sortino": round(result.sortino, 3),
        "max_drawdown_pct": round(result.max_drawdown * 100, 2),
        "max_drawdown_duration_bars": result.max_drawdown_duration,
        "num_trades": result.num_trades,
        "win_rate_pct": round(result.win_rate * 100, 1),
        "avg_win": round(result.avg_win, 2),
        "avg_loss": round(result.avg_loss, 2),
        "profit_factor": round(result.profit_factor, 3),
        "total_costs": round(result.total_costs, 2),
        "avg_bars_held": round(result.avg_bars_held, 1),
        "turnover": round(result.turnover, 4),
        "avg_exposure": round(result.avg_exposure, 2),
    }


def print_summary(result: BacktestResult) -> None:
    s = summary(result)
    print("=" * 55)
    print(f"  Backtest: {s['symbol']}  |  {s['period']}")
    print("=" * 55)
    print(f"  Retorno Total:          {s['total_return_pct']:>8.2f}%")
    print(f"  Retorno Anualizado:     {s['annualized_return_pct']:>8.2f}%")
    print(f"  Volatilidade Anual:     {s['annualized_vol_pct']:>8.2f}%")
    print(f"  Sharpe:                 {s['sharpe']:>8.3f}")
    print(f"  Sortino:                {s['sortino']:>8.3f}")
    print(f"  Max Drawdown:           {s['max_drawdown_pct']:>8.2f}%")
    print(f"  Dias em Drawdown:       {s['max_drawdown_duration_bars']:>8}")
    print(f"  Trades:                 {s['num_trades']:>8}")
    print(f"  Win Rate:               {s['win_rate_pct']:>8.1f}%")
    print(f"  Avg Win / Avg Loss:     {s['avg_win']:>8.2f} / {s['avg_loss']:>8.2f}")
    print(f"  Profit Factor:          {s['profit_factor']:>8.3f}")
    print(f"  Custos Totais:          R$ {s['total_costs']:>8.2f}")
    print(f"  Avg Bars Held:          {s['avg_bars_held']:>8.1f}")
    print(f"  Turnover:               {s['turnover']:>8.4f}")
    print("=" * 55)


def trade_distribution(result: BacktestResult) -> dict:
    net_pnls = [t.net_pnl for t in result.trades]
    gross_pnls = [t.gross_pnl for t in result.trades]
    if not net_pnls:
        return {}

    sorted_pnls = sorted(net_pnls, reverse=True)
    top5_pct = sum(sorted_pnls[:5]) / sum(net_pnls) * 100 if sum(net_pnls) != 0 else 0
    top10_pct = sum(sorted_pnls[:10]) / sum(net_pnls) * 100 if sum(net_pnls) != 0 else 0

    return {
        "total_net_pnl": round(sum(net_pnls), 2),
        "total_gross_pnl": round(sum(gross_pnls), 2),
        "avg_net_pnl": round(np.mean(net_pnls), 2),
        "median_net_pnl": round(np.median(net_pnls), 2),
        "std_net_pnl": round(np.std(net_pnls), 2),
        "max_win": round(max(net_pnls), 2),
        "max_loss": round(min(net_pnls), 2),
        "top5_trades_pct": round(top5_pct, 1),
        "top10_trades_pct": round(top10_pct, 1),
        "worst_streak": _max_consecutive_losses(net_pnls),
    }


def _max_consecutive_losses(pnls: list[float]) -> int:
    streak = 0
    max_streak = 0
    for p in pnls:
        if p <= 0:
            streak += 1
            max_streak = max(max_streak, streak)
        else:
            streak = 0
    return max_streak


def mfe_mae_analysis(result: BacktestResult) -> dict:
    mfes = [t.mfe for t in result.trades if t.mfe > 0]
    maes = [t.mae for t in result.trades if t.mae > 0]
    return {
        "avg_mfe": round(np.mean(mfes), 2) if mfes else 0,
        "avg_mae": round(np.mean(maes), 2) if maes else 0,
        "max_mfe": round(max(mfes), 2) if mfes else 0,
        "max_mae": round(max(maes), 2) if maes else 0,
    }


def monthly_returns(result: BacktestResult) -> pd.DataFrame:
    eq = pd.DataFrame(
        [(e.timestamp, e.equity) for e in result.equity_curve],
        columns=["timestamp", "equity"],
    ).set_index("timestamp")
    monthly = eq["equity"].resample("ME").last().pct_change().dropna()
    return monthly.to_frame("monthly_return")


def worst_monthly_loss(result: BacktestResult) -> float:
    mr = monthly_returns(result)
    return mr["monthly_return"].min() if not mr.empty else 0.0
