"""Run walk-forward backtests for all current models and Equal Weight (1/N).

Uses the exact same model implementations and formulas as src/portfolio.py
(clipped to 2016-12-01..2026-12-01 via src/data.py):
- Walk-forward train window: 36 months (no look-ahead: weights at month t use R[t-36:t])
- Rebalance: every 3 months (matching proposal Section 6.1)
- Constraints: long-only (0 <= w <= 1, sum(w) = 1), 15 bps transaction cost
- Dynamic Dataset B: include assets after 12 observed monthly returns; no zero filling
- Risk-free rate: RF from src/analysis.py (2%/year)

Outputs:
- reports/models/README.md
- reports/models/dataset_a/  (CSVs + 4 PNG charts)
- reports/models/dataset_b/  (fixed 5-fund common-period report)
- reports/models/dataset_b_dynamic/  (expanding-universe report)

Run from repository root:
    python research/run_datasets.py
"""
from __future__ import annotations

import pathlib
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.analysis import RF, metrics  # noqa: E402
from src.data import END_DATE, START_DATE, load, monthly_expanding  # noqa: E402
from src import portfolio as P  # noqa: E402
from src.portfolio import CRITERIA, weights  # noqa: E402

DATASET_A = [
    "MSFT", "AAPL", "NVDA", "GOOGL", "AMZN", "META", "TSM", "AVGO",
    "JNJ", "SHV", "TLT", "SCB_SP500", "SCB_SET50", "KT_GOLD",
]
DATASET_B = [
    "KT_PIF_A", "KT_BOND", "PVDKTFIX_1Y3Y", "PVDKTSS", "KT_GEQ_A",
]

MODELS = list(P.ALL)
# Representatives selected by the existing Dataset A validation score, not its reused holdout.
# Keep the full set in CSV research outputs; use this smaller set in report figures/tables.
REPORT_MODELS = ["markowitz", "black_litterman_shrink", "risk_parity", "hrp", "equal_weight"]
REPORT_MODEL_NOTE = (
    "Figures show one representative per model family (Markowitz, Black–Litterman, "
    "Risk Parity, HRP) plus Equal Weight; full variant results remain in CSV files."
)
MODEL_LABELS = {
    "markowitz": "Markowitz (Max Sharpe)",
    "black_litterman": "Black-Litterman",
    "risk_parity": "Risk Parity (ERC)",
    "hrp": "HRP",
    "equal_weight": "Equal Weight (1/N)",
    "markowitz_minvol": "Markowitz MinVol",
    "markowitz_robust": "Markowitz Robust",
    "black_litterman_robust": "Black-Litterman Robust",
    "black_litterman_shrink": "Black-Litterman Shrinkage + Adaptive Omega",
    "risk_parity_ewma": "Risk Parity EWMA",
    "hrp_average": "HRP Average Linkage",
}
MODEL_COLORS = {
    "markowitz": "#2563eb",
    "black_litterman": "#7c3aed",
    "risk_parity": "#16a34a",
    "hrp": "#f59e0b",
    "equal_weight": "#6b7280",
    "markowitz_minvol": "#0891b2",
    "markowitz_robust": "#0f766e",
    "black_litterman_robust": "#c026d3",
    "black_litterman_shrink": "#db2777",
    "risk_parity_ewma": "#65a30d",
    "hrp_average": "#ea580c",
}

WINDOW_A = 60  # 5 years train / 5 years test (60/60) for 14-asset Dataset A
WINDOW_B = 36  # 3 years train / ~2.4 years test (36/29) for 5-asset Dataset B
HOLDOUT_MONTHS_A = 24  # Final 24 months; previously inspected, so exploratory/reused holdout
REBALANCE = 3
COST_BPS = 15.0
MIN_HISTORY_DYNAMIC = 12
OUT_DIR = ROOT / "reports" / "models"

