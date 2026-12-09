from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from models.common.backtesting import walk_forward_backtest
from models.common.metrics import performance_metrics


class BacktestingTests(unittest.TestCase):
    def test_walk_forward_uses_disjoint_test_months_and_training_only(self) -> None:
        dates = pd.date_range("2020-01-31", periods=32, freq="ME")
        returns = pd.DataFrame(
            {
                "asset_a": np.linspace(-0.02, 0.03, len(dates)),
                "asset_b": np.linspace(0.01, -0.01, len(dates)),
            },
            index=dates,
        )
        training_windows: list[pd.Index] = []

        def equal_weight(training: pd.DataFrame) -> pd.Series:
            training_windows.append(training.index)
            return pd.Series(0.5, index=training.columns)

        result = walk_forward_backtest(
            returns,
            {"equal": equal_weight},
            train_months=12,
            test_months=6,
            step_months=6,
            rebalance_months=3,
        )

        self.assertEqual(len(result.monthly_returns), len(returns) - 12)
        pd.testing.assert_index_equal(
            result.monthly_returns.index,
            dates[12:].rename("Date"),
            check_freq=False,
        )
        self.assertTrue(all(len(window) == 12 for window in training_windows))
        self.assertTrue(
            all(
                pd.Timestamp(row.training_end).value
                < pd.Timestamp(row.rebalance_date).value
                for row in result.rebalance_weights.itertuples()
            )
        )
        np.testing.assert_allclose(result.rebalance_weights.groupby(
            ["strategy", "fold", "rebalance_date"]
        )["weight"].sum().to_numpy(), 1.0)

    def test_performance_metrics_are_calculated_from_supplied_test_returns(self) -> None:
        returns = pd.Series([0.10, -0.10], index=pd.date_range("2024-01-31", periods=2, freq="ME"))

        metrics = performance_metrics(returns, risk_free_rate_annual=0.0, periods_per_year=12)

        self.assertAlmostEqual(metrics["cumulative_return"], -0.01)
        self.assertAlmostEqual(metrics["maximum_drawdown"], -0.10)
        self.assertEqual(metrics["test_months"], 2)


if __name__ == "__main__":
    unittest.main()
