"""Run walk-forward backtest for the 4 optimization models + Equal Weight (1/N)
separately on Dataset A (14 core assets) and Dataset B (5 CMU PVD / KTAM funds).

Uses the exact same model implementations and formulas as src/portfolio.py
(clipped to 2016-12-01..2026-12-01 via src/data.py):
- Walk-forward train window: 36 months (no look-ahead: weights at month t use R[t-36:t])
- Rebalance: every 3 months (matching proposal Section 6.1)
- Constraints: long-only (0 <= w <= 1, sum(w) = 1), no transaction cost (cost_bps = 0)
- Risk-free rate: RF from src/analysis.py (2%/year)

Outputs:
- reports/models/README.md
- reports/models/dataset_a/  (CSVs + 4 PNG charts)
- reports/models/dataset_b/  (CSVs + 4 PNG charts)

Run from repository root:
    python research/run_datasets.py
"""
from __future__ import annotations

import pathlib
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
from src.data import END_DATE, START_DATE, load  # noqa: E402
from src.portfolio import weights  # noqa: E402

DATASET_A = [
    "MSFT", "AAPL", "NVDA", "GOOGL", "AMZN", "META", "TSM", "AVGO",
    "JNJ", "SHV", "TLT", "SCB_SP500", "SCB_SET50", "KT_GOLD",
]
DATASET_B = [
    "KT_PIF_A", "KT_BOND", "PVDKTFIX_1Y3Y", "PVDKTSS", "KT_GEQ_A",
]

MODELS = ["markowitz", "black_litterman", "risk_parity", "hrp", "equal_weight"]
MODEL_LABELS = {
    "markowitz": "Markowitz (Max Sharpe)",
    "black_litterman": "Black-Litterman",
    "risk_parity": "Risk Parity (ERC)",
    "hrp": "HRP",
    "equal_weight": "Equal Weight (1/N)",
}
MODEL_COLORS = {
    "markowitz": "#2563eb",
    "black_litterman": "#7c3aed",
    "risk_parity": "#16a34a",
    "hrp": "#f59e0b",
    "equal_weight": "#6b7280",
}

WINDOW_A = 60  # 5 years train / 5 years test (60/60) for 14-asset Dataset A
WINDOW_B = 36  # 3 years train / ~2.4 years test (36/29) for 5-asset Dataset B
REBALANCE = 3
COST_BPS = 0.0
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
                    w = weights(R.iloc[t - window:t], m, rf=RF)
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
        avg_to = float(df_w.diff().abs().sum(axis=1).iloc[1:].mean()) if len(df_w) > 1 else 0.0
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
    for m in D.columns:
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
    for m in D.columns:
        ax.plot(dd.index, dd[m] * 100.0, label=MODEL_LABELS[m], color=MODEL_COLORS[m], linewidth=1.4)
    ax.set_title(f"{title} — Drawdown (%)\nTest: {D.index[0].date()} to {D.index[-1].date()} ({len(D)} months)")
    ax.set_ylabel("Drawdown (%)")
    ax.set_xlabel("Date")
    ax.legend(frameon=True, fontsize=8)
    plt.savefig(folder / "drawdown.png")
    plt.close(fig)

    # 3. Latest Allocation (stacked horizontal bar)
    fig, ax = plt.subplots(figsize=(10, 5))
    plot_w = latest_df.T * 100.0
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
        vals = M[col]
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


def fmt_table(df: pd.DataFrame) -> str:
    d = df.copy().round(3).reset_index()
    cols = list(d.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, r in d.iterrows():
        lines.append("| " + " | ".join(f"{v:.3f}" if isinstance(v, (float, np.floating)) else str(v) for v in r.values) + " |")
    return "\n".join(lines)


def write_summary_readme(res_a: dict, res_b: dict) -> None:
    def block(r: dict) -> str:
        err_txt = f"\n> โมเดลที่คำนวณไม่สำเร็จ: `{r['errors']}`\n" if r["errors"] else ""
        return f"""## {r['title']} (`{r['slug']}/`)
- **จำนวนสินทรัพย์:** {r['n_assets']} ตัว — `{', '.join(r['assets'])}`
- **ช่วงข้อมูลร่วม (Common Window):** `{r['data_period'][0]}` → `{r['data_period'][1]}` (**{r['data_months']} เดือน**)
- **ช่วงทดสอบ Walk-forward (หลังหัก train {r['window']} เดือน):** `{r['test_period'][0]}` → `{r['test_period'][1]}` (**{r['test_months']} เดือน**)
{err_txt}
{fmt_table(r['metrics'][['annual_return_pct', 'annual_vol_pct', 'sharpe', 'sortino', 'max_drawdown_pct', 'cumulative_pct', 'avg_turnover_pct']])}

กราฟใน `{r['slug']}/`: `cumulative_return.png`, `drawdown.png`, `latest_allocation.png`, `metrics_comparison.png`
"""

    md = f"""# ผลการทดสอบแบบจำลอง Walk-forward แยก 2 ชุดข้อมูล

รันด้วยโค้ดโมเดลชุดเดียวกับหน้าเว็บ (`src/portfolio.py`) และข้อมูลที่ตัดกรอบ **`{START_DATE.date()}` → `{END_DATE.date()}`** (`src/data.py`)

## เงื่อนไขการทดสอบ
- **Train Window:** Dataset A = `{WINDOW_A}` เดือน (`test 60 เดือน`), Dataset B = `{WINDOW_B}` เดือน (`test 29 เดือน`) (ไม่มี look-ahead: น้ำหนักเดือน `t` ใช้เฉพาะ `R[t-window:t]`)
- **Rebalance:** ทุก `{REBALANCE}` เดือน (ตามขอบเขตวิจัยข้อ 6.1)
- **Constraints:** Long-only ($0 \\le w_i \\le 1$, $\\sum w_i = 1$), ไม่รวมค่าธรรมเนียม (`cost_bps = 0`)
- **Risk-free Rate:** `Rf = {RF*100:.1f}%/ปี` (ตาม `src/analysis.py`)
- **Benchmark:** Equal Weight (`1/N`)

---

{block(res_a)}

---

{block(res_b)}
"""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "README.md").write_text(md, encoding="utf-8")


def main() -> None:
    res_a = run_dataset("dataset_a", "Dataset A — Core Assets (14 Assets)", DATASET_A, WINDOW_A)
    res_b = run_dataset("dataset_b", "Dataset B — CMU PVD / KTAM Funds (5 Assets)", DATASET_B, WINDOW_B)
    write_summary_readme(res_a, res_b)

    for r in (res_a, res_b):
        print(f"\n=== {r['title']} ===")
        print(f"Data: {r['data_period'][0]} -> {r['data_period'][1]} ({r['data_months']}m) | "
              f"Test: {r['test_period'][0]} -> {r['test_period'][1]} ({r['test_months']}m)")
        if r["errors"]:
            print("Errors:", r["errors"])
        print(r["metrics"][["annual_return_pct", "annual_vol_pct", "sharpe", "max_drawdown_pct", "avg_turnover_pct"]].round(3).to_string())


if __name__ == "__main__":
    main()