plt.rcParams.update({
    "figure.dpi": 150,
    "savefig.bbox": "tight",
    "font.size": 9,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def monthly_with_base(symbols: list[str]) -> pd.DataFrame:
    """Monthly THB returns (2016-12-01 base for assets starting at START_DATE, complete months only)."""
    px_all, _ = load()
    px = {s: px_all[s].loc[START_DATE:END_DATE].dropna() for s in symbols}
    min_last = min(x.index[-1] for x in px.values())
    p_end = min_last if min_last.is_month_end else (min_last - pd.offsets.MonthEnd(1))
    m_px = pd.DataFrame({s: px[s].resample("ME").last() for s in symbols}).loc[START_DATE:p_end]

    base_vals = {
        s: float(px[s].iloc[0]) if (not px[s].empty and px[s].index[0] <= START_DATE + pd.Timedelta(days=5)) else np.nan
        for s in symbols
    }
    base_row = pd.DataFrame([base_vals], index=[START_DATE])
    m_px = pd.concat([base_row, m_px]).sort_index()
    m_px = m_px[~m_px.index.duplicated(keep="last")]
    return m_px.pct_change(fill_method=None).iloc[1:].dropna()


def run_walk_forward(R: pd.DataFrame, symbols: list[str], window: int) -> tuple[pd.DataFrame, dict[str, pd.DataFrame], dict[str, str], pd.DataFrame]:
    ret_dict: dict[str, pd.Series] = {}
    w_hist: dict[str, pd.DataFrame] = {}
    errors: dict[str, str] = {}
    metric_rows: list[dict] = []

    for m in MODELS:
        out = []
        W = {}
        held = np.zeros(len(symbols))
        try:
            for k, t in enumerate(range(window, len(R))):
                cost = 0.0
                if k % REBALANCE == 0:
                    w = weights(R.iloc[t - window:t], m, rf=RF, previous=held,
                                cost_bps=COST_BPS, rebalance=REBALANCE)
                    cost = float(np.abs(w - held).sum() * COST_BPS / 1e4)
                    held = w
                    W[R.index[t]] = w
                x = R.iloc[t].values
                p = float(held @ x)
                out.append((1.0 - cost) * (1.0 + p) - 1.0)
                held = held * (1.0 + x) / (1.0 + p)
        except RuntimeError as e:
            errors[m] = str(e)
            continue

        s_ret = pd.Series(out, index=R.index[window:], name=m)
        df_w = pd.DataFrame(W, index=symbols).T
        ret_dict[m] = s_ret
        w_hist[m] = df_w

        mt = metrics(s_ret, 12, RF)
        avg_to = P.average_turnover(df_w)
        metric_rows.append({
            "model": m,
            "test_months": len(s_ret),
            "annual_return_pct": float(mt["annual_return"]) * 100.0,
            "annual_vol_pct": float(mt["annual_vol"]) * 100.0,
            "sharpe": float(mt["sharpe"]),
            "sortino": float(mt["sortino"]),
            "max_drawdown_pct": float(mt["max_drawdown"]) * 100.0,
            "var95_pct": float(mt["var95"]) * 100.0,
            "es95_pct": float(mt["es95"]) * 100.0,
            "cumulative_pct": float(mt["cumulative"]) * 100.0,
            "avg_turnover_pct": avg_to * 100.0,
        })

    D = pd.DataFrame(ret_dict)
    M = pd.DataFrame(metric_rows).set_index("model")
    return D, w_hist, errors, M


def run_dataset(slug: str, title: str, symbols: list[str], window: int) -> dict:
    folder = OUT_DIR / slug
    folder.mkdir(parents=True, exist_ok=True)

    R = monthly_with_base(symbols)
    D, w_hist, errors, M = run_walk_forward(R, symbols, window)

    equity = (1.0 + D).cumprod()
    peak = np.maximum(equity.cummax(), 1.0)
    dd = equity / peak - 1.0

    # Save CSVs
    R.to_csv(folder / "input_returns_monthly.csv", encoding="utf-8-sig")
    D.to_csv(folder / "monthly_returns.csv", encoding="utf-8-sig")
    equity.to_csv(folder / "equity_curve.csv", encoding="utf-8-sig")
    dd.to_csv(folder / "drawdown.csv", encoding="utf-8-sig")
    M.to_csv(folder / "performance_metrics.csv", encoding="utf-8-sig")

    latest_w = {}
    for m, df_w in w_hist.items():
        df_w.to_csv(folder / f"rebalance_weights_{m}.csv", encoding="utf-8-sig")
        latest_w[m] = df_w.iloc[-1]
    latest_df = pd.DataFrame(latest_w)
    latest_df.to_csv(folder / "latest_weights.csv", encoding="utf-8-sig")

    # 1. Cumulative Return
    fig, ax = plt.subplots(figsize=(10, 5.5))
    for m in [model for model in REPORT_MODELS if model in D.columns]:
        ax.plot(equity.index, (equity[m] - 1.0) * 100.0, label=MODEL_LABELS[m], color=MODEL_COLORS[m], linewidth=1.6)
    ax.axhline(0, color="#111827", linewidth=0.7, linestyle="--")
    ax.set_title(f"{title} — Walk-forward Cumulative Return (THB, Rf=2%, Rebal 3M)\n"
                 f"Test: {D.index[0].date()} to {D.index[-1].date()} ({len(D)} months)")
    ax.set_ylabel("Cumulative Return (%)")
    ax.set_xlabel("Date")
    ax.legend(frameon=True, fontsize=8)
    plt.savefig(folder / "cumulative_return.png")
    plt.close(fig)

    # 2. Drawdown
    fig, ax = plt.subplots(figsize=(10, 5))
    for m in [model for model in REPORT_MODELS if model in D.columns]:
        ax.plot(dd.index, dd[m] * 100.0, label=MODEL_LABELS[m], color=MODEL_COLORS[m], linewidth=1.4)
    ax.set_title(f"{title} — Drawdown (%)\nTest: {D.index[0].date()} to {D.index[-1].date()} ({len(D)} months)")
    ax.set_ylabel("Drawdown (%)")
    ax.set_xlabel("Date")
    ax.legend(frameon=True, fontsize=8)
    plt.savefig(folder / "drawdown.png")
    plt.close(fig)

    # 3. Latest Allocation (stacked horizontal bar)
    fig, ax = plt.subplots(figsize=(10, 5))
    plot_w = latest_df.reindex(columns=REPORT_MODELS).T * 100.0
    plot_w.index = [MODEL_LABELS.get(i, i) for i in plot_w.index]
    plot_w.plot(kind="barh", stacked=True, ax=ax, colormap="tab20", edgecolor="white", linewidth=0.4)
    ax.set_xlabel("Weight (%)")
    ax.set_xlim(0, 100)
    ax.set_title(f"{title} — Latest Rebalance Weights ({latest_df.index.name or D.index[-1].date()})")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=7.5, frameon=False)
    plt.savefig(folder / "latest_allocation.png")
    plt.close(fig)

    # 4. Metrics Comparison (2x2 bars)
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5))
    panels = [
        ("annual_return_pct", "Annualized Return (%)", axes[0, 0]),
        ("annual_vol_pct", "Annualized Volatility (%)", axes[0, 1]),
        ("sharpe", "Sharpe Ratio (Rf = 2%)", axes[1, 0]),
        ("max_drawdown_pct", "Max Drawdown (%)", axes[1, 1]),
    ]
    for col, ylabel, ax in panels:
        vals = M.reindex(REPORT_MODELS)[col].dropna()
        labels = [MODEL_LABELS.get(i, i).replace(" (Max Sharpe)", "").replace(" (ERC)", "") for i in vals.index]
        colors = [MODEL_COLORS[i] for i in vals.index]
        bars = ax.bar(labels, vals.values, color=colors)
        ax.set_title(ylabel)
        ax.tick_params(axis="x", rotation=20, labelsize=8)
        ax.axhline(0, color="#111827", linewidth=0.7)
        for b, v in zip(bars, vals.values):
            va = "bottom" if v >= 0 else "top"
            ax.text(b.get_x() + b.get_width() / 2, v, f"{v:.3f}", ha="center", va=va, fontsize=7.5)
    fig.suptitle(f"{title} — Out-of-Sample Walk-forward Metrics", fontsize=12, y=1.01)
    plt.tight_layout()
    plt.savefig(folder / "metrics_comparison.png")
    plt.close(fig)
    plot_dynamic_small_multiples(equity, dd, folder, title)

    return dict(
        slug=slug,
        title=title,
        n_assets=len(symbols),
        assets=symbols,
        window=window,
        data_period=(str(R.index[0].date()), str(R.index[-1].date())),
        data_months=len(R),
        test_period=(str(D.index[0].date()), str(D.index[-1].date())),
        test_months=len(D),
        metrics=M,
        errors=errors,
    )


