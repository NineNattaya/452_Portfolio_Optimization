"""Save portfolio CSV tables and comparison figures."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def save_allocation_figure(weights: pd.DataFrame, output_path: Path) -> None:
    """Plot final full-sample portfolio weights by strategy."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    allocation = weights.pivot(index="asset", columns="model", values="weight")
    allocation = allocation.fillna(0.0)
    colors = plt.get_cmap("tab20").colors
    fig, axis = plt.subplots(figsize=(13, max(7, len(allocation) * 0.42)))
    allocation.plot(
        kind="barh",
        ax=axis,
        color=[colors[index % len(colors)] for index in range(len(allocation.columns))],
        width=0.8,
    )
    axis.set_title("Full-Sample Portfolio Allocation", fontweight="bold")
    axis.set_xlabel("Portfolio weight")
    axis.set_xlim(0, 1)
    axis.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=8)
    axis.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def save_backtest_figures(
    equity_curve: pd.DataFrame,
    drawdowns: pd.DataFrame,
    metrics: pd.DataFrame,
    output_dir: Path,
) -> None:
    """Save equity, drawdown, and performance comparison plots."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axis = plt.subplots(figsize=(12, 6.5))
    equity_curve.plot(ax=axis, linewidth=1.8)
    axis.set_title("Walk-Forward Test Equity Curves", fontweight="bold")
    axis.set_ylabel("Growth of 1 THB")
    axis.set_xlabel("Test month")
    axis.grid(alpha=0.3)
    axis.legend(loc="best", fontsize=8)
    fig.tight_layout()
    fig.savefig(output_dir / "cumulative_return.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(12, 6.5))
    drawdowns.plot(ax=axis, linewidth=1.5)
    axis.set_title("Walk-Forward Test Drawdowns", fontweight="bold")
    axis.set_ylabel("Drawdown")
    axis.set_xlabel("Test month")
    axis.grid(alpha=0.3)
    axis.legend(loc="best", fontsize=8)
    fig.tight_layout()
    fig.savefig(output_dir / "drawdown.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    comparison_metrics = (
        ("annualized_return", "Annualized return"),
        ("annualized_volatility", "Annualized volatility"),
        ("sharpe_ratio", "Sharpe ratio"),
        ("maximum_drawdown", "Maximum drawdown"),
    )
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    for axis, (metric, title) in zip(axes.flat, comparison_metrics):
        ordered = metrics.sort_values(metric, ascending=True)
        axis.barh(ordered["strategy"], ordered[metric], color="#2563eb")
        axis.set_title(title)
        axis.grid(axis="x", alpha=0.25)
    fig.suptitle("Walk-Forward Test Performance Comparison", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(output_dir / "performance_comparison.png", dpi=160, bbox_inches="tight")
    plt.close(fig)
