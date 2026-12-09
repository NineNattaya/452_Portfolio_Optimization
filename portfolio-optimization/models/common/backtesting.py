"""Walk-forward portfolio backtesting with periodic rebalancing."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from models.common.metrics import validate_weights


LOGGER = logging.getLogger(__name__)
Allocator = Callable[[pd.DataFrame], pd.Series]


@dataclass(frozen=True)
class BacktestResult:
    monthly_returns: pd.DataFrame
    rebalance_weights: pd.DataFrame


def walk_forward_backtest(
    returns: pd.DataFrame,
    allocators: dict[str, Allocator],
    train_months: int,
    test_months: int,
    step_months: int,
    rebalance_months: int,
) -> BacktestResult:
    """Fit on trailing history and evaluate disjoint test folds only."""
    durations = (train_months, test_months, step_months, rebalance_months)
    if min(durations) < 1:
        raise ValueError("Train, test, step, and rebalance durations must be positive.")
    if step_months < test_months:
        raise ValueError("Walk-forward test folds must not overlap.")
    if train_months >= len(returns):
        raise ValueError(
            f"Training window ({train_months} months) must be shorter than the "
            f"available history ({len(returns)} months)."
        )
    if not allocators:
        raise ValueError("At least one portfolio allocator is required.")
    if returns.index.has_duplicates or not returns.index.is_monotonic_increasing:
        raise ValueError("Backtest returns must have unique, increasing dates.")
    if returns.isna().any().any() or not np.isfinite(returns.to_numpy(dtype=float)).all():
        raise ValueError("Backtesting requires finite, complete monthly returns.")

    return_records: list[dict[str, object]] = []
    weight_records: list[dict[str, object]] = []
    fold_start = train_months
    fold_number = 0
    while fold_start < len(returns):
        fold_number += 1
        fold_end = min(fold_start + test_months, len(returns))
        rebalance_start = fold_start
        while rebalance_start < fold_end:
            training = returns.iloc[rebalance_start - train_months : rebalance_start]
            block_end = min(rebalance_start + rebalance_months, fold_end)
            test_block = returns.iloc[rebalance_start:block_end]

            for strategy, allocator in allocators.items():
                weights = validate_weights(allocator(training), returns.columns)
                portfolio_returns = test_block @ weights
                for date, value in portfolio_returns.items():
                    return_records.append(
                        {
                            "date": date,
                            "strategy": strategy,
                            "return": float(value),
                            "fold": fold_number,
                        }
                    )
                for asset, weight in weights.items():
                    weight_records.append(
                        {
                            "strategy": strategy,
                            "fold": fold_number,
                            "training_start": training.index.min(),
                            "training_end": training.index.max(),
                            "rebalance_date": test_block.index[0],
                            "test_block_end": test_block.index[-1],
                            "asset": asset,
                            "weight": float(weight),
                        }
                    )
            LOGGER.info(
                "Completed fold %d rebalance at %s using %d training months",
                fold_number,
                test_block.index[0].date(),
                len(training),
            )
            rebalance_start = block_end
        fold_start += step_months

    if not return_records:
        raise ValueError("No out-of-sample observations were generated.")
    long_returns = pd.DataFrame(return_records)
    monthly_returns = long_returns.pivot(index="date", columns="strategy", values="return")
    monthly_returns.index.name = "Date"
    if monthly_returns.isna().any().any():
        raise RuntimeError("Strategies did not produce identical out-of-sample dates.")
    if monthly_returns.index.has_duplicates:
        raise RuntimeError("Walk-forward folds produced duplicate test dates.")

    return BacktestResult(
        monthly_returns=monthly_returns,
        rebalance_weights=pd.DataFrame(weight_records),
    )