def plot_dynamic_small_multiples(
    equity: pd.DataFrame,
    drawdown: pd.DataFrame,
    folder: pathlib.Path,
    title_prefix: str,
) -> None:
    """Show each strategy against Equal Weight in its own panel to reduce line overlap."""
    models = [model for model in REPORT_MODELS if model in equity.columns]
    benchmark = "equal_weight"
    ncols = 3
    nrows = int(np.ceil(len(models) / ncols))
    for frame, filename, title, scale, baseline in (
        (equity, "cumulative_return_small_multiples.png", "Cumulative Return (%)", 100.0, 1.0),
        (drawdown, "drawdown_small_multiples.png", "Drawdown (%)", 100.0, 0.0),
    ):
        fig, axes = plt.subplots(nrows, ncols, figsize=(15, 3.3 * nrows), sharex=True)
        flat_axes = np.asarray(axes).reshape(-1)
        for ax, model in zip(flat_axes, models):
            series = (frame[model].dropna() - baseline) * scale
            ax.plot(series.index, series, color=MODEL_COLORS[model], linewidth=1.8)
            if benchmark in frame.columns and model != benchmark:
                reference = (frame[benchmark].reindex(series.index).dropna() - baseline) * scale
                ax.plot(reference.index, reference, color="#374151", linewidth=1.2,
                        linestyle="--", alpha=.85)
            ax.set_title(MODEL_LABELS[model], fontsize=9)
            ax.grid(True, alpha=.22)
            ax.axhline(0, color="#64748b", linewidth=.7)
            ax.tick_params(axis="x", labelrotation=25, labelsize=7)
            ax.tick_params(axis="y", labelsize=7)
        for ax in flat_axes[len(models):]:
            ax.set_visible(False)
        fig.suptitle(f"{title_prefix} · {title} | dashed = Equal Weight benchmark", fontsize=13)
        fig.tight_layout(rect=(0, 0, 1, .97))
        fig.savefig(folder / filename, dpi=170)
        plt.close(fig)


def run_dynamic_cost_sensitivity(R: pd.DataFrame, folder: pathlib.Path) -> pd.DataFrame:
    """Re-run the same point-in-time strategy set under alternative trading-cost assumptions."""
    rows = []
    for cost_bps in (0.0, 15.0, 30.0, 50.0):
        sample = P.dynamic_universe_backtest(
            R, models=MODELS, window=WINDOW_B, min_history=MIN_HISTORY_DYNAMIC,
            min_assets=2, cost_bps=cost_bps, rf=RF, rebalance=REBALANCE,
        )
        for model, series in sample["returns"].items():
            summary = metrics(series.dropna(), 12, RF)
            rows.append({
                "cost_bps": cost_bps,
                "model": model,
                "test_start": series.first_valid_index(),
                "test_end": series.last_valid_index(),
                "test_months": int(series.notna().sum()),
                "annual_return_pct": float(summary["annual_return"]) * 100,
                "annual_vol_pct": float(summary["annual_vol"]) * 100,
                "sharpe": float(summary["sharpe"]),
                "max_drawdown_pct": float(summary["max_drawdown"]) * 100,
                "avg_turnover_pct": P.average_turnover(sample["weights"][model]) * 100,
                "error": sample["errors"].get(model, ""),
            })
    result = pd.DataFrame(rows)
    result.to_csv(folder / "cost_sensitivity.csv", index=False, encoding="utf-8-sig")

    metrics_to_plot = (
        ("annual_return_pct", "Annualized return (%)"),
        ("sharpe", "Sharpe ratio (Rf = 2%)"),
    )
    fig, axes = plt.subplots(1, 2, figsize=(14, max(5, .42 * len(REPORT_MODELS))), constrained_layout=True)
    costs = sorted(result["cost_bps"].unique())
    for ax, (metric, title) in zip(axes, metrics_to_plot):
        matrix = result.pivot(index="model", columns="cost_bps", values=metric).reindex(REPORT_MODELS)
        image = ax.imshow(matrix.to_numpy(), aspect="auto", cmap="RdYlGn")
        ax.set_xticks(range(len(costs)), [f"{v:g}" for v in costs])
        ax.set_yticks(range(len(REPORT_MODELS)), [MODEL_LABELS[m] for m in REPORT_MODELS], fontsize=8)
        ax.set_xlabel("Transaction cost (bps per traded value)")
        ax.set_title(title)
        for i in range(matrix.shape[0]):
            for j in range(matrix.shape[1]):
                ax.text(j, i, f"{matrix.iloc[i, j]:.2f}", ha="center", va="center", fontsize=7)
        fig.colorbar(image, ax=ax, shrink=.8)
    fig.suptitle("Dynamic universe · transaction-cost sensitivity (scenario analysis, not a fresh holdout)")
    fig.savefig(folder / "cost_sensitivity.png", dpi=170)
    plt.close(fig)
    return result


