import pytest
from src.portfolio.sizing import fixed_fraction, kelly_criterion, risk_parity


def test_fixed_fraction():
    qty = fixed_fraction(10000, 50, fraction=0.2)
    assert qty == pytest.approx(40.0)


def test_kelly_criterion():
    k = kelly_criterion(win_rate=0.6, avg_win=100, avg_loss=50)
    expected = (0.6 * 2 - 0.4) / 2
    assert k == pytest.approx(expected)


def test_kelly_zero_loss():
    k = kelly_criterion(win_rate=0.5, avg_win=100, avg_loss=0)
    assert k == 0.0


def test_risk_parity():
    vols = {"A": 0.2, "B": 0.3, "C": 0.4}
    weights = risk_parity(vols, target_vol=0.15)
    portfolio_vol = sum(w * vols[s] for s, w in weights.items())
    assert portfolio_vol == pytest.approx(0.15, rel=0.01)
    for w in weights.values():
        assert w > 0
