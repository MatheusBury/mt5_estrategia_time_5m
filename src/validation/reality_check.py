from __future__ import annotations

import numpy as np
import pandas as pd


def monte_carlo_shuffle(
    daily_returns: pd.Series,
    num_simulations: int = 1000,
    target_sharpe: float | None = None,
    seed: int = 42,
) -> dict:
    rng = np.random.default_rng(seed)
    observed_sharpe = target_sharpe or (
        daily_returns.mean() / daily_returns.std() * np.sqrt(252)
        if daily_returns.std() > 0
        else 0.0
    )

    simulated_sharpes = np.empty(num_simulations)
    returns_arr = daily_returns.values
    for i in range(num_simulations):
        shuffled = rng.permutation(returns_arr)
        sim_sharpe = (
            shuffled.mean() / shuffled.std() * np.sqrt(252)
            if shuffled.std() > 0
            else 0.0
        )
        simulated_sharpes[i] = sim_sharpe

    p_value = np.mean(simulated_sharpes >= observed_sharpe)
    return {
        "observed_sharpe": observed_sharpe,
        "sim_mean_sharpe": float(simulated_sharpes.mean()),
        "sim_std_sharpe": float(simulated_sharpes.std()),
        "p_value": float(p_value),
        "num_simulations": num_simulations,
        "is_significant_5pct": p_value < 0.05,
    }


def deflated_sharpe_ratio(
    observed_sharpe: float,
    num_trials: int,
    num_observations: int,
    skewness: float = 0.0,
    kurtosis: float = 3.0,
) -> dict:
    from scipy import stats as sp_stats

    # Standard error of Sharpe ratio under null (Bailey & Lopez de Prado 2014)
    var_sharpe = (1 + 0.5 * observed_sharpe**2) / num_observations
    se_sharpe = np.sqrt(var_sharpe) if var_sharpe > 0 else 1.0

    # Expected maximum of M i.i.d. normals scaled by SE(SR)
    # E[max Z] ≈ sqrt(2*ln(M)) for large M
    e_max = (
        np.sqrt(2 * np.log(num_trials)) * se_sharpe
        if num_trials > 1
        else 0.0
    )

    dsr = (observed_sharpe - e_max) / se_sharpe if se_sharpe > 0 else 0.0
    p_95 = sp_stats.norm.ppf(0.95)  # 1.645

    return {
        "deflated_sharpe": dsr,
        "e_max_sharpe": e_max,
        "se_sharpe": se_sharpe,
        "num_trials": num_trials,
        "num_observations": num_observations,
        "is_significant_5pct": bool(dsr > p_95),
    }