def run_dynamic_funds(min_history: int = MIN_HISTORY_DYNAMIC) -> dict:
    """Backtest the CMU/KTAM funds with assets entering only after a live minimum history."""
    slug = "dataset_b_dynamic"
    folder = OUT_DIR / slug
    folder.mkdir(parents=True, exist_ok=True)
    R = monthly_expanding(DATASET_B)
    result = P.dynamic_universe_backtest(
        R, models=MODELS, window=WINDOW_B, min_history=min_history, min_assets=2,
        cost_bps=COST_BPS, rf=RF, rebalance=REBALANCE,
    )
    D = result["returns"]
    if D.empty:
        raise RuntimeError(f"Dynamic-universe backtest produced no results: {result['errors']}")
    equity = (1.0 + D).cumprod()
    peak = np.maximum(equity.cummax(), 1.0)
    drawdown = equity / peak - 1.0
    metrics_rows = []
    for model in D:
        x = metrics(D[model].dropna(), 12, RF)
        W = result["weights"][model]
        metrics_rows.append({
            "model": model, "test_months": int(D[model].notna().sum()),
            "annual_return_pct": float(x["annual_return"])*100,
            "annual_vol_pct": float(x["annual_vol"])*100,
            "sharpe": float(x["sharpe"]), "sortino": float(x["sortino"]),
            "max_drawdown_pct": float(x["max_drawdown"])*100,
            "var95_pct": float(x["var95"])*100, "es95_pct": float(x["es95"])*100,
            "cumulative_pct": float(x["cumulative"])*100,
            "avg_turnover_pct": P.average_turnover(W)*100,
        })
    M = pd.DataFrame(metrics_rows).set_index("model")
    R.to_csv(folder / "input_returns_monthly.csv", encoding="utf-8-sig")
    D.to_csv(folder / "monthly_returns.csv", encoding="utf-8-sig")
    equity.to_csv(folder / "equity_curve.csv", encoding="utf-8-sig")
    drawdown.to_csv(folder / "drawdown.csv", encoding="utf-8-sig")
    M.to_csv(folder / "performance_metrics.csv", encoding="utf-8-sig")
    result["universe"].to_csv(folder / "universe_by_month.csv", index=False, encoding="utf-8-sig")
    (folder / "fallbacks.json").write_text(json.dumps(result["fallbacks"], indent=2), encoding="utf-8")
    first_active = result["universe"].groupby("asset_count").agg(first_date=("date", "min"), last_date=("date", "max"), months=("date", "nunique"))
    first_active.to_csv(folder / "universe_schedule.csv", encoding="utf-8-sig")
    for model, frame in result["weights"].items():
        frame.to_csv(folder / f"rebalance_weights_{model}.csv", encoding="utf-8-sig")
    latest_weights = pd.DataFrame({model: frame.iloc[-1] for model, frame in result["weights"].items()})
    latest_weights.to_csv(folder / "latest_weights.csv", encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(12, 6))
    for model in [name for name in REPORT_MODELS if name in D.columns]:
        ax.plot(equity.index, (equity[model]-1)*100, label=MODEL_LABELS[model], color=MODEL_COLORS[model], linewidth=1.5)
    ax.axhline(0, color="#111827", linewidth=.7, linestyle="--")
    ax.set_title(f"Dynamic expanding universe — {len(DATASET_B)} funds | min history {min_history} months\n"
                 f"{D.index[0].date()} to {D.index[-1].date()} | {COST_BPS:.0f} bps per trade | Rf={RF*100:.1f}%")
    ax.set_ylabel("Cumulative return (%)"); ax.set_xlabel("Date")
    ax.legend(frameon=True, fontsize=7, ncol=2); fig.tight_layout()
    fig.savefig(folder / "cumulative_return.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(12, 6))
    for model in [name for name in REPORT_MODELS if name in drawdown.columns]:
        ax.plot(drawdown.index, drawdown[model]*100, label=MODEL_LABELS[model], color=MODEL_COLORS[model], linewidth=1.4)
    ax.set_title("Dynamic expanding universe — Drawdown")
    ax.set_ylabel("Drawdown (%)"); ax.set_xlabel("Date")
    ax.legend(frameon=True, fontsize=7, ncol=2); fig.tight_layout()
    fig.savefig(folder / "drawdown.png"); plt.close(fig)
    plot_dynamic_small_multiples(equity, drawdown, folder, "Dataset B — Dynamic Expanding Universe")
    cost_sensitivity = run_dynamic_cost_sensitivity(R, folder)

    for column, title, filename in (
        ("annual_return_pct", "Annualized Return (%)", "annual_return_comparison.png"),
        ("annual_vol_pct", "Annualized Volatility (%)", "annual_vol_comparison.png"),
        ("sharpe", "Sharpe Ratio", "sharpe_comparison.png"),
        ("max_drawdown_pct", "Maximum Drawdown (%)", "max_drawdown_comparison.png"),
        ("avg_turnover_pct", "Average Turnover (%)", "turnover_comparison.png"),
    ):
        fig, ax = plt.subplots(figsize=(13, 5))
        report_metrics = M.reindex(REPORT_MODELS).dropna(subset=[column])
        ax.bar([MODEL_LABELS[m] for m in report_metrics.index], report_metrics[column], color=[MODEL_COLORS[m] for m in report_metrics.index])
        ax.set_title(title); ax.tick_params(axis="x", labelrotation=30, labelsize=8)
        ax.axhline(0, color="#111827", linewidth=.7); fig.tight_layout()
        fig.savefig(folder / filename); plt.close(fig)

    sensitivity_rows = []
    for history in (12, 24, 36):
        sample = P.dynamic_universe_backtest(
            R, models=MODELS, window=WINDOW_B, min_history=history, min_assets=2,
            cost_bps=COST_BPS, rf=RF, rebalance=REBALANCE,
        )
        for model in sample["returns"]:
            summary = metrics(sample["returns"][model].dropna(), 12, RF)
            sensitivity_rows.append({"min_history_months": history, "model": model,
                "test_start": sample["returns"][model].first_valid_index(),
                "test_end": sample["returns"][model].last_valid_index(),
                "test_months": int(sample["returns"][model].notna().sum()),
                "annual_return_pct": float(summary["annual_return"])*100,
                "annual_vol_pct": float(summary["annual_vol"])*100,
                "sharpe": float(summary["sharpe"]),
                "max_drawdown_pct": float(summary["max_drawdown"])*100,
                "avg_turnover_pct": P.average_turnover(sample["weights"][model])*100,
                "errors": sample["errors"].get(model, "")})
    pd.DataFrame(sensitivity_rows).to_csv(folder / "minimum_history_sensitivity.csv", index=False, encoding="utf-8-sig")
    return {"slug": slug, "title": "Dataset B — Dynamic Expanding Universe", "assets": DATASET_B,
            "min_history": min_history, "data_period": (str(R.index.min().date()), str(R.index.max().date())),
            "test_period": (str(D.index[0].date()), str(D.index[-1].date())), "test_months": len(D),
            "metrics": M, "errors": result["errors"], "fallbacks": result["fallbacks"],
            "universe_schedule": first_active, "cost_sensitivity": cost_sensitivity}


def fmt_table(df: pd.DataFrame) -> str:
    d = df.copy()
    numeric = d.select_dtypes(include=[np.number]).columns
    d[numeric] = d[numeric].round(3)
    d = d.reset_index()
    cols = list(d.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, r in d.iterrows():
        lines.append("| " + " | ".join(f"{v:.3f}" if isinstance(v, (float, np.floating)) else str(v) for v in r.values) + " |")
    return "\n".join(lines)


def write_summary_readme(res_a: dict, res_b: dict, res_dynamic: dict, hold_a: dict) -> None:
    def fixed_block(r: dict) -> str:
        err_txt = f"\n> โมเดลที่คำนวณไม่สำเร็จ: `{r['errors']}`\n" if r["errors"] else ""
        report_metrics = r["metrics"].reindex(REPORT_MODELS).dropna(how="all")
        return f"""## {r['title']} (`{r['slug']}/`)
- **จำนวนสินทรัพย์:** {r['n_assets']} ตัว — `{', '.join(r['assets'])}`
- **ช่วงข้อมูลร่วม:** `{r['data_period'][0]}` → `{r['data_period'][1]}` ({r['data_months']} เดือน)
- **ช่วงทดสอบ:** `{r['test_period'][0]}` → `{r['test_period'][1]}` ({r['test_months']} เดือน; train {r['window']} เดือน)
{err_txt}
{fmt_table(report_metrics[['annual_return_pct', 'annual_vol_pct', 'sharpe', 'sortino', 'max_drawdown_pct', 'cumulative_pct', 'avg_turnover_pct']])}

กราฟ: `cumulative_return.png`, `drawdown.png`, `latest_allocation.png`, `metrics_comparison.png`, `cumulative_return_small_multiples.png`, `drawdown_small_multiples.png`

{REPORT_MODEL_NOTE}
"""

    schedule = fmt_table(res_dynamic['universe_schedule'])
    md = f"""# Portfolio model research — fixed and dynamic universe

ผลด้านล่างสร้างจากข้อมูลในเครื่อง (`{START_DATE.date()}` ถึง `{END_DATE.date()}`) และโมเดลใน `src/portfolio.py`.

## กติกาที่ใช้
- Walk-forward: ใช้ข้อมูลก่อนวันตัดสินใจเท่านั้น; rebalance ทุก {REBALANCE} เดือน.
- Long-only, transaction cost **{COST_BPS:.0f} bps ต่อมูลค่าซื้อขาย**, risk-free {RF*100:.1f}% ต่อปี.
- Dynamic fund universe: เริ่มทดสอบเมื่อมีอย่างน้อย 2 สินทรัพย์และแต่ละตัวผ่านประวัติขั้นต่ำ **{res_dynamic['min_history']} เดือน**; ช่วงฝึกขยายตามข้อมูลที่มีจนถึง {WINDOW_B} เดือน แล้วใช้ rolling {WINDOW_B} เดือน; ห้าม zero-fill.
- เพดาน robust แบบ adaptive: ใช้ 25% เมื่อมีอย่างน้อย 4 สินทรัพย์; universe ที่เล็กกว่านั้นใช้ไม่เกิน 1.5 เท่าของ equal-weight.
- Markowitz Max-Sharpe ใช้ MinVol fallback เฉพาะวันที่ไม่มีสินทรัพย์ใดมีผลตอบแทนคาดหวังเกิน Rf; วัน fallback บันทึกใน `{res_dynamic['slug']}/fallbacks.json`.
- ผล holdout ในโฟลเดอร์ Dataset A เคยถูกเปิดตรวจแล้ว จึงเป็น **exploratory/reused holdout** ไม่ใช่ fresh confirmatory test.
- กราฟและตารางสรุปหลักแสดงตัวแทนหนึ่งโมเดลต่อ family พร้อม Equal Weight; ผล variants ทั้งหมดเก็บไว้ในไฟล์ CSV.

## Fixed-universe runs
ผลเหล่านี้คงจำนวนสินทรัพย์ตลอดช่วงทดสอบ และไม่ควรเอาไปเทียบผลตอบแทนสะสมกับ Dynamic Universe โดยตรง เพราะช่วงเวลาและ universe ต่างกัน.

{fixed_block(res_a)}

---

{fixed_block(res_b)}

---

## Dataset A — Reused 24-month holdout (exploratory)
- Validation-only selected model: `{hold_a['selected']}`; validation period `{hold_a['val_period'][0]}` → `{hold_a['val_period'][1]}`.
- Holdout period `{hold_a['holdout_period'][0]}` → `{hold_a['holdout_period'][1]}` ({hold_a['holdout_months']} months), with {COST_BPS:.0f} bps cost.
- **Not a fresh confirmatory holdout:** these results were previously inspected during model development.

{fmt_table(hold_a['holdout_metrics'].reindex(REPORT_MODELS).dropna(how='all')[['is_selected', 'annual_return_pct', 'annual_vol_pct', 'sharpe', 'max_drawdown_pct', 'avg_turnover_pct']])}

---

## Dataset B — Dynamic Expanding Universe (`{res_dynamic['slug']}/`)
- กองทุน: `{', '.join(res_dynamic['assets'])}`
- ข้อมูลรายเดือน: `{res_dynamic['data_period'][0]}` → `{res_dynamic['data_period'][1]}`; out-of-sample เริ่ม `{res_dynamic['test_period'][0]}` ถึง `{res_dynamic['test_period'][1]}` ({res_dynamic['test_months']} เดือน).
- Universe schedule ตามจำนวนกองทุนที่เข้าเกณฑ์:
{schedule}
- Models ที่คำนวณไม่สำเร็จ: `{res_dynamic['errors']}`
- Fallback dates: `{res_dynamic['fallbacks']}`

{fmt_table(res_dynamic['metrics'].reindex(REPORT_MODELS).dropna(how='all')[['annual_return_pct', 'annual_vol_pct', 'sharpe', 'sortino', 'max_drawdown_pct', 'cumulative_pct', 'avg_turnover_pct']])}

ไฟล์ dynamic: `cumulative_return.png`, `drawdown.png`, กราฟ metric รายตัว, `performance_metrics.csv`, `minimum_history_sensitivity.csv` (12/24/36 เดือน), `universe_schedule.csv`, `universe_by_month.csv`, `input_returns_monthly.csv`, `monthly_returns.csv`, และน้ำหนัก rebalance.
กราฟอ่านรายโมเดล: `cumulative_return_small_multiples.png` และ `drawdown_small_multiples.png` ในแต่ละโฟลเดอร์ แสดงแยก panel และเทียบ Equal Weight ด้วยเส้นประ.
ความไวต่อต้นทุน: `cost_sensitivity.csv` และ `cost_sensitivity.png` เปรียบเทียบ 0/15/30/50 bps บนช่วงเวลาและ universe เดียวกัน; เป็น scenario analysis ไม่ใช่ holdout ใหม่.
"""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / 'README.md').write_text(md, encoding='utf-8')


def _es_monthly(r: pd.Series) -> float:
    return float(-r[r <= r.quantile(0.05)].mean())


def run_dataset_a_holdout(symbols: list[str], window: int, holdout_months: int) -> dict:
    """Two-stage exploratory evaluation for Dataset A; the last 24m were already inspected:
    1) Selection (walk-forward validation): score & pick winner using ONLY months before holdout.
    2) Reused holdout (last 24 months): evaluate the pre-selected winner vs all models & 1/N.
    """
    folder = OUT_DIR / "dataset_a" / "holdout"
    folder.mkdir(parents=True, exist_ok=True)

    R = monthly_with_base(symbols)
    split_idx = len(R) - holdout_months
    R_val_full = R.iloc[:split_idx]

    # Stage 1: walk-forward on validation period only (2021-12-31 .. 2024-11-30 = 36m)
    D_val, W_val, _, _ = run_walk_forward(R_val_full, symbols, window)
    rows = []
    for m in D_val.columns:
        r = D_val[m]
        x = metrics(r, 12, RF)
        W = W_val[m]
        half = len(r) // 2
        rows.append({
            "model": m,
            "annual_return": float(x["annual_return"]),
            "annual_vol": float(x["annual_vol"]),
            "sharpe": float(x["sharpe"]),
            "max_drawdown": float(x["max_drawdown"]),
            "es_h": _es_monthly(r),
            "turnover": P.average_turnover(W),
            "sharpe_worst_half": float(min(metrics(r[:half], 12, RF)["sharpe"], metrics(r[half:], 12, RF)["sharpe"])),
            "val_months": len(r),
        })
    T_val = pd.DataFrame(rows).set_index("model")
    cands = [m for m in MODELS if m != "equal_weight" and m in T_val.index]
    C = T_val.loc[cands].copy()
    C["score"] = sum(w * C[k].astype(float).rank(ascending=up) for k, (w, up) in CRITERIA.items())
    C = C.sort_values("score", ascending=False)
    ok = C[C["sharpe"] > 0]
    selected = str(ok["score"].idxmax()) if not ok.empty else str(C["score"].idxmax())

    # Save Stage 1 validation scores (include equal_weight for reference)
    val_out = T_val.copy()
    val_out["selection_score"] = C["score"]
    val_out.sort_values("selection_score", ascending=False, na_position="last").to_csv(
        folder / "selection_validation_scores.csv", encoding="utf-8-sig"
    )

    # Stage 2: walk-forward on the final 24 months (not fresh: prior results were inspected).
    holdout_ret: dict[str, pd.Series] = {}
    holdout_rows: list[dict] = []
    for m in MODELS:
        out = []
        W = {}
        held = np.zeros(len(symbols))
        for k, t in enumerate(range(split_idx, len(R))):
            cost = 0.0
            if k % REBALANCE == 0:
                w = weights(R.iloc[t - window:t], m, rf=RF, previous=held,
                            cost_bps=COST_BPS, rebalance=REBALANCE)
                cost = float(np.abs(w - held).sum() * COST_BPS / 1e4)
                held = w
                W[R.index[t]] = w
            x = R.iloc[t].values
            p = float(held @ x)
            out.append((1.0 - cost) * (1.0 + p) - 1.0)
            held = held * (1.0 + x) / (1.0 + p)
        s_ret = pd.Series(out, index=R.index[split_idx:], name=m)
        df_w = pd.DataFrame(W, index=symbols).T
        holdout_ret[m] = s_ret
        mt = metrics(s_ret, 12, RF)
        avg_to = P.average_turnover(df_w)
        holdout_rows.append({
            "model": m,
            "is_selected": (m == selected),
            "holdout_months": len(s_ret),
            "annual_return_pct": float(mt["annual_return"]) * 100.0,
            "annual_vol_pct": float(mt["annual_vol"]) * 100.0,
            "sharpe": float(mt["sharpe"]),
            "max_drawdown_pct": float(mt["max_drawdown"]) * 100.0,
            "cumulative_pct": float(mt["cumulative"]) * 100.0,
            "avg_turnover_pct": avg_to * 100.0,
        })

    D_hold = pd.DataFrame(holdout_ret)
    M_hold = pd.DataFrame(holdout_rows).set_index("model")
    eq_hold = (1.0 + D_hold).cumprod()
    dd_hold = eq_hold / np.maximum(eq_hold.cummax(), 1.0) - 1.0

    D_hold.to_csv(folder / "holdout_monthly_returns.csv", encoding="utf-8-sig")
    eq_hold.to_csv(folder / "holdout_equity_curve.csv", encoding="utf-8-sig")
    dd_hold.to_csv(folder / "holdout_drawdown.csv", encoding="utf-8-sig")
    M_hold.to_csv(folder / "holdout_metrics.csv", encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(10, 5.5))
    for m in [model for model in REPORT_MODELS if model in D_hold.columns]:
        lw = 2.6 if m == selected else 1.4
        ls = "-" if m != "equal_weight" else "--"
        lbl = f"{MODEL_LABELS[m]} [SELECTED]" if m == selected else MODEL_LABELS[m]
        ax.plot(eq_hold.index, (eq_hold[m] - 1.0) * 100.0, label=lbl, color=MODEL_COLORS[m], linewidth=lw, linestyle=ls)
    ax.axhline(0, color="#111827", linewidth=0.7, linestyle=":")
    ax.set_title(
        f"Dataset A — Reused 24-Month Holdout, Exploratory ({D_hold.index[0].date()} to {D_hold.index[-1].date()})\n"
        f"Model Selected on Prior Validation ({D_val.index[0].date()} to {D_val.index[-1].date()}): {selected}"
    )
    ax.set_ylabel("Cumulative Return (%)")
    ax.set_xlabel("Date")
    ax.legend(frameon=True, fontsize=8)
    plt.savefig(folder / "holdout_cumulative_return.png")
    plt.close(fig)

    # Holdout Drawdown chart
    fig, ax = plt.subplots(figsize=(10, 5))
    for m in [model for model in REPORT_MODELS if model in D_hold.columns]:
        lw = 2.6 if m == selected else 1.4
        ls = "-" if m != "equal_weight" else "--"
        lbl = f"{MODEL_LABELS[m]} [SELECTED]" if m == selected else MODEL_LABELS[m]
        ax.plot(dd_hold.index, dd_hold[m] * 100.0, label=lbl, color=MODEL_COLORS[m], linewidth=lw, linestyle=ls)
    ax.set_title(
        f"Dataset A — Reused 24-Month Holdout Drawdown, Exploratory (%)\n"
        f"{D_hold.index[0].date()} to {D_hold.index[-1].date()} ({len(D_hold)} months)"
    )
    ax.set_ylabel("Drawdown (%)")
    ax.set_xlabel("Date")
    ax.legend(frameon=True, fontsize=8)
    plt.savefig(folder / "holdout_drawdown.png")
    plt.close(fig)

    # Holdout Metrics Comparison (2x2 bars)
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5))
    panels = [
        ("annual_return_pct", "Annualized Return (%)", axes[0, 0]),
        ("annual_vol_pct", "Annualized Volatility (%)", axes[0, 1]),
        ("sharpe", "Sharpe Ratio (Rf = 2%)", axes[1, 0]),
        ("max_drawdown_pct", "Max Drawdown (%)", axes[1, 1]),
    ]
    for col, ylabel, ax in panels:
        vals = M_hold.reindex(REPORT_MODELS)[col].dropna()
        labels = [
            f"{MODEL_LABELS.get(i, i).replace(' (Max Sharpe)', '').replace(' (ERC)', '')}" + ("\n[SELECTED]" if i == selected else "")
            for i in vals.index
        ]
        colors = [MODEL_COLORS[i] for i in vals.index]
        bars = ax.bar(labels, vals.values, color=colors)
        ax.set_title(ylabel)
        ax.tick_params(axis="x", rotation=15, labelsize=8)
        ax.axhline(0, color="#111827", linewidth=0.7)
        for b, v in zip(bars, vals.values):
            va = "bottom" if v >= 0 else "top"
            ax.text(b.get_x() + b.get_width() / 2, v, f"{v:.3f}", ha="center", va=va, fontsize=7.5)
    fig.suptitle(
        f"Dataset A — Reused 24-Month Holdout Metrics, Exploratory\n"
        f"({D_hold.index[0].date()} to {D_hold.index[-1].date()} | Selected on prior validation: {selected})",
        fontsize=11.5,
        y=1.02,
    )
    plt.tight_layout()
    plt.savefig(folder / "holdout_metrics_comparison.png")
    plt.close(fig)

    return dict(
        val_period=(str(D_val.index[0].date()), str(D_val.index[-1].date())),
        val_months=len(D_val),
        holdout_period=(str(D_hold.index[0].date()), str(D_hold.index[-1].date())),
        holdout_months=len(D_hold),
        selected=selected,
        val_scores=val_out,
        holdout_metrics=M_hold,
    )


