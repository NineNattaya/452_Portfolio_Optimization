"""Build model allocators for one explicitly selected dataset."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from models.black_litterman.optimizer import (
    allocate_black_litterman,
    fit_black_litterman,
)
from models.common.config import ResearchConfig
from models.hrp.optimizer import allocate_hrp
from models.markowitz.optimizer import (
    MAXIMUM_SHARPE,
    MINIMUM_VOLATILITY,
    allocate_markowitz,
)
from models.risk_parity.optimizer import allocate_risk_parity


MODEL_NAMES = ("markowitz", "black_litterman", "risk_parity", "hrp")
EQUAL_WEIGHT_BENCHMARK = "Equal Weight Benchmark"


def build_allocators(
    model_selection: str,
    dataset_key: str,
    config: ResearchConfig,
) -> dict[str, Callable[[pd.DataFrame], pd.Series]]:
    """Return allocators for requested model(s) and the equal-weight benchmark."""
    if model_selection != "all" and model_selection not in MODEL_NAMES:
        raise ValueError(f"Unknown model selection: {model_selection}")

    allocators: dict[str, Callable[[pd.DataFrame], pd.Series]] = {}
    if model_selection in ("all", "markowitz"):
        def markowitz_minimum(returns: pd.DataFrame) -> pd.Series:
            return allocate_markowitz(
                returns, config.risk_free_rate_annual
            )[MINIMUM_VOLATILITY]

        def markowitz_maximum(returns: pd.DataFrame) -> pd.Series:
            return allocate_markowitz(
                returns, config.risk_free_rate_annual
            )[MAXIMUM_SHARPE]

        allocators[MINIMUM_VOLATILITY] = markowitz_minimum
        allocators[MAXIMUM_SHARPE] = markowitz_maximum

    if model_selection in ("all", "black_litterman"):
        views = config.black_litterman_views.get(dataset_key, {})
        confidences = config.black_litterman_view_confidences.get(dataset_key, {})

        def black_litterman(returns: pd.DataFrame) -> pd.Series:
            return allocate_black_litterman(
                returns,
                risk_free_rate_annual=config.risk_free_rate_annual,
                risk_aversion=config.black_litterman_risk_aversion,
                tau=config.black_litterman_tau,
                views=views,
                view_confidences=confidences,
            )

        allocators["Black-Litterman Maximum Sharpe"] = black_litterman

    if model_selection in ("all", "risk_parity"):
        allocators["Risk Parity"] = allocate_risk_parity

    if model_selection in ("all", "hrp"):
        allocators["Hierarchical Risk Parity"] = allocate_hrp

    def equal_weight(returns: pd.DataFrame) -> pd.Series:
        return pd.Series(
            np.full(len(returns.columns), 1.0 / len(returns.columns)),
            index=returns.columns,
            dtype=float,
        )

    allocators[EQUAL_WEIGHT_BENCHMARK] = equal_weight
    return allocators


def full_sample_black_litterman(
    returns: pd.DataFrame,
    dataset_key: str,
    config: ResearchConfig,
):
    """Fit the configured full-sample Black-Litterman prior, views, and posterior."""
    return fit_black_litterman(
        returns,
        risk_free_rate_annual=config.risk_free_rate_annual,
        risk_aversion=config.black_litterman_risk_aversion,
        tau=config.black_litterman_tau,
        views=config.black_litterman_views.get(dataset_key, {}),
        view_confidences=config.black_litterman_view_confidences.get(dataset_key, {}),
    )
