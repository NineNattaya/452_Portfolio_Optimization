"""Run configured portfolio optimizers and walk-forward tests for one dataset."""

from __future__ import annotations

import argparse
import logging
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd

from models.common.backtesting import walk_forward_backtest
from models.common.config import (
    BacktestConfig,
    DEFAULT_DATASET_CONFIG,
    DEFAULT_RESEARCH_CONFIG,
    PROJECT_ROOT,
    ResearchConfig,
    load_dataset_config,
    load_research_config,
)
from models.common.data import load_monthly_dataset
from models.common.metrics import (
    drawdown_series,
    estimated_portfolio_statistics,
    performance_metrics,
    validate_weights,
)
from models.common.registry import (
    EQUAL_WEIGHT_BENCHMARK,
    MODEL_NAMES,
    build_allocators,
    full_sample_black_litterman,
)
from models.common.reporting import (
    build_performance_ranking,
    generate_portfolio_dashboard,
    save_allocation_figure,
    save_benchmark_figures,
    save_backtest_figures,
    save_performance_ranking_figure,
)


LOGGER = logging.getLogger("portfolio_research")


def _save_full_sample_weights(
    returns: pd.DataFrame,
    allocators: dict[str, Callable[[pd.DataFrame], pd.Series]],
    dataset_key: str,
    research_config: ResearchConfig,
    output_dir: Path,
) -> pd.DataFrame:
    rows: list[pd.DataFrame] = []
    posterior_fit = None
    if "Black-Litterman Maximum Sharpe" in allocators:
        posterior_fit = full_sample_black_litterman(
            returns, dataset_key, research_config
        )

    for strategy, allocator in allocators.items():
        weights = validate_weights(allocator(returns), returns.columns)
        statistics, contributions = estimated_portfolio_statistics(
            weights,
            returns,
            risk_free_rate_annual=research_config.risk_free_rate_annual,
            periods_per_year=research_config.periods_per_year,
        )
        if strategy == "Black-Litterman Maximum Sharpe" and posterior_fit is not None:
            statistics["expected_return_annual"] = float(
                weights @ posterior_fit.posterior_returns.reindex(weights.index)
            )
            statistics["sharpe_rf_annual"] = (
                statistics["expected_return_annual"]
                - research_config.risk_free_rate_annual
            ) / statistics["volatility_annual"]
        contributions["model"] = strategy
        contributions["in_sample_expected_return_annual"] = (
            statistics["expected_return_annual"]
        )
        contributions["in_sample_volatility_annual"] = statistics["volatility_annual"]
        contributions["in_sample_sharpe_rf_annual"] = statistics["sharpe_rf_annual"]
        rows.append(contributions)

    weights_table = pd.concat(rows, ignore_index=True)
    benchmark_weights = weights_table.loc[
        weights_table["model"].eq(EQUAL_WEIGHT_BENCHMARK)
    ]
    model_weights = weights_table.loc[
        ~weights_table["model"].eq(EQUAL_WEIGHT_BENCHMARK)
    ]
    model_weights.to_csv(output_dir / "portfolio_weights.csv", index=False)
    benchmark_weights.to_csv(
        output_dir / "benchmark_portfolio_weights.csv", index=False
    )
    save_allocation_figure(
        benchmark_weights,
        output_dir / "benchmark_portfolio_allocation.png",
    )
    if posterior_fit is not None:
        views = research_config.black_litterman_views.get(dataset_key, {})
        confidences = research_config.black_litterman_view_confidences.get(
            dataset_key, {}
        )
        posterior_table = pd.DataFrame(
            {
                "asset": returns.columns,
                "prior_expected_return_annual": posterior_fit.prior_returns.reindex(
                    returns.columns
                ).to_numpy(),
                "posterior_expected_return_annual": posterior_fit.posterior_returns.reindex(
                    returns.columns
                ).to_numpy(),
                "configured_view_annual": [
                    views.get(asset, np.nan) for asset in returns.columns
                ],
                "view_confidence": [
                    confidences.get(asset, np.nan) for asset in returns.columns
                ],
                "view_status": posterior_fit.view_status,
            }
        )
        posterior_table.to_csv(
            output_dir / "black_litterman_returns.csv", index=False
        )
    return model_weights


