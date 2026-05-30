"""Deep validation pipeline for momentum strategy."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from src.backtest.momentum_portfolio import (
    compute_avg_volume,
    run_momentum_portfolio,
    LIQUIDITY_PCT_DEFAULT,
    UNIVERSE_SYMBOLS,
)
from src.common.types import CostsConfig
from src.data.loader import load_symbol
from src.validation.reality_check import deflated_sharpe_ratio

logging.basicConfig(level=logging.WARNING)

costs = CostsConfig(
    corretagem_pct=0.0002,
    spread_pct=0.0001,
    slippage_pct=0.0001,
    emolumentos_pct=0.0001,
)

liquid = [
    "PETR4", "VALE3", "ITUB4", "BBDC4", "BBAS3", "WEGE3", "ABEV3",
    "RENT3", "SUZB3", "RAIL3", "BBSE3", "EGIE3", "CMIG4", "ENGI11",
    "BRAP4", "CSAN3", "MGLU3", "HAPV3", "FLRY3", "LREN3", "PRIO3", "MRVE3",
]
extra = [
    "ELET3", "ELET6", "CPLE6", "SAPR11", "SBSP3", "TIMS3", "VIVT3",
    "UGPA3", "EMBR3", "RADL3", "RDOR3", "AZUL4", "GOLL4", "CVCB3",
    "PCAR3", "ALOS3", "COGN3", "YDUQ3", "SEER3", "IRBR3", "CXSE3",
]
all_symbols = liquid + extra

data = {}
for sym in all_symbols:
    try:
        d = load_symbol("avista", sym)
        data[sym] = d["Close"]
    except Exception:
        pass

prices = pd.DataFrame(data).resample("D").last()
max_count = prices.count().max()
prices = prices.dropna(thresh=max_count * 0.7, axis=1)
prices = prices.dropna(thresh=len(prices.columns) * 0.7)
print(f"Universe: {prices.shape[1]} stocks x {len(prices)} days")

# Compute average volume for liquidity filter
print("Computing average volume...")
avg_vol = compute_avg_volume(UNIVERSE_SYMBOLS)
liquid_count = int(len(avg_vol) * (1 - LIQUIDITY_PCT_DEFAULT))
print(f"  Volume data: {len(avg_vol)} stocks, keeping ~{liquid_count} most liquid")
VOL_FILTER = LIQUIDITY_PCT_DEFAULT

best_nl, best_hold, best_lb = 15, 3, 126

r = run_momentum_portfolio(
    prices, costs=costs, lookback_days=best_lb, n_long=best_nl, n_short=0, hold_months=best_hold,
    avg_volume=avg_vol, volume_filter_pct=VOL_FILTER,
)
eq_df = pd.DataFrame(
    [(e.timestamp, e.equity) for e in r.equity_curve], columns=["t", "v"]
).set_index("t")
daily_ret = eq_df["v"].pct_change().dropna()
actual_sharpe = r.sharpe

# === 1. CORRECTED REALITY CHECK: Random Portfolio Selection ===
# Test whether momentum selection beats random selection at each rebalance
print("\n=== 1. REALITY CHECK: Random Portfolio Selection ===")

# Compute forward returns for each rebalance date
n_stocks = prices.shape[1]
forward_rets = prices.pct_change(63).shift(-63)  # ~3m forward return
momentum = prices.pct_change(best_lb)  # momentum score (past return)

rebalance_dates_raw = prices.index[prices.index >= prices.index[best_lb]]
rebalance_dates = rebalance_dates_raw[
    (rebalance_dates_raw.month % 3 == 2)  # Feb, May, Aug, Nov
]

momentum_forward_rets = []
random_forward_rets = {i: [] for i in range(500)}
rng = np.random.default_rng(42)

for date in rebalance_dates:
    if date not in forward_rets.index or date not in momentum.index:
        continue
    available = prices.loc[date].dropna()
    available = available[available > 0]
    valid_symbols = available.index
    valid_symbols = [s for s in valid_symbols if s in forward_rets.columns and s in momentum.columns]
    n_avail = len(valid_symbols)
    if n_avail < best_nl:
        continue

    # Momentum selection
    mom_vals = momentum.loc[date, valid_symbols].sort_values(ascending=False)
    top_n = mom_vals.index[:best_nl]
    avg_fwd = forward_rets.loc[date, top_n].mean()
    if pd.notna(avg_fwd):
        momentum_forward_rets.append(avg_fwd)

    # Random selection (500 samples)
    for i in range(500):
        selected = rng.choice(valid_symbols, size=best_nl, replace=False)
        avg_fwd_rnd = forward_rets.loc[date, selected].mean()
        if pd.notna(avg_fwd_rnd):
            random_forward_rets[i].append(avg_fwd_rnd)

mom_arr = np.array(momentum_forward_rets)
mom_sharpe_rebal = mom_arr.mean() / (mom_arr.std() + 1e-10) * np.sqrt(len(mom_arr) / 3)

rnd_sharpes = []
for i in range(500):
    arr = np.array(random_forward_rets[i])
    if len(arr) > 10:
        s = arr.mean() / (arr.std() + 1e-10) * np.sqrt(len(arr) / 3)
        rnd_sharpes.append(s)
rnd_sharpes = np.array(rnd_sharpes)

p_value_random = (rnd_sharpes >= mom_sharpe_rebal).mean()
print(f"  Momentum Rebalance Sharpe:   {mom_sharpe_rebal:.4f}")
print(f"  Mean Random Rebalance Sharpe: {rnd_sharpes.mean():.4f}")
print(f"  Std Random Sharpe:           {rnd_sharpes.std():.4f}")
print(f"  95% CI random:               [{np.percentile(rnd_sharpes, 2.5):.4f}, {np.percentile(rnd_sharpes, 97.5):.4f}]")
print(f"  P(momentum > random):        {p_value_random:.4f}")
print(f"  Significant at 5%:           {'YES' if p_value_random < 0.05 else 'NO'}")

# === 2. Deflated Sharpe Ratio ===
print("\n=== 2. DEFLATED SHARPE RATIO ===")
params_tested = 80
dsr = deflated_sharpe_ratio(actual_sharpe, params_tested, len(daily_ret))
for k, v in dsr.items():
    print(f"  {k}: {v}")

# === 3. Bootstrap ===
print("\n=== 3. BOOTSTRAP (i.i.d. with replacement) ===")
n_iter = 10000
n_days = len(daily_ret)
rng2 = np.random.default_rng(42)
boot_sharpes = np.empty(n_iter)
for i in range(n_iter):
    idx = rng2.integers(0, n_days, n_days)
    boot = daily_ret.values[idx]
    boot_sharpes[i] = boot.mean() / (boot.std() + 1e-10) * np.sqrt(252)
print(f"  Actual Sharpe:          {actual_sharpe:.4f}")
print(f"  Mean boot Sharpe:       {boot_sharpes.mean():.4f}")
print(f"  95% CI:                [{np.percentile(boot_sharpes, 2.5):.4f}, {np.percentile(boot_sharpes, 97.5):.4f}]")
print(f"  P(Sharpe <= 0):        {(boot_sharpes <= 0).mean() * 100:.1f}%")
print(f"  P(Sharpe > 0.5):       {(boot_sharpes > 0.5).mean() * 100:.1f}%")

# === 4. OOS (train 1st half, test 2nd half) ===
print("\n=== 4. OOS (train 1st half, test 2nd half) ===")
mid_idx = len(prices) // 2
r_test = run_momentum_portfolio(
    prices.iloc[mid_idx - 252:], costs=costs,
    lookback_days=best_lb, n_long=best_nl, n_short=0, hold_months=best_hold,
    avg_volume=avg_vol, volume_filter_pct=VOL_FILTER,
)
test_start_date = prices.iloc[mid_idx].name
eq_df_test = pd.DataFrame(
    [(e.timestamp, e.equity) for e in r_test.equity_curve], columns=["t", "v"]
).set_index("t")
eq_oos = eq_df_test.loc[test_start_date:]
if len(eq_oos) > 20:
    ret_oos = eq_oos["v"].iloc[-1] / eq_oos["v"].iloc[0] - 1
    dr_oos = eq_oos["v"].pct_change().dropna()
    sharpe_oos = dr_oos.mean() / (dr_oos.std() + 1e-10) * np.sqrt(252)
    dd_oos = (eq_oos["v"] / eq_oos["v"].cummax() - 1).min()
    print(f"  OOS ({test_start_date.date()}):")
    print(f"    Sharpe={sharpe_oos:.4f}  Ret={ret_oos*100:.2f}%  DD={dd_oos*100:.2f}%")
    print(f"    OOS > IS:  {'YES' if sharpe_oos > actual_sharpe else 'NO'}")

# === 5. Indices universe ===
print("\n=== 5. INDICES UNIVERSE ===")
indices_list = ["IBOV", "IBRA", "IBCB", "IEEX", "IFIX", "IFNC", "IMOB", "INDX", "IVBX", "SMLL"]
data_idx = {}
for sym in indices_list:
    try:
        d = load_symbol("indices", sym)
        data_idx[sym] = d["Close"]
    except Exception:
        pass
prices_idx = pd.DataFrame(data_idx).resample("D").last()
prices_idx = prices_idx.dropna(thresh=prices_idx.count().max() * 0.7, axis=1)
prices_idx = prices_idx.dropna(thresh=len(prices_idx.columns) * 0.7)
print(f"  Indices: {prices_idx.shape[1]} x {len(prices_idx)} days")
if prices_idx.shape[1] >= 3:
    r_idx = run_momentum_portfolio(
        prices_idx, costs=costs, lookback_days=63, n_long=2, n_short=0, hold_months=3
    )
    print(f"  Sharpe={r_idx.sharpe:.4f}  Ret={r_idx.total_return*100:.1f}%  DD={r_idx.max_drawdown*100:.1f}%  Trades={r_idx.num_trades}")

# === 6. Parameter robustness ===
print("\n=== 6. PARAMETER ROBUSTNESS ===")
for nl in [5, 10, 15, 20]:
    for lb in [63, 126, 252]:
        rr = run_momentum_portfolio(
            prices, costs=costs, lookback_days=lb, n_long=nl, n_short=0, hold_months=3,
            avg_volume=avg_vol, volume_filter_pct=VOL_FILTER,
        )
        print(f"  n={nl:2d} lb={lb:3d}d  Sharpe={rr.sharpe:.3f}  Ret={rr.total_return*100:5.1f}%  DD={rr.max_drawdown*100:5.1f}%  T={rr.num_trades}")

# === 7. Annual breakdown ===
print("\n=== 7. ANNUAL BREAKDOWN ===")
eq_annual = eq_df["v"].groupby(eq_df.index.year).last()
for yr in eq_annual.index[:-1]:
    yr_ret = eq_annual.loc[yr] / eq_annual.loc[yr - 1] - 1 if yr - 1 in eq_annual.index else None
    if yr_ret is not None:
        print(f"  {yr}: {yr_ret * 100:.1f}%")

# === 8. Cost break-even ===
print("\n=== 8. COST BREAK-EVEN ===")
base = [0.0002, 0.0001, 0.0001, 0.0001]
for mult in [0, 0.5, 1, 2, 5, 10]:
    c = CostsConfig(
        corretagem_pct=base[0] * mult,
        spread_pct=base[1] * mult,
        slippage_pct=base[2] * mult,
        emolumentos_pct=base[3] * mult,
    )
    rr = run_momentum_portfolio(
        prices, costs=c, lookback_days=best_lb, n_long=best_nl, n_short=0, hold_months=best_hold,
        avg_volume=avg_vol, volume_filter_pct=VOL_FILTER,
    )
    print(f"  Cost x{int(mult) if mult == int(mult) else mult}: Sharpe={rr.sharpe:.3f}  Ret={rr.total_return*100:5.1f}%")

# === 9. Regression-based test: is momentum capturing only market beta? ===
print("\n=== 9. MARKET BETA ADJUSTED PERFORMANCE ===")
try:
    ibov = load_symbol("indices", "IBOV")["Close"].resample("D").last()
    common = daily_ret.index.intersection(ibov.index)
    strat_ret = daily_ret.loc[common]
    mkt_ret = ibov.loc[common].pct_change().dropna()
    common2 = strat_ret.index.intersection(mkt_ret.index)
    strat_ret = strat_ret.loc[common2]
    mkt_ret = mkt_ret.loc[common2]
    X = np.column_stack([np.ones(len(mkt_ret)), mkt_ret.values])
    y = strat_ret.values
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    alpha_ret = y - X @ beta
    alpha_sharpe = alpha_ret.mean() / (alpha_ret.std() + 1e-10) * np.sqrt(252)
    print(f"  Alpha (market-adjusted):     {beta[0]*10000:.2f} bp/day")
    print(f"  Market beta:                 {beta[1]:.4f}")
    print(f"  Alpha Sharpe (market-adj):   {alpha_sharpe:.4f}")
except Exception as e:
    print(f"  Could not compute: {e}")

print("\n=== DONE ===")
