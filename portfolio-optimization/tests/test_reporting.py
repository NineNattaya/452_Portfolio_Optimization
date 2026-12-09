from __future__ import annotations

import unittest

import pandas as pd

from models.common.reporting import build_performance_ranking


class PerformanceRankingTests(unittest.TestCase):
    def test_ranks_by_annualized_return_and_reports_percentages(self) -> None:
        metrics = pd.DataFrame(
            [
                {
                    "dataset": "A",
                    "dataset_name": "General Assets",
                    "strategy": "Equal Weight",
                    "test_start": "2024-01-31",
                    "test_end": "2026-11-30",
                    "test_months": 35,
                    "cumulative_return": 0.25,
                    "annualized_return": 0.10,
                    "annualized_volatility": 0.08,
                    "sharpe_ratio": 1.25,
                    "maximum_drawdown": -0.05,
                },
                {
                    "dataset": "A",
                    "dataset_name": "General Assets",
                    "strategy": "Risk Parity",
                    "test_start": "2024-01-31",
                    "test_end": "2026-11-30",
                    "test_months": 35,
                    "cumulative_return": 0.20,
                    "annualized_return": 0.08,
                    "annualized_volatility": 0.06,
                    "sharpe_ratio": 1.33,
                    "maximum_drawdown": -0.04,
                },
                {
                    "dataset": "A",
                    "dataset_name": "General Assets",
                    "strategy": "Neutral BL",
                    "test_start": "2024-01-31",
                    "test_end": "2026-11-30",
                    "test_months": 35,
                    "cumulative_return": 0.25,
                    "annualized_return": 0.10 + 1e-14,
                    "annualized_volatility": 0.08,
                    "sharpe_ratio": 1.25,
                    "maximum_drawdown": -0.05,
                },
            ]
        )

        ranking = build_performance_ranking(metrics).set_index("strategy")

        self.assertEqual(ranking.loc["Equal Weight", "rank"], 1)
        self.assertEqual(ranking.loc["Neutral BL", "rank"], 1)
        self.assertEqual(ranking.loc["Risk Parity", "rank"], 2)
        self.assertAlmostEqual(
            ranking.loc["Equal Weight", "annualized_return_pct"],
            10.0,
        )
        self.assertAlmostEqual(
            ranking.loc["Equal Weight", "cumulative_return_pct"],
            25.0,
        )
        self.assertIn("อันดับ 1 ร่วม", ranking.loc["Equal Weight", "ranking_reason"])

    def test_rejects_empty_metrics(self) -> None:
        with self.assertRaisesRegex(ValueError, "at least one strategy"):
            build_performance_ranking(pd.DataFrame())


if __name__ == "__main__":
    unittest.main()