def _save_backtest_outputs(
    backtest_returns: pd.DataFrame,
    rebalance_weights: pd.DataFrame,
    dataset_key: str,
    dataset_name: str,
    research_config: ResearchConfig,
    backtest_config: BacktestConfig,
    output_dir: Path,
) -> pd.DataFrame:
    if EQUAL_WEIGHT_BENCHMARK not in backtest_returns.columns:
        raise ValueError(
            f"Backtest returns are missing {EQUAL_WEIGHT_BENCHMARK!r}."
        )

    benchmark_returns = backtest_returns[[EQUAL_WEIGHT_BENCHMARK]]
    model_returns = backtest_returns.drop(columns=EQUAL_WEIGHT_BENCHMARK)
    benchmark_rebalance_weights = rebalance_weights.loc[
        rebalance_weights["strategy"].eq(EQUAL_WEIGHT_BENCHMARK)
    ]
    model_rebalance_weights = rebalance_weights.loc[
        ~rebalance_weights["strategy"].eq(EQUAL_WEIGHT_BENCHMARK)
    ]

    def build_metrics(returns: pd.DataFrame) -> pd.DataFrame:
        metrics_rows: list[dict[str, object]] = []
        for strategy in returns.columns:
            strategy_metrics = performance_metrics(
                returns[strategy],
                risk_free_rate_annual=research_config.risk_free_rate_annual,
                periods_per_year=research_config.periods_per_year,
            )
            metrics_rows.append(
                {
                    "dataset": dataset_key,
                    "dataset_name": dataset_name,
                    "strategy": strategy,
                    "test_start": returns.index.min().strftime("%Y-%m-%d"),
                    "test_end": returns.index.max().strftime("%Y-%m-%d"),
                    "risk_free_rate_annual": research_config.risk_free_rate_annual,
                    "train_months": backtest_config.train_months,
                    "test_months_per_fold": backtest_config.test_months,
                    "step_months": backtest_config.step_months,
                    "rebalance_months": research_config.rebalance_months,
                    **strategy_metrics,
                }
            )
        return pd.DataFrame(metrics_rows)

    benchmark_equity_curve = (1.0 + benchmark_returns).cumprod()
    benchmark_drawdowns = pd.DataFrame(
        {
            strategy: drawdown_series(benchmark_returns[strategy])
            for strategy in benchmark_returns.columns
        }
    )
    benchmark_metrics = build_metrics(benchmark_returns)
    benchmark_returns.to_csv(
        output_dir / "benchmark_monthly_backtest_returns.csv",
        index_label="Date",
    )
    benchmark_equity_curve.to_csv(
        output_dir / "benchmark_equity_curve.csv",
        index_label="Date",
    )
    benchmark_drawdowns.to_csv(
        output_dir / "benchmark_drawdown.csv",
        index_label="Date",
    )
    benchmark_rebalance_weights.to_csv(
        output_dir / "benchmark_rebalance_weights.csv",
        index=False,
    )
    benchmark_metrics.to_csv(
        output_dir / "benchmark_performance_metrics.csv",
        index=False,
    )
    save_benchmark_figures(
        benchmark_equity_curve,
        benchmark_drawdowns,
        output_dir,
    )

    equity_curve = (1.0 + model_returns).cumprod()
    drawdowns = pd.DataFrame(
        {
            strategy: drawdown_series(model_returns[strategy])
            for strategy in model_returns.columns
        }
    )
    metrics = build_metrics(model_returns)

    model_returns.to_csv(output_dir / "monthly_backtest_returns.csv", index_label="Date")
    equity_curve.to_csv(output_dir / "equity_curve.csv", index_label="Date")
    drawdowns.to_csv(output_dir / "drawdown.csv", index_label="Date")
    model_rebalance_weights.to_csv(output_dir / "rebalance_weights.csv", index=False)
    metrics.to_csv(output_dir / "performance_metrics.csv", index=False)
    metrics.to_csv(output_dir / "model_comparison.csv", index=False)
    ranking = build_performance_ranking(metrics)
    ranking.to_csv(output_dir / "performance_ranking.csv", index=False)
    save_performance_ranking_figure(
        ranking,
        output_dir / "performance_ranking.png",
    )
    save_backtest_figures(equity_curve, drawdowns, metrics, output_dir)
    return metrics


