"""Hierarchical Risk Parity using correlation clustering and recursive bisection."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.spatial.distance import squareform


def allocate_hrp(returns: pd.DataFrame) -> pd.Series:
    """Cluster correlations and allocate recursively using inverse-variance risk."""
    if returns.shape[0] < 2 or returns.shape[1] < 2:
        raise ValueError("HRP requires at least two observations and two assets.")
    if returns.isna().any().any() or not np.isfinite(returns.to_numpy(dtype=float)).all():
        raise ValueError("HRP requires finite, complete return observations.")

    correlation = returns.corr().to_numpy(dtype=float)
    if not np.isfinite(correlation).all():
        raise ValueError("HRP correlation matrix is not finite; check for constant assets.")
    distance = np.sqrt(np.clip((1.0 - correlation) / 2.0, 0.0, 1.0))
    np.fill_diagonal(distance, 0.0)
    hierarchy = linkage(
        squareform(distance, checks=True),
        method="single",
        optimal_ordering=True,
    )
    clustered_assets = list(returns.columns[leaves_list(hierarchy)])
    covariance = returns.cov()
    weights = pd.Series(1.0, index=clustered_assets, dtype=float)
    clusters = [clustered_assets]

    while clusters:
        cluster = clusters.pop(0)
        if len(cluster) <= 1:
            continue
        midpoint = len(cluster) // 2
        left_cluster = cluster[:midpoint]
        right_cluster = cluster[midpoint:]
        left_variance = _cluster_variance(covariance, left_cluster)
        right_variance = _cluster_variance(covariance, right_cluster)
        variance_sum = left_variance + right_variance
        if not np.isfinite(variance_sum) or variance_sum <= 0:
            raise ValueError("HRP encountered a non-positive cluster variance.")
        left_weight = 1.0 - left_variance / variance_sum
        weights.loc[left_cluster] *= left_weight
        weights.loc[right_cluster] *= 1.0 - left_weight
        clusters.extend((left_cluster, right_cluster))

    weights = weights.reindex(returns.columns)
    weights /= weights.sum()
    if (weights < 0).any() or not np.isclose(weights.sum(), 1.0, atol=1e-10):
        raise RuntimeError("HRP produced invalid long-only weights.")
    return weights


def _cluster_variance(covariance: pd.DataFrame, assets: list[str]) -> float:
    """Estimate cluster variance using inverse-variance weighted assets."""
    cluster_covariance = covariance.loc[assets, assets].to_numpy(dtype=float)
    variances = np.diag(cluster_covariance)
    if (variances <= 0).any() or not np.isfinite(variances).all():
        raise ValueError("HRP requires positive finite asset variances.")
    inverse_variance = 1.0 / variances
    cluster_weights = inverse_variance / inverse_variance.sum()
    return float(cluster_weights @ cluster_covariance @ cluster_weights)