def main() -> None:
    res_a = run_dataset("dataset_a", "Dataset A — Core Assets (14 Assets)", DATASET_A, WINDOW_A)
    res_b = run_dataset("dataset_b", "Dataset B — CMU PVD / KTAM Funds (5 Assets)", DATASET_B, WINDOW_B)
    res_dynamic = run_dynamic_funds()
    hold_a = run_dataset_a_holdout(DATASET_A, WINDOW_A, HOLDOUT_MONTHS_A)
    write_summary_readme(res_a, res_b, res_dynamic, hold_a)

    for r in (res_a, res_b):
        print(f"\n=== {r['title']} ===")
        print(f"Data: {r['data_period'][0]} -> {r['data_period'][1]} ({r['data_months']}m) | "
              f"Test: {r['test_period'][0]} -> {r['test_period'][1]} ({r['test_months']}m)")
        if r["errors"]:
            print("Errors:", r["errors"])
        print(r["metrics"][["annual_return_pct", "annual_vol_pct", "sharpe", "max_drawdown_pct", "avg_turnover_pct"]].round(3).to_string())

    print(f"\n=== {res_dynamic['title']} ===")
    print(f"Dynamic test: {res_dynamic['test_period'][0]} -> {res_dynamic['test_period'][1]} ({res_dynamic['test_months']}m) | min history: {res_dynamic['min_history']}m")
    print("Universe schedule:")
    print(res_dynamic["universe_schedule"].to_string())
    print(res_dynamic["metrics"][["annual_return_pct", "annual_vol_pct", "sharpe", "max_drawdown_pct", "avg_turnover_pct"]].round(3).to_string())

    print(f"\n=== Dataset A — Reused Exploratory Holdout (24m) ===")
    print(f"Validation: {hold_a['val_period'][0]} -> {hold_a['val_period'][1]} ({hold_a['val_months']}m) | Selected: {hold_a['selected']}")
    print(hold_a["val_scores"][["sharpe", "max_drawdown", "turnover", "selection_score"]].round(3).to_string())
    print(f"\nHoldout: {hold_a['holdout_period'][0]} -> {hold_a['holdout_period'][1]} ({hold_a['holdout_months']}m)")
    print(hold_a["holdout_metrics"][["is_selected", "annual_return_pct", "annual_vol_pct", "sharpe", "max_drawdown_pct", "avg_turnover_pct"]].round(3).to_string())


if __name__ == "__main__":
    main()
