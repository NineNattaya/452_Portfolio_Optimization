"""Save portfolio CSV tables and comparison figures."""

from __future__ import annotations

from html import escape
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


def save_benchmark_figures(
    equity_curve: pd.DataFrame,
    drawdowns: pd.DataFrame,
    output_dir: Path,
) -> None:
    """Save benchmark-only equity and drawdown plots."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    equity_curve.plot(ax=axes[0], linewidth=1.8, legend=False)
    axes[0].set_title("Equal Weight Benchmark: Walk-Forward Equity")
    axes[0].set_ylabel("Growth of 1 THB")
    axes[0].set_xlabel("Test month")
    axes[0].grid(alpha=0.3)

    drawdowns.plot(ax=axes[1], linewidth=1.5, legend=False)
    axes[1].set_title("Equal Weight Benchmark: Drawdown")
    axes[1].set_ylabel("Drawdown")
    axes[1].set_xlabel("Test month")
    axes[1].grid(alpha=0.3)

    fig.tight_layout()
    fig.savefig(output_dir / "benchmark_performance.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def generate_portfolio_dashboard(reports_dir: Path) -> Path:
    """Generate an offline HTML dashboard for model and benchmark reports."""
    dataset_sections: list[str] = []
    dataset_tabs: list[str] = []

    def format_metrics_table(metrics: pd.DataFrame) -> str:
        rows: list[str] = []
        for row in metrics.itertuples(index=False):
            rows.append(
                "<tr>"
                f"<td>{escape(str(row.strategy))}</td>"
                f"<td>{row.cumulative_return * 100:.2f}%</td>"
                f"<td>{row.annualized_return * 100:.2f}%</td>"
                f"<td>{row.annualized_volatility * 100:.2f}%</td>"
                f"<td>{row.sharpe_ratio:.2f}</td>"
                f"<td>{row.maximum_drawdown * 100:.2f}%</td>"
                "</tr>"
            )
        return (
            "<table><thead><tr>"
            "<th>กลยุทธ์</th><th>ผลตอบแทนสะสม</th><th>ต่อปี</th>"
            "<th>ความผันผวนต่อปี</th><th>Sharpe</th><th>ขาดทุนสูงสุด</th>"
            "</tr></thead><tbody>"
            + "".join(rows)
            + "</tbody></table>"
        )

    for dataset_key in ("a", "b"):
        dataset_dir = reports_dir / f"dataset_{dataset_key}"
        model_metrics_path = dataset_dir / "model_comparison.csv"
        benchmark_metrics_path = dataset_dir / "benchmark_performance_metrics.csv"
        if not model_metrics_path.is_file():
            continue

        model_metrics = pd.read_csv(model_metrics_path)
        if model_metrics.empty:
            continue
        benchmark_metrics = (
            pd.read_csv(benchmark_metrics_path)
            if benchmark_metrics_path.is_file()
            else pd.DataFrame()
        )
        dataset_name = str(model_metrics["dataset_name"].iloc[0])
        test_start = str(model_metrics["test_start"].iloc[0])
        test_end = str(model_metrics["test_end"].iloc[0])
        test_months = int(model_metrics["test_months"].iloc[0])
        tab_id = f"dataset-{dataset_key}"
        tab_label = f"Dataset {dataset_key.upper()}"
        hidden_attribute = "" if not dataset_sections else " hidden"

        dataset_tabs.append(
            f'<button type="button" data-dataset="{tab_id}" '
            f'aria-controls="{tab_id}" aria-pressed="'
            f'{"true" if not dataset_sections else "false"}">'
            f"{tab_label}</button>"
        )

        model_chart_names = (
            ("performance_comparison.png", "เปรียบเทียบตัวชี้วัดโมเดล"),
            ("cumulative_return.png", "ผลตอบแทนสะสมของโมเดล"),
            ("drawdown.png", "Drawdown ของโมเดล"),
            ("performance_ranking.png", "อันดับผลตอบแทนต่อปีของโมเดล"),
            ("portfolio_allocation.png", "น้ำหนักพอร์ตของโมเดล"),
        )
        model_charts = "".join(
            f'<figure><img src="dataset_{dataset_key}/{filename}" '
            f'alt="{escape(title)}"><figcaption>{escape(title)}</figcaption></figure>'
            for filename, title in model_chart_names
            if (dataset_dir / filename).is_file()
        )
        benchmark_charts = "".join(
            f'<figure><img src="dataset_{dataset_key}/{filename}" '
            f'alt="{escape(title)}"><figcaption>{escape(title)}</figcaption></figure>'
            for filename, title in (
                ("benchmark_performance.png", "ผลตอบแทนและ Drawdown ของ Benchmark"),
                ("benchmark_portfolio_allocation.png", "น้ำหนัก Benchmark"),
            )
            if (dataset_dir / filename).is_file()
        )
        benchmark_table = (
            format_metrics_table(benchmark_metrics)
            if not benchmark_metrics.empty
            else "<p>ยังไม่มีผล benchmark สำหรับชุดข้อมูลนี้</p>"
        )
        dataset_sections.append(
            f'<section class="dataset-panel"{hidden_attribute} id="{tab_id}">'
            f"<h2>{escape(tab_label)} — {escape(dataset_name)}</h2>"
            f'<p class="meta">ช่วงทดสอบ {escape(test_start)} ถึง '
            f'{escape(test_end)} ({test_months} เดือน)</p>'
            "<section><h3>ผลโมเดล</h3>"
            f"{format_metrics_table(model_metrics)}"
            f'<p><a href="dataset_{dataset_key}/model_comparison.csv">'
            "เปิดไฟล์ผลเปรียบเทียบโมเดล (CSV)</a></p>"
            f'<div class="charts">{model_charts}</div></section>'
            '<section class="benchmark"><h3>Benchmark (แยกจากโมเดล)</h3>'
            f"{benchmark_table}"
            f'<p><a href="dataset_{dataset_key}/benchmark_performance_metrics.csv">'
            "เปิดไฟล์ผล benchmark (CSV)</a></p>"
            f'<div class="charts">{benchmark_charts}</div></section></section>'
        )

    if not dataset_sections:
        raise ValueError(f"No portfolio model reports were found in {reports_dir}.")

    html = f"""<!doctype html>
