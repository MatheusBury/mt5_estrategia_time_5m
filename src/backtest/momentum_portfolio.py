"""Portfolio backtest for cross-sectional momentum strategy with risk controls."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from src.common.types import BacktestResult, CostsConfig, EquityCurvePoint, Trade
from src.execution.costs import slippage_adjusted_price

logger = logging.getLogger(__name__)

# Seeds for reproducibility
N_LONG_DEFAULT = 15
LOOKBACK_DEFAULT = 126
HOLD_DEFAULT = 3
LIQUIDITY_PCT_DEFAULT = 0.20  # exclude bottom 20% by volume
UNIVERSE_SYMBOLS = [
    "PETR4","VALE3","ITUB4","BBDC4","BBAS3","WEGE3","ABEV3",
    "RENT3","SUZB3","RAIL3","BBSE3","EGIE3","CMIG4","ENGI11",
    "BRAP4","CSAN3","MGLU3","HAPV3","FLRY3","LREN3","PRIO3","MRVE3",
    "ELET3","ELET6","CPLE6","SAPR11","SBSP3","TIMS3","VIVT3",
    "UGPA3","EMBR3","RADL3","RDOR3","AZUL4","GOLL4","CVCB3",
    "PCAR3","ALOS3","COGN3","YDUQ3","SEER3","IRBR3","CXSE3",
]


def compute_avg_volume(
    symbols: list[str] | None = None,
    lookback_days: int = 63,
) -> dict[str, float]:
    """Compute average daily tick volume for liquidity filter.
    
    Matches forward test logic exactly.
    """
    from src.data.loader import load_symbol as _ls
    symbols = symbols or UNIVERSE_SYMBOLS
    result: dict[str, float] = {}
    for sym in symbols:
        try:
            d = _ls("avista", sym)
            if d is not None and len(d) > 0:
                daily_vol = d["Tick_volume"].resample("D").sum().dropna()
                if len(daily_vol) > 20:
                    result[sym] = float(daily_vol.tail(lookback_days).mean())
        except Exception:
            continue
    return result


# Sector classification (matches forward test)
SECTOR_MAP: dict[str, str] = {
    "PETR4": "OleoGas", "PRIO3": "OleoGas", "UGPA3": "OleoGas",
    "VALE3": "Mineracao",
    "ITUB4": "Bancos", "BBDC4": "Bancos", "BBAS3": "Bancos",
    "BBSE3": "Seguros", "IRBR3": "Seguros",
    "ELET3": "Energia", "ELET6": "Energia", "CPLE6": "Energia",
    "EGIE3": "Energia", "ENGI11": "Energia", "CMIG4": "Energia",
    "SBSP3": "Utilidades", "SAPR11": "Utilidades",
    "ABEV3": "Alimentos",
    "SUZB3": "PapelCelulose",
    "RAIL3": "Transporte", "RENT3": "Transporte",
    "AZUL4": "Transporte", "GOLL4": "Transporte",
    "MRVE3": "Construcao", "CVCB3": "Turismo",
    "MGLU3": "Varejo", "LREN3": "Varejo",
    "ALOS3": "Varejo", "PCAR3": "Varejo",
    "HAPV3": "Saude", "FLRY3": "Saude",
    "RADL3": "Saude", "RDOR3": "Saude",
    "COGN3": "Educacao", "YDUQ3": "Educacao", "SEER3": "Educacao",
    "TIMS3": "Telecom", "VIVT3": "Telecom",
    "WEGE3": "BensIndustriais",
    "BRAP4": "Holding", "CSAN3": "Holding",
    "CXSE3": "ServicosFinanceiros",
    "EMBR3": "AeroDefesa",
}


def _apply_sector_filter(
    momentum: pd.Series, n_long: int, sector_max: int = 4
) -> list[str]:
    selected: list[str] = []
    sector_count: dict[str, int] = {}
    for sym in momentum.index:
        sector = SECTOR_MAP.get(sym, "Outros")
        if sector_count.get(sector, 0) >= sector_max:
            continue
        selected.append(sym)
        sector_count[sector] = sector_count.get(sector, 0) + 1
        if len(selected) >= n_long:
            break
    return selected


def run_momentum_portfolio(
    daily_prices: pd.DataFrame,
    costs: CostsConfig | None = None,
    initial_capital: float = 100_000.0,
    lookback_days: int = 252,
    n_long: int = 5,
    n_short: int = 5,
    hold_months: int = 6,
    sector_max: int = 4,
    stop_loss_pct: float = 0.25,
    smooth_rebalance: bool = True,
    avg_volume: dict[str, float] | None = None,
    volume_filter_pct: float = 0.0,
) -> BacktestResult:
    if costs is None:
        costs = CostsConfig()

    cash = float(initial_capital)
    trades: list[Trade] = []
    equity_curve: list[EquityCurvePoint] = []

    active_positions: dict[str, dict] = {}

    first_date = daily_prices.index[lookback_days]
    rebalance_dates = daily_prices.loc[first_date:].resample("ME").last().index
    if hold_months > 1:
        rebalance_dates = rebalance_dates[::hold_months]

    for i in range(1, len(daily_prices)):
        current_date = daily_prices.index[i]
        daily_price = daily_prices.iloc[i]

        # --- Stop-loss check ---
        if stop_loss_pct > 0:
            for sym in list(active_positions.keys()):
                pos = active_positions[sym]
                if sym not in daily_price.index:
                    continue
                current_px = float(daily_price[sym])
                peak = pos.get("peak_price", pos["entry_price"])
                if current_px > peak:
                    pos["peak_price"] = current_px
                if peak > 0 and (current_px - peak) / peak < -stop_loss_pct:
                    exit_price = current_px
                    direction = pos["direction"]
                    exit_price_adj = slippage_adjusted_price(
                        exit_price, -direction, costs.slippage_pct
                    )
                    qty_val = abs(pos["quantity"])
                    exit_cost = qty_val * exit_price_adj * costs.total_one_way_pct()
                    gross_pnl = pos["quantity"] * (exit_price_adj - pos["entry_price"])
                    net_pnl = gross_pnl - exit_cost - pos["entry_cost"]
                    cash += qty_val * exit_price_adj - exit_cost

                    trades.append(
                        Trade(
                            symbol=sym,
                            entry_time=pos["entry_time"],
                            exit_time=current_date,
                            entry_price=pos["entry_price"],
                            exit_price=exit_price_adj,
                            quantity=qty_val,
                            direction=direction,
                            gross_pnl=gross_pnl,
                            net_pnl=net_pnl,
                            costs=exit_cost + pos["entry_cost"],
                            bars_held=(current_date - pos["entry_time"]).days,
                            mfe=0.0,
                            mae=0.0,
                            exit_reason="stop_loss",
                        )
                    )
                    del active_positions[sym]

        # --- Rebalance check ---
        is_rebalance = (
            current_date in rebalance_dates
            and current_date >= daily_prices.index[lookback_days]
        )

        if is_rebalance:
            past_data = daily_prices.loc[:current_date]
            momentum_vals = (
                past_data.pct_change(fill_method=None)
                .iloc[-lookback_days:]
                .sum()
                .dropna()
                .sort_values(ascending=False)
            )

            # Liquidity filter (matches forward test logic)
            if avg_volume is not None and volume_filter_pct > 0:
                vol_s = pd.Series(avg_volume)
                threshold = vol_s.quantile(volume_filter_pct)
                liquid = vol_s[vol_s >= threshold].index
                momentum_vals = momentum_vals[momentum_vals.index.isin(liquid)]

            if sector_max > 0:
                target_symbols = _apply_sector_filter(momentum_vals, n_long, sector_max)
            else:
                target_symbols = momentum_vals.index[:n_long].tolist()

            # Exit positions not in target
            for sym in list(active_positions.keys()):
                if sym in target_symbols:
                    continue
                pos = active_positions[sym]
                if sym not in daily_price.index:
                    continue
                direction = pos["direction"]
                exit_price = float(daily_price[sym])
                exit_price_adj = slippage_adjusted_price(
                    exit_price, -direction, costs.slippage_pct
                )
                qty = abs(pos["quantity"])
                exit_cost = qty * exit_price_adj * costs.total_one_way_pct()
                gross_pnl = pos["quantity"] * (exit_price_adj - pos["entry_price"])
                net_pnl = gross_pnl - exit_cost - pos["entry_cost"]
                cash += qty * exit_price_adj - exit_cost

                trades.append(
                    Trade(
                        symbol=sym,
                        entry_time=pos["entry_time"],
                        exit_time=current_date,
                        entry_price=pos["entry_price"],
                        exit_price=exit_price_adj,
                        quantity=qty,
                        direction=direction,
                        gross_pnl=gross_pnl,
                        net_pnl=net_pnl,
                        costs=exit_cost + pos["entry_cost"],
                        bars_held=(current_date - pos["entry_time"]).days,
                        mfe=0.0,
                        mae=0.0,
                        exit_reason="rebalance",
                    )
                )
                del active_positions[sym]

            # Open new positions for vacant slots
            cash_per_target = cash / max(len(target_symbols), 1)
            for sym in target_symbols:
                if sym in active_positions or sym not in daily_price.index:
                    continue
                entry_price = float(daily_price[sym])
                entry_price_adj = slippage_adjusted_price(
                    entry_price, 1, costs.slippage_pct
                )
                qty = cash_per_target / entry_price_adj
                entry_cost = qty * entry_price_adj * costs.total_one_way_pct()
                if qty * entry_price_adj + entry_cost > cash:
                    qty = max(0, (cash - entry_cost) / entry_price_adj)
                if qty > 0:
                    cash -= qty * entry_price_adj + entry_cost
                    active_positions[sym] = {
                        "direction": 1,
                        "quantity": qty,
                        "entry_price": entry_price_adj,
                        "entry_time": current_date,
                        "entry_cost": entry_cost,
                        "peak_price": entry_price_adj,
                    }

        # --- Daily equity ---
        position_value = 0.0
        for sym, pos in active_positions.items():
            if sym in daily_price.index:
                position_value += pos["quantity"] * float(daily_price[sym])
        equity = cash + position_value
        equity_curve.append(
            EquityCurvePoint(
                timestamp=current_date,
                equity=equity,
                cash=cash,
                position_value=position_value,
            )
        )

    # Force close remaining positions
    last_date = daily_prices.index[-1]
    last_prices = daily_prices.iloc[-1]
    for sym, pos in list(active_positions.items()):
        if sym not in last_prices.index:
            continue
        exit_price = float(last_prices[sym])
        direction = pos["direction"]
        exit_price_adj = slippage_adjusted_price(
            exit_price, -direction, costs.slippage_pct
        )
        qty = abs(pos["quantity"])
        exit_cost = qty * exit_price_adj * costs.total_one_way_pct()
        gross_pnl = pos["quantity"] * (exit_price_adj - pos["entry_price"])
        net_pnl = gross_pnl - exit_cost - pos["entry_cost"]
        cash += qty * exit_price_adj - exit_cost
        trades.append(
            Trade(
                symbol=sym,
                entry_time=pos["entry_time"],
                exit_time=last_date,
                entry_price=pos["entry_price"],
                exit_price=exit_price_adj,
                quantity=qty,
                direction=direction,
                gross_pnl=gross_pnl,
                net_pnl=net_pnl,
                costs=exit_cost + pos["entry_cost"],
                bars_held=(last_date - pos["entry_time"]).days,
                mfe=0.0,
                mae=0.0,
                exit_reason="end_of_data",
            )
        )

    if equity_curve:
        equity_curve[-1] = EquityCurvePoint(
            timestamp=last_date, equity=cash, cash=cash, position_value=0.0
        )

    return _compute_portfolio_metrics(
        daily_prices, trades, equity_curve, costs, initial_capital,
        lookback_days, n_long, n_short, hold_months, volume_filter_pct,
    )


def _compute_portfolio_metrics(
    df: pd.DataFrame,
    trades: list[Trade],
    equity_curve: list[EquityCurvePoint],
    costs: CostsConfig,
    initial_capital: float,
    lookback_days: int = 252,
    n_long: int = 5,
    n_short: int = 5,
    hold_months: int = 6,
    volume_filter_pct: float = 0.0,
) -> BacktestResult:
    if not equity_curve:
        return BacktestResult(
            trades=[], equity_curve=[], params={}, symbol="MOMENTUM_PF",
            start=df.index[0], end=df.index[-1],
        )

    eq_df = pd.DataFrame(
        [(e.timestamp, e.equity) for e in equity_curve],
        columns=["timestamp", "equity"],
    ).set_index("timestamp")

    total_return = (eq_df["equity"].iloc[-1] / initial_capital) - 1
    years = (df.index[-1] - df.index[0]).total_seconds() / (365.25 * 86400)
    annualized_return = (1 + total_return) ** (1 / years) - 1 if years > 0 else 0.0
    daily_ret = eq_df["equity"].pct_change(fill_method=None).dropna()
    annualized_vol = daily_ret.std() * np.sqrt(252) if len(daily_ret) > 1 else 0.0
    sharpe = annualized_return / annualized_vol if annualized_vol > 0 else 0.0

    neg_returns = daily_ret[daily_ret < 0]
    downside_std = neg_returns.std() * np.sqrt(252) if len(neg_returns) > 1 else 0.0
    sortino = annualized_return / downside_std if downside_std > 0 else 0.0

    peak = eq_df["equity"].cummax()
    drawdown = (eq_df["equity"] - peak) / peak
    max_dd = drawdown.min()

    dd_duration = 0
    in_dd = False
    current_dd_len = 0
    for dd in drawdown:
        if dd < 0:
            in_dd = True
            current_dd_len += 1
        else:
            if in_dd:
                dd_duration = max(dd_duration, current_dd_len)
                in_dd = False
                current_dd_len = 0
    if in_dd:
        dd_duration = max(dd_duration, current_dd_len)

    num_trades = len(trades)
    total_costs = sum(t.costs for t in trades)
    wins = [t.net_pnl for t in trades if t.net_pnl > 0]
    losses = [t.net_pnl for t in trades if t.net_pnl <= 0]
    win_rate = len(wins) / num_trades if num_trades > 0 else 0.0
    avg_win = np.mean(wins) if wins else 0.0
    avg_loss = abs(np.mean(losses)) if losses else 0.0
    profit_factor = sum(wins) / abs(sum(losses)) if losses and abs(sum(losses)) > 0 else 0.0
    avg_bars_held = np.mean([t.bars_held for t in trades]) if trades else 0.0
    turnover = num_trades / len(df) if len(df) > 0 else 0.0
    avg_exposure = np.mean([e.position_value for e in equity_curve])

    return BacktestResult(
        trades=trades,
        equity_curve=equity_curve,
        params={"lookback_days": lookback_days, "n_long": n_long,
                "n_short": n_short, "hold_months": hold_months,
                "volume_filter_pct": volume_filter_pct},
        symbol="MOMENTUM_PF",
        start=df.index[0],
        end=df.index[-1],
        total_return=total_return,
        annualized_return=annualized_return,
        annualized_volatility=annualized_vol,
        sharpe=sharpe,
        sortino=sortino,
        max_drawdown=max_dd,
        max_drawdown_duration=dd_duration,
        turnover=turnover,
        avg_exposure=avg_exposure,
        total_costs=total_costs,
        num_trades=num_trades,
        win_rate=win_rate,
        avg_win=avg_win,
        avg_loss=avg_loss,
        profit_factor=profit_factor,
        avg_bars_held=avg_bars_held,
    )
