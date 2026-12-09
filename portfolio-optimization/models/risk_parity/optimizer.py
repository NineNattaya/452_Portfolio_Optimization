"""Long-only equal risk contribution optimization."""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from scipy.optimize import minimize


def risk_contribution_percentages(
    weights: np.ndarray,
    covariance: np.ndarray,
) -> np.ndarray:
    """Calculate each asset's percentage contribution to portfolio variance."""
    variance = float(weights @ covariance @ weights)
    if not np.isfinite(variance) or variance <= 0:
        raise ValueError("Portfolio variance must be positive and finite.")
    return weights * (covariance @ weights) / variance


def solve_risk_parity(covariance: pd.DataFrame | np.ndarray) -> np.ndarray:
    """Solve equal risk budgets subject to nonnegative normalized portfolio weights."""
    matrix = np.asarray(covariance, dtype=float)
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or matrix.shape[0] < 2:
        raise ValueError("Covariance must be square and contain at least two assets.")
    if not np.isfinite(matrix).all():
        raise ValueError("Covariance must contain only finite values.")
    matrix = (matrix + matrix.T) / 2.0
    if (np.diag(matrix) <= 0).any() or np.linalg.eigvalsh(matrix).min() <= 0:
        raise ValueError("Risk parity requires a positive-definite covariance matrix.")

    asset_count = matrix.shape[0]
    target = np.full(asset_count, 1.0 / asset_count)
    scaled_covariance = matrix / np.diag(matrix).max()

    def objective(raw_weights: np.ndarray) -> float:
        return float(
            0.5 * raw_weights @ scaled_covariance @ raw_weights
            - target @ np.log(raw_weights)
        )

    def gradient(raw_weights: np.ndarray) -> np.ndarray:
        return scaled_covariance @ raw_weights - target / raw_weights

    result = minimize(
        objective,
        np.ones(asset_count),
        method="L-BFGS-B",
        jac=gradient,
        bounds=[(1e-12, None)] * asset_count,
        options={"ftol": 1e-15, "gtol": 1e-10, "maxiter": 5000, "maxls": 50},
    )
    if not result.success:
        message = f"Risk parity optimizer did not converge: {result.message}"
        warnings.warn(message, RuntimeWarning, stacklevel=2)
        raise RuntimeError(message)

    weights = result.x / result.x.sum()
    contributions = risk_contribution_percentages(weights, matrix)
    deviation = float(np.max(np.abs(contributions - target)))
    if deviation > 1e-3:
        message = (
            "Risk parity optimizer converged but missed its risk budget; "
            f"maximum contribution deviation is {deviation:.6f}."
        )
        warnings.warn(message, RuntimeWarning, stacklevel=2)
        raise RuntimeError(message)
    return weights


def allocate_risk_parity(returns: pd.DataFrame) -> pd.Series:
    """Estimate a Ledoit-Wolf covariance matrix and return equal-risk weights."""
    from models.common.metrics import ledoit_wolf_covariance

    covariance = ledoit_wolf_covariance(returns, periods_per_year=12)
    return pd.Series(
        solve_risk_parity(covariance),
        index=returns.columns,
        dtype=float,
    )
