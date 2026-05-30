import pytest
from src.execution.costs import (
    compute_entry_cost,
    compute_exit_cost,
    compute_round_trip,
    slippage_adjusted_price,
)
from src.common.types import CostsConfig


def test_default_costs_config():
    c = CostsConfig()
    assert c.corretagem_pct == 0.00005
    assert c.total_one_way_pct() > 0
    assert c.total_round_trip_pct() == 2 * c.total_one_way_pct()


def test_compute_entry_cost():
    c = CostsConfig()
    cost = compute_entry_cost(100.0, 10, c)
    expected = 100.0 * 10 * c.total_one_way_pct()
    assert cost == pytest.approx(expected)


def test_compute_exit_cost():
    c = CostsConfig()
    cost = compute_exit_cost(100.0, 10, c)
    expected = 100.0 * 10 * c.total_one_way_pct()
    assert cost == pytest.approx(expected)


def test_compute_round_trip():
    c = CostsConfig()
    cost = compute_round_trip(100.0, 10, c)
    expected = 100.0 * 10 * c.total_round_trip_pct()
    assert cost == pytest.approx(expected)


def test_slippage_adjusted_price_buy():
    adjusted = slippage_adjusted_price(100.0, 1, 0.0003)
    assert adjusted == pytest.approx(100.0 * 1.0003)


def test_slippage_adjusted_price_sell():
    adjusted = slippage_adjusted_price(100.0, -1, 0.0003)
    assert adjusted == pytest.approx(100.0 * 0.9997)


def test_custom_costs():
    c = CostsConfig(
        corretagem_pct=0.0001,
        spread_pct=0.0005,
        slippage_pct=0.001,
        emolumentos_pct=0.0001,
    )
    assert c.total_one_way_pct() == pytest.approx(0.0017)
    assert c.total_round_trip_pct() == pytest.approx(0.0034)
