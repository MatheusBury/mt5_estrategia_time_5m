from src.reporting.metrics import (
    summary,
    trade_distribution,
    mfe_mae_analysis,
    _max_consecutive_losses,
)
from src.common.types import BacktestResult, Trade, EquityCurvePoint
from datetime import datetime


def _make_result(num_trades=10):
    trades = []
    for i in range(num_trades):
        trades.append(
            Trade(
                symbol="TEST",
                entry_time=datetime(2024, 1, 1),
                exit_time=datetime(2024, 1, 2),
                entry_price=100.0,
                exit_price=100.0 + (1 if i % 2 == 0 else -1),
                quantity=10,
                direction=1 if i % 2 == 0 else -1,
                gross_pnl=10 if i % 2 == 0 else -10,
                net_pnl=9.5 if i % 2 == 0 else -10.5,
                costs=0.5,
                bars_held=10,
                mfe=5.0,
                mae=2.0,
                exit_reason="signal",
            )
        )
    curve = [
        EquityCurvePoint(
            timestamp=t.exit_time,
            equity=100000 + t.net_pnl,
            cash=50000,
            position_value=50000 + t.net_pnl,
            drawdown=0.0,
        )
        for t in trades
    ]
    return BacktestResult(
        trades=trades,
        equity_curve=curve,
        params={},
        symbol="TEST",
        start=trades[0].entry_time,
        end=trades[-1].exit_time,
        num_trades=num_trades,
        total_return=0.1,
        sharpe=1.5,
        sortino=2.0,
        max_drawdown=-0.05,
    )


def test_summary_keys():
    r = _make_result()
    s = summary(r)
    assert "sharpe" in s
    assert "sortino" in s
    assert "total_return_pct" in s
    assert "win_rate_pct" in s
    assert "num_trades" in s


def test_summary_values():
    r = _make_result(20)
    s = summary(r)
    assert s["num_trades"] == 20
    assert s["max_drawdown_pct"] == -5.0


def test_trade_distribution():
    r = _make_result(50)
    d = trade_distribution(r)
    assert "total_net_pnl" in d
    assert "max_win" in d
    assert "max_loss" in d
    assert "top5_trades_pct" in d


def test_mfe_mae():
    r = _make_result(10)
    m = mfe_mae_analysis(r)
    assert "avg_mfe" in m
    assert "avg_mae" in m


def test_max_consecutive_losses():
    assert _max_consecutive_losses([1, -1, -2, 3, -1]) == 2
    assert _max_consecutive_losses([1, 2, 3]) == 0
    assert _max_consecutive_losses([-1, -1, -1]) == 3
    assert _max_consecutive_losses([]) == 0


def test_empty_result():
    r = BacktestResult(
        trades=[],
        equity_curve=[],
        params={},
        symbol="TEST",
        start=datetime(2024, 1, 1),
        end=datetime(2024, 1, 2),
    )
    s = summary(r)
    assert s["sharpe"] == 0.0
    assert s["num_trades"] == 0
