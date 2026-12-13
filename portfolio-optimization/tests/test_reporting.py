from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from models.common.reporting import (
    build_performance_ranking,
    generate_portfolio_dashboard,
    save_benchmark_figures,
)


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

    def test_saves_benchmark_figures_separately(self) -> None:
        dates = pd.date_range("2024-01-31", periods=2, freq="ME")
        equity_curve = pd.DataFrame(
            {"Equal Weight Benchmark": [1.0, 1.05]},
            index=dates,
        )
        drawdowns = pd.DataFrame(
            {"Equal Weight Benchmark": [0.0, -0.02]},
            index=dates,
        )

        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = Path(temporary_directory) / "benchmark_performance.png"
            save_benchmark_figures(
                equity_curve,
                drawdowns,
                Path(temporary_directory),
            )

            self.assertTrue(output_path.is_file())

    def test_generates_dashboard_with_separate_model_and_benchmark_sections(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            reports_dir = Path(temporary_directory)
            dataset_dir = reports_dir / "dataset_a"
            dataset_dir.mkdir()
            metrics = {
                "dataset": "A",
                "dataset_name": "General Assets",
                "strategy": "Hierarchical Risk Parity",
                "test_start": "2024-01-31",
                "test_end": "2026-11-30",
                "test_months": 35,
                "cumulative_return": 0.36,
                "annualized_return": 0.11,
                "annualized_volatility": 0.05,
                "sharpe_ratio": 2.0,
                "maximum_drawdown": -0.03,
            }
            pd.DataFrame([metrics]).to_csv(
                dataset_dir / "model_comparison.csv",
                index=False,
            )
            benchmark_metrics = {
                **metrics,
                "strategy": "Equal Weight Benchmark",
            }
            pd.DataFrame([benchmark_metrics]).to_csv(
                dataset_dir / "benchmark_performance_metrics.csv",
                index=False,
            )
            (dataset_dir / "performance_comparison.png").write_bytes(b"image")
            (dataset_dir / "benchmark_performance.png").write_bytes(b"image")

            dashboard_path = generate_portfolio_dashboard(reports_dir)
            dashboard_html = dashboard_path.read_text(encoding="utf-8")

            self.assertIn("Hierarchical Risk Parity", dashboard_html)
            self.assertIn("Equal Weight Benchmark", dashboard_html)
            self.assertIn("dataset_a/performance_comparison.png", dashboard_html)
            self.assertIn("dataset_a/benchmark_performance.png", dashboard_html)


if __name__ == "__main__":
    unittest.main()
