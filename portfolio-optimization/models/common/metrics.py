"""Portfolio risk, return, and backtest performance calculations."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf


def validate_weights(weights: pd.Series, assets: pd.Index) -> pd.Series:
    """Require finite long-only weights over the selected assets summing to one."""
    if not isinstance(weights, pd.Series):
        weights = pd.Series(weights, index=assets, dtype=float)
    weights = weights.reindex(assets)
    if weights.isna().any() or not np.isfinite(weights.to_numpy(dtype=float)).all():
        raise ValueError("Portfolio weights must be finite and defined for every asset.")
    if (weights < 0.0).any():
        raise ValueError("Long-only portfolio weights cannot be negative.")
    if not np.isclose(float(weights.sum()), 1.0, atol=1e-6):
        raise ValueError(f"Portfolio weights must sum to 1; received {weights.sum():.10f}.")
    return weights


def ledoit_wolf_covariance(
    returns: pd.DataFrame,
    periods_per_year: int = 12,
) -> pd.DataFrame:
    """Estimate an annualized Ledoit-Wolf covariance matrix from periodic returns."""
    if returns.shape[0] < 2 or returns.shape[1] < 1:
        raise ValueError("At least two return observations are needed for covariance.")
    if returns.isna().any().any() or not np.isfinite(returns.to_numpy(dtype=float)).all():
        raise ValueError("Covariance estimation requires a finite complete return matrix.")
    estimator = LedoitWolf().fit(returns.to_numpy(dtype=float))
    covariance = estimator.covariance_ * periods_per_year
    return pd.DataFrame(covariance, index=returns.columns, columns=returns.columns)


def estimated_portfolio_statistics(
    weights: pd.Series,
    returns: pd.DataFrame,
    risk_free_rate_annual: float = 0.0,
    periods_per_year: int = 12,
) -> tuple[dict[str, float], pd.DataFrame]:
    """Estimate annualized portfolio return, volatility, and risk contributions."""
    weights = validate_weights(weights, returns.columns)
    covariance = ledoit_wolf_covariance(returns, periods_per_year)
    expected_returns = returns.mean() * periods_per_year
    vector = weights.to_numpy(dtype=float)
    cov = covariance.to_numpy(dtype=float)
    portfolio_return = float(vector @ expected_returns.to_numpy(dtype=float))
    portfolio_variance = float(vector @ cov @ vector)
    if not np.isfinite(portfolio_variance) or portfolio_variance <= 0:
        raise ValueError("Estimated portfolio variance must be positive and finite.")
    volatility = float(np.sqrt(portfolio_variance))
    marginal_risk = cov @ vector / volatility
    risk_contribution = vector * marginal_risk
    risk_share = risk_contribution / volatility
    contribution_table = pd.DataFrame(
        {
            "asset": returns.columns,
            "weight": vector,
            "marginal_risk_contribution": marginal_risk,
            "risk_contribution": risk_contribution,
            "risk_contribution_pct": risk_share * 100.0,
        }
    )
    statistics = {
        "expected_return_annual": portfolio_return,
        "volatility_annual": volatility,
        "sharpe_rf_annual": (
            (portfolio_return - risk_free_rate_annual) / volatility
        ),
    }
    return statistics, contribution_table


def performance_metrics(
    returns: pd.Series,
    risk_free_rate_annual: float = 0.0,
    periods_per_year: int = 12,
) -> dict[str, float | int]:
    """Calculate performance metrics using only the supplied test-period returns."""
    values = returns.dropna().to_numpy(dtype=float)
    if values.size == 0:
        raise ValueError("Performance metrics require at least one test return.")
    if not np.isfinite(values).all() or (values <= -1.0).any():
        raise ValueError("Test returns must be finite and greater than -100%.")

    wealth = np.cumprod(1.0 + values)
    cumulative_return = float(wealth[-1] - 1.0)
    annualized_return = float((1.0 + cumulative_return) ** (periods_per_year / values.size) - 1.0)
    annualized_volatility = (
        float(np.std(values, ddof=1) * np.sqrt(periods_per_year))
        if values.size > 1
        else 0.0
    )
    annualized_excess_return = float(
        (np.mean(values) - risk_free_rate_annual / periods_per_year) * periods_per_year
    )
    sharpe = (
        annualized_excess_return / annualized_volatility
        if annualized_volatility > 0
        else np.nan
    )
    wealth_with_initial = np.concatenate(([1.0], wealth))
    peaks = np.maximum.accumulate(wealth_with_initial)
    drawdowns = wealth_with_initial / peaks - 1.0
    return {
        "test_months": int(values.size),
        "cumulative_return": cumulative_return,
        "annualized_return": annualized_return,
        "annualized_volatility": annualized_volatility,
        "sharpe_ratio": float(sharpe),
        "maximum_drawdown": float(drawdowns.min()),
    }


def drawdown_series(returns: pd.Series) -> pd.Series:
    """Return drawdown from a unit initial wealth over the supplied return series."""
    wealth = (1.0 + returns).cumprod()
    wealth_with_initial = pd.concat(
        [pd.Series([1.0], index=[returns.index[0] - pd.offsets.MonthEnd(1)]), wealth]
    )
    drawdown = wealth_with_initial / wealth_with_initial.cummax() - 1.0
    return drawdown.iloc[1:].rename(returns.name)
