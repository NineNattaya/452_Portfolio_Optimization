"""Save portfolio CSV tables and comparison figures."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def build_performance_ranking(metrics: pd.DataFrame) -> pd.DataFrame:
    """Rank strategies by annualized test return and retain risk context."""
    if metrics.empty:
        raise ValueError("Performance ranking requires at least one strategy.")
    required_columns = {
        "dataset",
        "dataset_name",
        "strategy",
        "test_start",
        "test_end",
        "test_months",
        "cumulative_return",
        "annualized_return",
        "annualized_volatility",
        "sharpe_ratio",
        "maximum_drawdown",
    }
    missing_columns = required_columns - set(metrics.columns)
    if missing_columns:
        raise ValueError(
            f"Performance metrics are missing columns: {sorted(missing_columns)}"
        )

    ranking = metrics.copy()
    ranking["rank"] = (
        ranking["annualized_return"]
        .round(10)
        .rank(method="dense", ascending=False)
        .astype(int)
    )
    ranking["cumulative_return_pct"] = ranking["cumulative_return"] * 100.0
    ranking["annualized_return_pct"] = ranking["annualized_return"] * 100.0
    ranking["annualized_volatility_pct"] = (
        ranking["annualized_volatility"] * 100.0
    )
    ranking["maximum_drawdown_pct"] = ranking["maximum_drawdown"] * 100.0
    ranking = ranking.sort_values(
        ["rank", "strategy"], kind="stable"
    ).reset_index(drop=True)
    rank_counts = ranking["rank"].value_counts()

    def ranking_reason(row: pd.Series) -> str:
        annualized_return = row["annualized_return_pct"]
        if row["rank"] == 1:
            rank_label = "อันดับ 1 ร่วม" if rank_counts.loc[1] > 1 else "อันดับ 1"
            sharpe = (
                f"{row['sharpe_ratio']:.2f}"
                if pd.notna(row["sharpe_ratio"])
                else "คำนวณไม่ได้"
            )
            return (
                f"{rank_label} ตามผลตอบแทนต่อปี ({annualized_return:.2f}%). "
                f"ความเสี่ยงประกอบ: ความผันผวน "
                f"{row['annualized_volatility_pct']:.2f}%, Sharpe {sharpe}, "
                f"ขาดทุนสูงสุด {row['maximum_drawdown_pct']:.2f}%; "
                "อันดับนี้ไม่ได้หมายถึงความเสี่ยงต่ำสุด"
            )
        return (
            f"อันดับ {row['rank']} ตามผลตอบแทนต่อปี "
            f"({annualized_return:.2f}%)"
        )

    ranking["ranking_reason"] = ranking.apply(ranking_reason, axis=1)
    output_columns = [
        "dataset",
        "dataset_name",
        "rank",
        "strategy",
        "test_start",
        "test_end",
        "test_months",
        "cumulative_return_pct",
        "annualized_return_pct",
        "annualized_volatility_pct",
        "sharpe_ratio",
        "maximum_drawdown_pct",
        "ranking_reason",
    ]
    result = ranking[output_columns].copy()
    rounded_columns = [
        "cumulative_return_pct",
        "annualized_return_pct",
        "annualized_volatility_pct",
        "maximum_drawdown_pct",
        "sharpe_ratio",
    ]
    result[rounded_columns] = result[rounded_columns].round(2)
    return result


def save_performance_ranking_figure(
    ranking: pd.DataFrame,
    output_path: Path,
) -> None:
    """Plot annualized test returns from highest to lowest."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plot_data = ranking.sort_values(
        ["annualized_return_pct", "strategy"],
        ascending=[True, False],
        kind="stable",
    )
    strategy_labels = [
        f"{rank}. {strategy}"
        for rank, strategy in zip(plot_data["rank"], plot_data["strategy"])
    ]
    colors = [
        "#d4a017" if rank == 1 else "#2563eb"
        for rank in plot_data["rank"]
    ]
    fig, axis = plt.subplots(figsize=(12, max(5, len(plot_data) * 0.75)))
    bars = axis.barh(
        strategy_labels,
        plot_data["annualized_return_pct"],
        color=colors,
    )
    values = plot_data["annualized_return_pct"].to_numpy(dtype=float)
    left = min(0.0, float(values.min()))
    right = max(0.0, float(values.max()))
    padding = max(right - left, 1.0) * 0.025
    axis.set_xlim(left - padding * 2, right + padding * 5)
    for bar, value in zip(bars, values):
        label_x = value + padding if value >= 0 else value - padding
        axis.text(
            label_x,
            bar.get_y() + bar.get_height() / 2,
            f"{value:.2f}%",
            va="center",
            ha="left" if value >= 0 else "right",
        )
    axis.axvline(0.0, color="black", linewidth=0.8)
    axis.set_title(
        f"{ranking['dataset_name'].iloc[0]}: Ranked Annualized Test Returns",
        fontweight="bold",
    )
    axis.set_xlabel("Annualized return (%) — walk-forward test")
    axis.set_ylabel("Strategy rank")
    axis.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)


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
