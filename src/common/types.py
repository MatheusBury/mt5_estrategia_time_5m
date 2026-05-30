from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Trade:
    symbol: str
    entry_time: datetime
    exit_time: datetime
    entry_price: float
    exit_price: float
    quantity: float
    direction: int  # 1 long, -1 short
    gross_pnl: float
    net_pnl: float
    costs: float
    bars_held: int
    mfe: float
    mae: float
    exit_reason: str


@dataclass
class EquityCurvePoint:
    timestamp: datetime
    equity: float
    cash: float
    position_value: float
    drawdown: float = 0.0


@dataclass
class BacktestResult:
    trades: list[Trade]
    equity_curve: list[EquityCurvePoint]
    params: dict
    symbol: str
    start: datetime
    end: datetime
    total_return: float = 0.0
    annualized_return: float = 0.0
    annualized_volatility: float = 0.0
    sharpe: float = 0.0
    sortino: float = 0.0
    max_drawdown: float = 0.0
    max_drawdown_duration: int = 0
    turnover: float = 0.0
    avg_exposure: float = 0.0
    total_costs: float = 0.0
    num_trades: int = 0
    win_rate: float = 0.0
    avg_win: float = 0.0
    avg_loss: float = 0.0
    profit_factor: float = 0.0
    avg_bars_held: float = 0.0


@dataclass
class CostsConfig:
    corretagem_pct: float = 0.00005
    spread_pct: float = 0.0002
    slippage_pct: float = 0.0003
    emolumentos_pct: float = 0.00005
    custody_fee_pct: float = 0.0000

    def total_one_way_pct(self) -> float:
        return (
            self.corretagem_pct
            + self.spread_pct
            + self.slippage_pct
            + self.emolumentos_pct
        )

    def total_round_trip_pct(self) -> float:
        return self.total_one_way_pct() * 2


M5_COLUMNS = {"Open", "High", "Low", "Close", "Tick_volume"}
DATA_SOURCE = r"C:\Users\mathe\Documents\GitHub\mt5\dataset\export_mt5"
