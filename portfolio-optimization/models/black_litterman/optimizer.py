"""Black-Litterman estimation with configurable absolute views."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from pypfopt import BlackLittermanModel, EfficientFrontier

from models.common.metrics import ledoit_wolf_covariance


@dataclass(frozen=True)
class BlackLittermanFit:
    weights: pd.Series
    prior_returns: pd.Series
    posterior_returns: pd.Series
    view_status: str


def fit_black_litterman(
    returns: pd.DataFrame,
    risk_free_rate_annual: float = 0.0,
    risk_aversion: float = 2.5,
    tau: float = 0.05,
    views: dict[str, float] | None = None,
    view_confidences: dict[str, float] | None = None,
) -> BlackLittermanFit:
    """Fit equal-weight equilibrium priors and either supplied or neutral views."""
    if risk_aversion <= 0 or tau <= 0:
        raise ValueError("Black-Litterman risk aversion and tau must be positive.")
    assets = list(returns.columns)
    covariance = ledoit_wolf_covariance(returns, periods_per_year=12)
    market_weights = np.full(len(assets), 1.0 / len(assets))
    prior = pd.Series(
        risk_free_rate_annual
        + risk_aversion * covariance.to_numpy(dtype=float) @ market_weights,
        index=assets,
        dtype=float,
    )
    configured_views = views or {}
    configured_confidences = view_confidences or {}
    unknown_assets = sorted(set(configured_views) - set(assets))
    if unknown_assets:
        raise ValueError(f"Black-Litterman views reference unselected assets: {unknown_assets}")

    if configured_views:
        missing_confidences = sorted(
            set(configured_views) - set(configured_confidences)
        )
        if missing_confidences:
            raise ValueError(
                f"Views are missing confidence values: {missing_confidences}"
            )
        view_assets = list(configured_views)
        picking_matrix = np.zeros((len(view_assets), len(assets)))
        for row, asset in enumerate(view_assets):
            picking_matrix[row, assets.index(asset)] = 1.0
        view_values = np.array([configured_views[asset] for asset in view_assets])
        confidences = np.array(
            [configured_confidences[asset] for asset in view_assets], dtype=float
        )
        model = BlackLittermanModel(
            covariance,
            pi=prior,
            P=picking_matrix,
            Q=view_values,
            tau=tau,
            view_confidences=confidences,
        )
        view_status = f"{len(view_assets)} configured absolute views"
    else:
        picking_matrix = np.eye(len(assets))
        view_values = prior.to_numpy(dtype=float)
        model = BlackLittermanModel(
            covariance,
            pi=prior,
            P=picking_matrix,
            Q=view_values,
            omega=np.eye(len(assets)),
            tau=tau,
        )
        view_status = "no additional views; neutral views equal the prior"

    posterior = model.bl_returns()
    optimizer = EfficientFrontier(
        posterior, covariance, weight_bounds=(0.0, 1.0)
    )
    optimizer.max_sharpe(risk_free_rate=risk_free_rate_annual)
    weights = pd.Series(optimizer.weights, index=assets, dtype=float)
    return BlackLittermanFit(
        weights=weights,
        prior_returns=prior,
        posterior_returns=posterior,
        view_status=view_status,
    )


def allocate_black_litterman(
    returns: pd.DataFrame,
    risk_free_rate_annual: float,
    risk_aversion: float,
    tau: float,
    views: dict[str, float],
    view_confidences: dict[str, float],
) -> pd.Series:
    """Return the long-only maximum-Sharpe Black-Litterman portfolio."""
    return fit_black_litterman(
        returns,
        risk_free_rate_annual,
        risk_aversion,
        tau,
        views,
        view_confidences,
    ).weights
