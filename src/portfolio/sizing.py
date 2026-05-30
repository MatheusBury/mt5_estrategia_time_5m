from __future__ import annotations


def fixed_fraction(capital: float, price: float, fraction: float = 0.2) -> float:
    return (capital * fraction) / price


def fixed_quantity(quantity: float, price: float) -> float:
    return quantity


def kelly_criterion(win_rate: float, avg_win: float, avg_loss: float) -> float:
    if avg_loss == 0:
        return 0.0
    r = avg_win / avg_loss
    return (win_rate * r - (1 - win_rate)) / r


def risk_parity(
    volatilities: dict[str, float], target_vol: float = 0.15
) -> dict[str, float]:
    total_inv_vol = sum(1 / v for v in volatilities.values() if v > 0)
    if total_inv_vol == 0:
        return {k: 0.0 for k in volatilities}
    raw_weights = {k: (1 / v) / total_inv_vol for k, v in volatilities.items() if v > 0}
    raw_vol = sum(w * volatilities[s] for s, w in raw_weights.items())
    if raw_vol == 0:
        return raw_weights
    scale = target_vol / raw_vol
    return {k: w * scale for k, w in raw_weights.items()}
