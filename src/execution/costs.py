from src.common.types import CostsConfig


def compute_entry_cost(price: float, quantity: float, config: CostsConfig) -> float:
    return abs(price * quantity) * config.total_one_way_pct()


def compute_exit_cost(price: float, quantity: float, config: CostsConfig) -> float:
    return abs(price * quantity) * config.total_one_way_pct()


def compute_round_trip(price: float, quantity: float, config: CostsConfig) -> float:
    return abs(price * quantity) * config.total_round_trip_pct()


def cost_per_contract_or_share(price: float, config: CostsConfig) -> float:
    return price * config.total_round_trip_pct()


def slippage_adjusted_price(price: float, direction: int, slippage_pct: float) -> float:
    return price * (1 + direction * slippage_pct)
