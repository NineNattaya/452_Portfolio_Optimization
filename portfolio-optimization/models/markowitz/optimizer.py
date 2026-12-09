"""PyPortfolioOpt-based long-only Markowitz portfolios."""

from __future__ import annotations

import pandas as pd
from pypfopt import EfficientFrontier

from models.common.metrics import ledoit_wolf_covariance


MINIMUM_VOLATILITY = "Markowitz Minimum Volatility"
MAXIMUM_SHARPE = "Markowitz Maximum Sharpe"


def allocate_markowitz(
    returns: pd.DataFrame,
    risk_free_rate_annual: float = 0.0,
) -> dict[str, pd.Series]:
    """Return minimum-volatility and maximum-Sharpe long-only portfolios."""
    expected_returns = returns.mean() * 12
    covariance = ledoit_wolf_covariance(returns, periods_per_year=12)

    minimum_volatility = EfficientFrontier(
        expected_returns, covariance, weight_bounds=(0.0, 1.0)
    )
    minimum_volatility.min_volatility()

    maximum_sharpe = EfficientFrontier(
        expected_returns, covariance, weight_bounds=(0.0, 1.0)
    )
    maximum_sharpe.max_sharpe(risk_free_rate=risk_free_rate_annual)

    return {
        MINIMUM_VOLATILITY: pd.Series(
            minimum_volatility.weights, index=returns.columns, dtype=float
        ),
        MAXIMUM_SHARPE: pd.Series(
            maximum_sharpe.weights, index=returns.columns, dtype=float
        ),
    }