def run_research(
    dataset_key: str,
    model_selection: str = "all",
    dataset_config_path: Path = DEFAULT_DATASET_CONFIG,
    research_config_path: Path = DEFAULT_RESEARCH_CONFIG,
) -> Path:
    """Run quality checks, final allocations, and disjoint walk-forward tests."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    dataset_config = load_dataset_config(dataset_key, dataset_config_path)
    research_config = load_research_config(research_config_path)
    if dataset_key not in research_config.backtests:
        raise ValueError(f"No backtest configuration is available for Dataset {dataset_key}.")

    output_dir = PROJECT_ROOT / "reports" / "portfolio_optimization" / f"dataset_{dataset_key.lower()}"
    output_dir.mkdir(parents=True, exist_ok=True)
    dataset = load_monthly_dataset(
        dataset_config,
        outlier_abs_return_threshold=research_config.outlier_abs_return_threshold,
    )
    dataset.quality_report.to_csv(output_dir / "data_quality_report.csv", index=False)
    if dataset.monthly_returns.empty:
        raise ValueError(
            f"Dataset {dataset_key} has no complete monthly returns; data quality "
            f"report saved to {output_dir / 'data_quality_report.csv'}."
        )
    LOGGER.info(
        "Dataset %s (%s): %d assets, %d complete monthly returns from %s to %s",
        dataset.config.key,
        dataset.config.name,
        len(dataset.config.assets),
        len(dataset.monthly_returns),
        dataset.monthly_returns.index.min().date(),
        dataset.monthly_returns.index.max().date(),
    )

    allocators = build_allocators(model_selection, dataset_key, research_config)
    backtest_config = research_config.backtests[dataset_key]
    backtest = walk_forward_backtest(
        dataset.monthly_returns,
        allocators,
        train_months=backtest_config.train_months,
        test_months=backtest_config.test_months,
        step_months=backtest_config.step_months,
        rebalance_months=research_config.rebalance_months,
    )
    weights_table = _save_full_sample_weights(
        dataset.monthly_returns,
        allocators,
        dataset_key,
        research_config,
        output_dir,
    )
    _save_backtest_outputs(
        backtest.monthly_returns,
        backtest.rebalance_weights,
        dataset_key,
        dataset.config.name,
        research_config,
        backtest_config,
        output_dir,
    )
    save_allocation_figure(weights_table, output_dir / "portfolio_allocation.png")
    dashboard_path = generate_portfolio_dashboard(output_dir.parent)
    LOGGER.info("Updated portfolio results dashboard at %s", dashboard_path)
    LOGGER.info("Saved Dataset %s research outputs to %s", dataset_key, output_dir)
    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run monthly portfolio optimization and walk-forward backtesting."
    )
    parser.add_argument("--dataset", required=True, help="Configured dataset key, e.g. A or B.")
    parser.add_argument(
        "--model",
        default="all",
        choices=("all", *MODEL_NAMES),
        help="Model to run; all runs four models and the Equal Weight benchmark.",
    )
    parser.add_argument("--dataset-config", type=Path, default=DEFAULT_DATASET_CONFIG)
    parser.add_argument("--research-config", type=Path, default=DEFAULT_RESEARCH_CONFIG)
    args = parser.parse_args()
    output_dir = run_research(
        args.dataset,
        args.model,
        args.dataset_config,
        args.research_config,
    )
    print(f"Research outputs saved to: {output_dir}")


if __name__ == "__main__":
    main()
