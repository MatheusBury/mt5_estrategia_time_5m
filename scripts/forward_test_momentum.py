"""Forward test (paper trading) for cross-sectional momentum strategy.

Usage:
    .venv\Scripts\python scripts\forward_test_momentum.py

Runs daily. Reads M5 data, computes momentum rankings, generates trade signals.
Features: sector concentration limit, trailing stop-loss, liquidity filter.

State is persisted in artifacts/forward_test_state.json.
Schedule: run once per trading day after market close.
"""
from __future__ import annotations

import json
import logging
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.common.types import CostsConfig
from src.data.loader import load_symbol
from src.backtest.momentum_portfolio import (
    UNIVERSE_SYMBOLS,
    SECTOR_MAP,
    compute_avg_volume,
    N_LONG_DEFAULT as N_LONG,
    LOOKBACK_DEFAULT as LOOKBACK_DAYS,
    LIQUIDITY_PCT_DEFAULT as LIQUIDITY_PCT,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# --- Config ---
SECTOR_MAX = 4
STOP_LOSS_PCT = 0.25
REBALANCE_MONTHS = {2, 5, 8, 11}  # Feb, May, Aug, Nov (matches backtest start offset)
INITIAL_CAPITAL = 100_000.0
STATE_FILE = Path(__file__).resolve().parent.parent / "artifacts" / "forward_test_state.json"
TRADE_LOG_FILE = Path(__file__).resolve().parent.parent / "artifacts" / "forward_test_trades.csv"
EQUITY_LOG_FILE = Path(__file__).resolve().parent.parent / "artifacts" / "forward_test_equity.csv"


# --- State ---
@dataclass
class OpenPosition:
    symbol: str
    entry_date: str
    entry_price: float
    quantity: float
    peak_price: float = 0.0    # for trailing stop


@dataclass
class ForwardState:
    last_rebalance_date: str = ""
    cash: float = INITIAL_CAPITAL
    positions: dict[str, OpenPosition] = field(default_factory=dict)
    trades: list[dict] = field(default_factory=list)
    equity_history: list[dict] = field(default_factory=list)


def load_state() -> ForwardState:
    if STATE_FILE.exists():
        with open(STATE_FILE) as f:
            data = json.load(f)
        pos = {k: OpenPosition(**v) for k, v in data.get("positions", {}).items()}
        state = ForwardState(
            last_rebalance_date=data.get("last_rebalance_date", ""),
            cash=data.get("cash", INITIAL_CAPITAL),
            positions=pos,
            trades=data.get("trades", []),
            equity_history=data.get("equity_history", []),
        )
        logger.info(f"State loaded: {len(state.positions)} positions, {state.cash:.2f} cash")
        return state
    logger.info("No existing state found. Starting fresh.")
    return ForwardState()


def save_state(state: ForwardState) -> None:
    data = {
        "last_rebalance_date": state.last_rebalance_date,
        "cash": state.cash,
        "positions": {k: asdict(v) for k, v in state.positions.items()},
        "trades": state.trades,
        "equity_history": state.equity_history,
    }
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump(data, f, indent=2, default=str)
    logger.info(f"State saved: {len(state.positions)} positions, {state.cash:.2f} cash")


# --- Data loading ---
def load_daily_prices(max_date: datetime | None = None) -> pd.DataFrame:
    data = {}
    for sym in UNIVERSE_SYMBOLS:
        try:
            d = load_symbol("avista", sym)
            if d is not None and len(d) > 0:
                data[sym] = d["Close"]
        except Exception:
            continue
    prices = pd.DataFrame(data).resample("D").last()
    prices.index = prices.index.tz_localize(None)
    max_count = prices.count().max()
    prices = prices.dropna(thresh=max_count * 0.7, axis=1)
    prices = prices.dropna(thresh=len(prices.columns) * 0.7)
    if max_date:
        prices = prices[prices.index <= max_date]
    logger.info(f"Loaded {prices.shape[1]} stocks x {len(prices)} days")
    return prices


# --- Signal generation ---
def compute_momentum_ranking(
    prices: pd.DataFrame,
    date: datetime,
    volume_ranks: dict[str, float] | None = None,
) -> list[str]:
    past = prices.loc[:date].iloc[-LOOKBACK_DAYS - 1:]
    if len(past) < LOOKBACK_DAYS // 2:
        logger.warning(f"Not enough data for momentum at {date.date()}")
        return []

    momentum = past.pct_change(fill_method=None).sum().dropna()

    # Liquidity filter
    if volume_ranks:
        vol_series = pd.Series(volume_ranks)
        threshold = vol_series.quantile(LIQUIDITY_PCT)
        liquid = vol_series[vol_series >= threshold].index
        momentum = momentum[momentum.index.isin(liquid)]

    # Sort by momentum descending
    momentum = momentum.sort_values(ascending=False)

    # Sector concentration filter: keep top per sector up to SECTOR_MAX
    selected: list[str] = []
    sector_count: dict[str, int] = {}
    for sym in momentum.index:
        sector = SECTOR_MAP.get(sym, "Outros")
        if sector_count.get(sector, 0) >= SECTOR_MAX:
            continue
        selected.append(sym)
        sector_count[sector] = sector_count.get(sector, 0) + 1
        if len(selected) >= N_LONG:
            break

    logger.info(f"Target: {len(selected)} stocks across {len(sector_count)} sectors {sector_count}")
    return selected


def is_rebalance_month(today: datetime, last_rebalance_date: str) -> bool:
    if today.month not in REBALANCE_MONTHS:
        return False
    if last_rebalance_date:
        last = datetime.strptime(last_rebalance_date, "%Y-%m-%d")
        if today.year == last.year and today.month == last.month:
            return False
    return True


# --- Risk: trailing stop-loss ---
def check_stop_losses(
    state: ForwardState, prices: pd.Series, today: datetime
) -> ForwardState:
    today_str = today.strftime("%Y-%m-%d")
    for sym in list(state.positions.keys()):
        pos = state.positions[sym]
        if sym not in prices.index or pd.isna(prices[sym]):
            continue
        current_price = float(prices[sym])

        # Update peak
        if current_price > pos.peak_price:
            pos.peak_price = current_price

        # Check trailing stop
        if pos.peak_price > 0:
            drawdown = (current_price - pos.peak_price) / pos.peak_price
            if drawdown < -STOP_LOSS_PCT:
                exit_price = current_price
                exit_cost = pos.quantity * exit_price * CostsConfig().total_one_way_pct()
                gross_pnl = pos.quantity * (exit_price - pos.entry_price)
                net_pnl = gross_pnl - exit_cost
                state.cash += pos.quantity * exit_price - exit_cost

                state.trades.append({
                    "symbol": sym,
                    "entry_date": pos.entry_date,
                    "exit_date": today_str,
                    "entry_price": pos.entry_price,
                    "exit_price": exit_price,
                    "quantity": pos.quantity,
                    "gross_pnl": round(gross_pnl, 2),
                    "net_pnl": round(net_pnl, 2),
                    "exit_reason": "stop_loss",
                })
                logger.info(f"STOP {sym}: peak={pos.peak_price:.2f} exit={exit_price:.2f} dd={drawdown*100:.1f}%")
                del state.positions[sym]

    return state


# --- Execution simulation ---
def simulate_trades(
    state: ForwardState,
    target_symbols: list[str],
    prices: pd.Series,
    today: datetime,
    costs: CostsConfig,
) -> ForwardState:
    today_str = today.strftime("%Y-%m-%d")
    price_series = prices

    # Close positions not in target
    for sym in list(state.positions.keys()):
        if sym in target_symbols:
            continue
        pos = state.positions[sym]
        if sym not in price_series.index or pd.isna(price_series[sym]):
            logger.warning(f"Cannot close {sym}: no price data")
            continue
        exit_price = float(price_series[sym])
        exit_cost = pos.quantity * exit_price * costs.total_one_way_pct()
        gross_pnl = pos.quantity * (exit_price - pos.entry_price)
        net_pnl = gross_pnl - exit_cost
        state.cash += pos.quantity * exit_price - exit_cost

        state.trades.append({
            "symbol": sym,
            "entry_date": pos.entry_date,
            "exit_date": today_str,
            "entry_price": pos.entry_price,
            "exit_price": exit_price,
            "quantity": pos.quantity,
            "gross_pnl": round(gross_pnl, 2),
            "net_pnl": round(net_pnl, 2),
            "exit_reason": "rebalance",
        })
        logger.info(f"CLOSE {sym}: entry={pos.entry_price:.2f} exit={exit_price:.2f} net={net_pnl:.2f}")
        del state.positions[sym]

    # Redistribute cash freed by closures into remaining targets
    cash_per_target = state.cash / max(len(target_symbols), 1)

    # Open new positions
    for sym in target_symbols:
        if sym in state.positions:
            continue
        if sym not in price_series.index or pd.isna(price_series[sym]):
            logger.warning(f"Cannot open {sym}: no price data")
            continue
        entry_price = float(price_series[sym])
        qty = cash_per_target / entry_price
        if qty < 1:
            continue
        entry_cost = qty * entry_price * costs.total_one_way_pct()
        if qty * entry_price + entry_cost > state.cash:
            qty = max(0, (state.cash - entry_cost) / entry_price)
        if qty <= 0:
            continue
        state.cash -= qty * entry_price + entry_cost
        state.positions[sym] = OpenPosition(
            symbol=sym,
            entry_date=today_str,
            entry_price=entry_price,
            quantity=qty,
            peak_price=entry_price,
        )
        logger.info(f"OPEN  {sym}: price={entry_price:.2f} qty={qty:.0f}")

    state.last_rebalance_date = today_str
    return state


# --- Equity tracking ---
def compute_equity(state: ForwardState, prices: pd.Series, today: datetime) -> float:
    position_value = 0.0
    for sym, pos in state.positions.items():
        if sym in prices.index and pd.notna(prices[sym]):
            position_value += pos.quantity * float(prices[sym])
    total = state.cash + position_value
    state.equity_history.append({
        "date": today.strftime("%Y-%m-%d"),
        "equity": round(total, 2),
        "cash": round(state.cash, 2),
        "position_value": round(position_value, 2),
    })
    return total


# --- Reports ---
def print_report(state: ForwardState, prices: pd.Series, today: datetime) -> None:
    equity = compute_equity(state, prices, today)
    print("\n" + "=" * 60)
    print(f"  FORWARD TEST REPORT — {today.strftime('%Y-%m-%d')}")
    print("=" * 60)
    print(f"  Equity:          R$ {equity:>10.2f}")
    print(f"  Cash:            R$ {state.cash:>10.2f}")
    print(f"  Positions:       {len(state.positions):>10}")
    print(f"  Total trades:    {len(state.trades):>10}")
    if state.positions:
        print("\n  Open Positions:")
        sectors_used: dict[str, int] = {}
        for sym, pos in sorted(state.positions.items()):
            sec = SECTOR_MAP.get(sym, "?")
            sectors_used[sec] = sectors_used.get(sec, 0) + 1
            if sym in prices.index and pd.notna(prices[sym]):
                current_px = float(prices[sym])
                ret = (current_px / pos.entry_price - 1) * 100
                peak_dd = (current_px / pos.peak_price - 1) * 100 if pos.peak_price > 0 else 0.0
                print(f"    {sym:6s} [{sec:15s}]: entry={pos.entry_price:>7.2f} "
                      f"cur={current_px:>7.2f} ret={ret:>6.2f}% dd_peak={peak_dd:>5.1f}%")
        print(f"  Sectors: {sectors_used}")
    closed = [t for t in state.trades if t.get("exit_date")]
    if closed:
        wins = [t for t in closed if t.get("net_pnl", 0) > 0]
        losses = [t for t in closed if t.get("net_pnl", 0) <= 0]
        total_pnl = sum(t["net_pnl"] for t in closed)
        stops = sum(1 for t in closed if t.get("exit_reason") == "stop_loss")
        print(f"\n  Closed Trades:   {len(closed)} total, {len(wins)} wins, {len(losses)} losses")
        print(f"  Stop-losses:     {stops}")
        print(f"  Total P&L:       R$ {total_pnl:>10.2f}")
        if wins:
            print(f"  Win Rate:        {len(wins)/len(closed)*100:>9.1f}%")
    print("=" * 60 + "\n")


def export_logs(state: ForwardState) -> None:
    if state.trades:
        df = pd.DataFrame(state.trades)
        df.to_csv(TRADE_LOG_FILE, index=False)
        logger.info(f"Trades exported: {TRADE_LOG_FILE}")
    if state.equity_history:
        df = pd.DataFrame(state.equity_history)
        df.to_csv(EQUITY_LOG_FILE, index=False)
        logger.info(f"Equity exported: {EQUITY_LOG_FILE}")


# --- Main ---
def main() -> None:
    costs = CostsConfig(
        corretagem_pct=0.0002,
        spread_pct=0.0001,
        slippage_pct=0.0001,
        emolumentos_pct=0.0001,
    )

    today = datetime.now()
    ref_date = today - timedelta(days=1)
    while ref_date.weekday() >= 5:
        ref_date -= timedelta(days=1)
    ref_date = ref_date.replace(hour=0, minute=0, second=0, microsecond=0)

    logger.info(f"Forward test run for {ref_date.date()}")
    state = load_state()
    prices = load_daily_prices(max_date=ref_date)
    if prices.empty:
        logger.error("No price data available")
        return

    latest_prices = prices.iloc[-1] if not prices.empty else pd.Series(dtype=float)

    # Check trailing stop-losses first (daily)
    state = check_stop_losses(state, latest_prices, ref_date)

    # Check if rebalance is due
    if is_rebalance_month(ref_date, state.last_rebalance_date):
        logger.info(f"Rebalance month detected: {ref_date.month}")
        # Compute volume ranks for liquidity filter (matches backtest)
        avg_vol = compute_avg_volume(UNIVERSE_SYMBOLS)
        target = compute_momentum_ranking(prices, ref_date, volume_ranks=avg_vol)
        if target:
            logger.info(f"Target portfolio ({len(target)} stocks): {', '.join(target[:5])}...")
            state = simulate_trades(state, target, latest_prices, ref_date, costs)
        else:
            logger.warning("No valid target portfolio computed")
    else:
        logger.info("No rebalance due. Tracking existing positions.")

    # Daily equity tracking
    compute_equity(state, latest_prices, ref_date)
    save_state(state)
    export_logs(state)
    print_report(state, latest_prices, ref_date)


if __name__ == "__main__":
    main()