<html lang="th">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Portfolio Optimization Results</title>
<style>
  :root {{ color-scheme: light; font-family: "Segoe UI", sans-serif; color: #172033; background: #f3f6fb; }}
  body {{ margin: 0; }}
  header {{ padding: 22px max(20px, calc((100% - 1440px) / 2)); background: #10243b; color: white; }}
  header h1 {{ margin: 0 0 6px; font-size: 1.6rem; }}
  header p {{ margin: 0; color: #cbd5e1; }}
  nav {{ display: flex; gap: 8px; margin-top: 16px; }}
  button {{ border: 1px solid #53677d; border-radius: 6px; padding: 8px 14px; background: #213b56; color: white; cursor: pointer; }}
  button[aria-pressed="true"] {{ background: #38bdf8; color: #10243b; border-color: #38bdf8; font-weight: 700; }}
  button:focus-visible, a:focus-visible {{ outline: 3px solid #f59e0b; outline-offset: 2px; }}
  main {{ max-width: 1440px; margin: auto; padding: 22px; }}
  section section {{ margin-top: 22px; }}
  h2 {{ margin: 0; }} h3 {{ margin: 0 0 12px; }}
  .meta {{ color: #526174; }}
  .dataset-panel, .benchmark {{ background: white; border: 1px solid #dce3ed; border-radius: 10px; padding: 20px; }}
  .benchmark {{ border-left: 5px solid #f59e0b; margin-top: 28px; }}
  table {{ border-collapse: collapse; width: 100%; margin-top: 12px; }}
  th, td {{ border-bottom: 1px solid #e3e8ef; padding: 10px; text-align: right; white-space: nowrap; }}
  th:first-child, td:first-child {{ text-align: left; }}
  th {{ background: #f1f5f9; }}
  a {{ color: #075985; }}
  .charts {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 16px; margin-top: 18px; }}
  figure {{ margin: 0; border: 1px solid #dce3ed; border-radius: 8px; padding: 10px; }}
  img {{ width: 100%; height: auto; display: block; }}
  figcaption {{ padding: 8px 2px 2px; font-weight: 600; }}
  @media (max-width: 600px) {{ main {{ padding: 12px; }} .dataset-panel {{ padding: 12px; }} .charts {{ grid-template-columns: 1fr; }} table {{ font-size: 0.8rem; }} th, td {{ padding: 7px 5px; }} }}
</style>
</head>
<body>
<header>
  <h1>Portfolio Optimization — ผลการทดสอบ</h1>
  <p>ผล Walk-forward test แยกผลโมเดลออกจาก Equal Weight Benchmark</p>
  <nav aria-label="เลือกชุดข้อมูล">{''.join(dataset_tabs)}</nav>
</header>
<main>{''.join(dataset_sections)}</main>
<script>
  const tabs = document.querySelectorAll("[data-dataset]");
  tabs.forEach((tab) => tab.addEventListener("click", () => {{
    tabs.forEach((item) => {{
      const selected = item === tab;
      item.setAttribute("aria-pressed", String(selected));
      document.getElementById(item.dataset.dataset).hidden = !selected;
    }});
  }}));
</script>
</body>
</html>
"""
    dashboard_path = reports_dir / "dashboard.html"
    dashboard_path.write_text(html, encoding="utf-8")
    return dashboard_path
