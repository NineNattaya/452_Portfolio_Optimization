"""Generate processed CSVs, 11 portfolio-wide EDA figures, and per-asset figures for BOTH monthly and quarterly
frequencies in separate folders, using v7 src/data.py (clipped to 2016-12-01..2026-12-01).

Outputs:
- data/processed/
    asset_summary.csv
    prices_daily_thb.csv
    monthly/   (prices, returns, summary_stats, correlation)
    quarterly/ (prices, returns, summary_stats, correlation)
- reports/figures/
    README.md
    monthly/   (01..11_*.png + assets/<symbol>.png + README.md)
    quarterly/ (01..11_*.png + assets/<symbol>.png + README.md)

Run from repository root:
    python research/generate_eda_reports.py
"""
from __future__ import annotations

import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import minimize

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data import PATH as RAW_XLSX_PATH, fx, load  # noqa: E402

START_DATE = pd.Timestamp("2016-12-01")
END_DATE = pd.Timestamp("2026-12-01")

OUT_DATA = ROOT / "data" / "processed"
OUT_FIG = ROOT / "reports" / "figures"

plt.rcParams.update({
    "figure.dpi": 150,
    "savefig.bbox": "tight",
    "font.size": 9,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def max_drawdown(returns: pd.Series) -> float:
    r = returns.dropna()
    if r.empty:
        return np.nan
    wealth = (1.0 + r).cumprod()
    peak = wealth.cummax()
    return float((wealth / peak - 1.0).min())


def clip_period(px: dict[str, pd.Series]) -> dict[str, pd.Series]:
    return {s: x.loc[START_DATE:END_DATE].dropna() for s, x in px.items()}


def load_usd_only_for_fx_chart(usd_symbols: list[str]) -> dict[str, pd.Series]:
    """Load raw USD prices (before FX conversion) from the same xlsx used by src/data.py."""
    out: dict[str, pd.Series] = {}
    sheets = pd.read_excel(ROOT / RAW_XLSX_PATH, sheet_name=usd_symbols, header=None)
    for s, v in sheets.items():
        if v.iat[0, 0] != "Price":
            continue
        d = v.iloc[3:]
        x = (
            pd.Series(
                pd.to_numeric(d[1], errors="coerce").values,
                index=pd.DatetimeIndex(pd.to_datetime(d[0]), name="date"),
                name=s,
            )
            .sort_index()
        )
        x = x[~x.index.duplicated()].dropna()
        out[s] = x[x > 0].loc[START_DATE:END_DATE]
    return out


def resample_returns(px_thb: dict[str, pd.Series], rule: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Resample daily THB prices to period-end using START_DATE (2016-12-01) as base price.

    Prepending the base row ensures the first period (e.g. 2016-12-01 -> 2016-12-31 for
    monthly = 120 months, or 2016-12-01 -> 2017-02-28 for quarterly = 40 quarters) is kept.
    """
    min_last = min(x.index[-1] for x in px_thb.values())
    offset_back = pd.offsets.MonthEnd(1) if rule == "ME" else pd.offsets.QuarterEnd(1, startingMonth=11)
    is_end = min_last.is_month_end if rule == "ME" else (min_last.is_month_end and min_last.month in (2, 5, 8, 11))
    p_end = min_last if is_end else (min_last - offset_back)

    px_period = pd.DataFrame({s: px_thb[s].resample(rule).last() for s in px_thb}).loc[START_DATE:p_end]

    # Prepend START_DATE base row for assets that already have data on START_DATE
    base_vals = {
        s: float(px_thb[s].iloc[0]) if (not px_thb[s].empty and px_thb[s].index[0] <= START_DATE + pd.Timedelta(days=5)) else np.nan
        for s in px_thb
    }
    base_row = pd.DataFrame([base_vals], index=[START_DATE])
    px_p = pd.concat([base_row, px_period]).sort_index()
    px_p = px_p[~px_p.index.duplicated(keep="last")]
    ret_p = px_p.pct_change(fill_method=None).iloc[1:]
    return px_p, ret_p


def compute_stats(
    px_thb: dict[str, pd.Series],
    ret_p: pd.DataFrame,
    quality: pd.DataFrame,
    ann_factor: int,
    unit_short: str,
) -> pd.DataFrame:
    rows = []
    for sym in ret_p.columns:
        r = ret_p[sym].dropna()
        p = px_thb[sym].dropna()
        n_p = len(r)
        if n_p < 2 or p.empty:
            continue
        total_ret = float((1.0 + r).prod() - 1.0)
        cagr = float((1.0 + r).prod() ** (ann_factor / n_p) - 1.0)
        mean_ann = float(r.mean() * ann_factor)
        vol_ann = float(r.std(ddof=1) * np.sqrt(ann_factor))
        sharpe = float(mean_ann / vol_ann) if vol_ann > 0 else np.nan
        mdd = max_drawdown(r)
        is_usd = "USD" in str(quality.loc[sym, "source"])
        rows.append({
            "symbol": sym,
            "currency": "USD->THB" if is_usd else "THB",
            "source": quality.loc[sym, "source"],
            "start_period": str(r.index[0].date()),
            "end_period": str(r.index[-1].date()),
            f"n_{unit_short}": n_p,
            "start_price_thb": float(p.iloc[0]),
            "end_price_thb": float(p.iloc[-1]),
            "total_return_pct": total_ret * 100.0,
            "cagr_pct": cagr * 100.0,
            "mean_ann_return_pct": mean_ann * 100.0,
            "volatility_ann_pct": vol_ann * 100.0,
            "sharpe_rf0": sharpe,
            "max_drawdown_pct": mdd * 100.0,
        })
    return pd.DataFrame(rows).set_index("symbol")


def generate_per_asset_figures(
    fig_dir: pathlib.Path,
    ret_p: pd.DataFrame,
    stats: pd.DataFrame,
    unit_label: str,
    unit_short: str,
) -> list[str]:
    """Save one report-ready growth/return/drawdown figure per asset."""
    asset_dir = fig_dir / "assets"
    asset_dir.mkdir(parents=True, exist_ok=True)
    symbols: list[str] = []

    for symbol in stats.index:
        returns = ret_p[symbol].dropna()
        if returns.empty:
            continue

        wealth = (1.0 + returns).cumprod() * 100.0
        drawdown = wealth / wealth.cummax() - 1.0
        row = stats.loc[symbol]
        color = "#2563eb" if row["currency"] == "USD->THB" else "#f59e0b"

        fig, (growth_ax, returns_ax, drawdown_ax) = plt.subplots(
            3,
            1,
            figsize=(10, 8),
            sharex=True,
            gridspec_kw={"height_ratios": [2.2, 1, 1]},
        )
        growth_ax.plot(wealth.index, wealth.values, color=color, linewidth=2.0)
        growth_ax.axhline(100.0, color="#6b7280", linewidth=0.8, linestyle="--")
        growth_ax.set_ylabel("Growth index (base 100)")
        growth_ax.set_title(
            f"{symbol} — Individual Asset Performance ({unit_label}, THB)\n"
            f"{row['start_period']} to {row['end_period']} | {int(row[f'n_{unit_short}'])} {unit_short}"
        )

        bar_colors = np.where(returns >= 0, "#16a34a", "#dc2626")
        bar_width = 20 if unit_short == "months" else 55
        returns_ax.bar(returns.index, returns.values * 100.0, color=bar_colors, width=bar_width)
        returns_ax.axhline(0.0, color="#374151", linewidth=0.7)
        returns_ax.set_ylabel(f"Return (%) / {unit_short[:-1]}")

        drawdown_ax.fill_between(drawdown.index, drawdown.values * 100.0, 0.0, color="#ef4444", alpha=0.28)
        drawdown_ax.plot(drawdown.index, drawdown.values * 100.0, color="#dc2626", linewidth=1.1)
        drawdown_ax.axhline(0.0, color="#374151", linewidth=0.7)
        drawdown_ax.set_ylabel("Drawdown (%)")
        drawdown_ax.set_xlabel("Date")

        fig.suptitle(
            f"Total return {row['total_return_pct']:+.2f}% | CAGR {row['cagr_pct']:+.2f}% | "
            f"Volatility {row['volatility_ann_pct']:.2f}% | Sharpe (rf=0) {row['sharpe_rf0']:.2f} | "
            f"Max drawdown {row['max_drawdown_pct']:.2f}%",
            fontsize=9,
            y=0.99,
        )
        fig.tight_layout(rect=(0, 0, 1, 0.95))
        fig.savefig(asset_dir / f"{symbol}.png")
        plt.close(fig)
        symbols.append(symbol)

    return symbols


def generate_for_frequency(
    freq_name: str,
    rule: str,
    ann_factor: int,
    unit_short: str,
    unit_label: str,
    px_thb: dict[str, pd.Series],
    quality: pd.DataFrame,
    fx_s: pd.Series,
    usd_px_raw: dict[str, pd.Series],
) -> tuple[int, str, str]:
    data_dir = OUT_DATA / freq_name
    fig_dir = OUT_FIG / freq_name
    data_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)

    px_p, ret_p = resample_returns(px_thb, rule)
    stats = compute_stats(px_thb, ret_p, quality, ann_factor, unit_short)
    corr = ret_p.corr()
    common = ret_p.dropna()
    asset_symbols = generate_per_asset_figures(fig_dir, ret_p, stats, unit_label, unit_short)

    # Save CSVs
    px_p.to_csv(data_dir / f"prices_{freq_name}_thb.csv", encoding="utf-8-sig")
    ret_p.to_csv(data_dir / f"returns_{freq_name}_thb.csv", encoding="utf-8-sig")
    stats.to_csv(data_dir / f"summary_stats_{freq_name}.csv", encoding="utf-8-sig")
    corr.to_csv(data_dir / f"correlation_{freq_name}_thb.csv", encoding="utf-8-sig")

    n_col = f"n_{unit_short}"
    title_tag = f"{unit_label}, THB, 2016-12-01 to 2026-12-01"

    # 01 Normalized Growth + USD/THB
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7.5), gridspec_kw={"height_ratios": [3, 1]}, sharex=True)
    cmap = plt.get_cmap("tab20")
    for i, sym in enumerate(ret_p.columns):
        r = ret_p[sym].dropna()
        idx = 100.0 * (1.0 + r).cumprod()
        ax1.plot(idx.index, idx.values, label=f"{sym} ({len(r)}{unit_short[0]})", color=cmap(i % 20), linewidth=1.2)
    ax1.set_yscale("log")
    ax1.set_title(f"Normalized Growth (Base = 100, Log Scale) — {title_tag}")
    ax1.set_ylabel("Index (THB, log scale)")
    ax1.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=7.5, frameon=False)

    fx_p = fx_s.resample(rule).last().reindex(ret_p.index, method="ffill")
    ax2.plot(fx_p.index, fx_p.values, color="#374151", linewidth=1.3)
    ax2.set_ylabel("USD/THB")
    ax2.set_xlabel("Date")
    ax2.set_title("USD/THB Exchange Rate (data/raw/usdthb.csv)")
    plt.savefig(fig_dir / "01_normalized_growth_thb.png")
    plt.close(fig)

    # 02 Total Return
    s = stats.sort_values("total_return_pct")
    fig, ax = plt.subplots(figsize=(10, 6.5))
    colors = ["#2563eb" if c == "USD->THB" else "#f59e0b" for c in s["currency"]]
    ax.barh(s.index, s["total_return_pct"], color=colors)
    ax.set_xscale("symlog", linthresh=50)
    ax.axvline(0, color="#111827", linewidth=0.8)
    for y, (_, row) in enumerate(s.iterrows()):
        val = row["total_return_pct"]
        ax.text(val, y, f" {val:,.3f}% ({int(row[n_col])}{unit_short[0]})", va="center", ha="left" if val >= 0 else "right", fontsize=7.5)
    ax.set_title(f"Total Return (%) — {title_tag}")
    ax.set_xlabel("Total Return (%, symlog scale)")
    plt.savefig(fig_dir / "02_total_return_thb.png")
    plt.close(fig)

    # 03 CAGR
    s = stats.sort_values("cagr_pct")
    fig, ax = plt.subplots(figsize=(10, 6.5))
    colors = ["#2563eb" if c == "USD->THB" else "#f59e0b" for c in s["currency"]]
    ax.barh(s.index, s["cagr_pct"], color=colors)
    ax.axvline(0, color="#111827", linewidth=0.8)
    for y, (_, row) in enumerate(s.iterrows()):
        val = row["cagr_pct"]
        ax.text(val, y, f" {val:.3f}%", va="center", ha="left" if val >= 0 else "right", fontsize=8)
    ax.set_title(f"Annualized Compound Growth Rate (CAGR %) — {title_tag}")
    ax.set_xlabel("CAGR (%/year)")
    plt.savefig(fig_dir / "03_cagr_thb.png")
    plt.close(fig)

    # 04 Return Distribution
    order = stats.sort_values("mean_ann_return_pct").index.tolist()
    data = [ret_p[sym].dropna().values * 100.0 for sym in order]
    fig, ax = plt.subplots(figsize=(10, 7))
    ax.boxplot(
        data,
        vert=False,
        tick_labels=order,
        patch_artist=True,
        boxprops={"facecolor": "#dbeafe", "edgecolor": "#2563eb"},
        medianprops={"color": "#dc2626", "linewidth": 1.4},
        flierprops={"markersize": 2.5, "alpha": 0.5},
    )
    ax.axvline(0, color="#111827", linewidth=0.8)
    for y, sym in enumerate(order, start=1):
        m_ann = stats.loc[sym, "mean_ann_return_pct"]
        ax.text(1.01, y, f"Mean: {m_ann:+.3f}%/yr", transform=ax.get_yaxis_transform(), va="center", fontsize=7.5)
    ax.set_title(f"{unit_label} Return Distribution (%) & Annualized Mean — 2016-12-01 to 2026-12-01")
    ax.set_xlabel(f"{unit_label} Return (%)")
    plt.savefig(fig_dir / "04_return_distribution_thb.png")
    plt.close(fig)

    # 05 Volatility
    s = stats.sort_values("volatility_ann_pct")
    colors = ["#16a34a" if v < 15 else ("#f59e0b" if v < 30 else "#dc2626") for v in s["volatility_ann_pct"]]
    fig, ax = plt.subplots(figsize=(10, 6.5))
    ax.barh(s.index, s["volatility_ann_pct"], color=colors)
    for y, (_, row) in enumerate(s.iterrows()):
        val = row["volatility_ann_pct"]
        ax.text(val, y, f" {val:.3f}%", va="center", ha="left", fontsize=8)
    ax.set_title(f"Annualized Volatility (%) — {title_tag}")
    ax.set_xlabel("Annualized Volatility (%/year)")
    plt.savefig(fig_dir / "05_volatility_thb.png")
    plt.close(fig)

    # 06 Risk vs Return
    fig, ax = plt.subplots(figsize=(9.5, 6.5))
    for cur, color, label in [("USD->THB", "#2563eb", "US Assets (USD->THB)"), ("THB", "#f59e0b", "Thai Funds (THB)")]:
        sub = stats[stats["currency"] == cur]
        ax.scatter(sub["volatility_ann_pct"], sub["cagr_pct"], s=65, color=color, alpha=0.85, label=label, edgecolors="white")
        for sym, row in sub.iterrows():
            ax.annotate(sym, (row["volatility_ann_pct"], row["cagr_pct"]), xytext=(5, 4), textcoords="offset points", fontsize=7.5)
    ax.axhline(0, color="#6b7280", linewidth=0.7, linestyle="--")
    ax.set_xlabel("Annualized Volatility (%)")
    ax.set_ylabel("CAGR (%/year)")
    ax.set_title(f"Risk vs Return — {title_tag}")
    ax.legend(frameon=True)
    plt.savefig(fig_dir / "06_risk_return_thb.png")
    plt.close(fig)

    # 07 Sharpe Ratio
    s = stats.sort_values("sharpe_rf0")
    colors = ["#2563eb" if c == "USD->THB" else "#f59e0b" for c in s["currency"]]
    fig, ax = plt.subplots(figsize=(10, 6.5))
    ax.barh(s.index, s["sharpe_rf0"], color=colors)
    ax.axvline(0, color="#111827", linewidth=0.8)
    for y, (_, row) in enumerate(s.iterrows()):
        val = row["sharpe_rf0"]
        ax.text(val, y, f" {val:.3f}", va="center", ha="left" if val >= 0 else "right", fontsize=8)
    ax.set_title(f"Sharpe Ratio (rf = 0) — {title_tag}")
    ax.set_xlabel("Sharpe Ratio")
    plt.savefig(fig_dir / "07_sharpe_ratio_thb.png")
    plt.close(fig)

    # 08 Max Drawdown
    s = stats.sort_values("max_drawdown_pct")
    fig, ax = plt.subplots(figsize=(10, 6.5))
    ax.barh(s.index, s["max_drawdown_pct"], color="#ef4444", alpha=0.85)
    for y, (_, row) in enumerate(s.iterrows()):
        val = row["max_drawdown_pct"]
        ax.text(val, y, f" {val:.3f}%", va="center", ha="right", fontsize=8)
    ax.set_title(f"Maximum Drawdown (%) — {title_tag}")
    ax.set_xlabel("Max Drawdown (%)")
    plt.savefig(fig_dir / "08_max_drawdown_thb.png")
    plt.close(fig)

    # 09 Correlation Heatmap
    fig, ax = plt.subplots(figsize=(10.5, 9))
    im = ax.imshow(corr.values, cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr.columns)))
    ax.set_yticks(range(len(corr.index)))
    ax.set_xticklabels(corr.columns, rotation=45, ha="right", fontsize=8)
    ax.set_yticklabels(corr.index, fontsize=8)
    for i in range(len(corr.index)):
        for j in range(len(corr.columns)):
            v = corr.iat[i, j]
            ax.text(j, i, f"{v:.3f}", ha="center", va="center", fontsize=5.2,
                    color="white" if abs(v) > 0.6 else "#111827")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="Correlation")
    ax.set_title(f"{unit_label} Return Correlation Matrix (Pairwise Overlap) — {title_tag}")
    plt.savefig(fig_dir / "09_correlation_thb.png")
    plt.close(fig)

    # 10 FX Impact
    usd_syms = stats[stats["currency"] == "USD->THB"].index.tolist()
    _, usd_ret = resample_returns({s: usd_px_raw[s] for s in usd_syms if s in usd_px_raw}, rule)
    rows = []
    for sym in usd_syms:
        if sym not in usd_ret.columns:
            continue
        common_idx = ret_p.index.intersection(usd_ret.index)
        r_thb = ret_p.loc[common_idx, sym].dropna()
        r_usd = usd_ret.loc[r_thb.index, sym].dropna()
        idx = r_thb.index.intersection(r_usd.index)
        if len(idx) < 2:
            continue
        cagr_thb = ((1.0 + r_thb.loc[idx]).prod() ** (ann_factor / len(idx)) - 1.0) * 100.0
        cagr_usd = ((1.0 + r_usd.loc[idx]).prod() ** (ann_factor / len(idx)) - 1.0) * 100.0
        rows.append((sym, cagr_usd, cagr_thb))

    df_fx = pd.DataFrame(rows, columns=["symbol", "USD", "THB"]).set_index("symbol").sort_values("THB")
    y = np.arange(len(df_fx))
    h = 0.36
    fig, ax = plt.subplots(figsize=(9.5, 6))
    ax.barh(y - h / 2, df_fx["USD"], h, label="USD Return (CAGR %)", color="#60a5fa")
    ax.barh(y + h / 2, df_fx["THB"], h, label="THB Return (CAGR %)", color="#1d4ed8")
    ax.set_yticks(y)
    ax.set_yticklabels(df_fx.index)
    ax.axvline(0, color="#111827", linewidth=0.8)
    ax.set_xlabel("CAGR (%/year)")
    ax.set_title(f"FX Impact: USD vs THB CAGR ({unit_label}, Matched Window)")
    ax.legend(frameon=True)
    plt.savefig(fig_dir / "10_fx_impact_thb_vs_usd.png")
    plt.close(fig)

    # 11 Efficient Frontier (Long-only Markowitz on common window)
    mu = common.mean().values * ann_factor
    cov = common.cov().values * ann_factor
    n = len(common.columns)
    bounds = [(0.0, 1.0)] * n
    sum_one = {"type": "eq", "fun": lambda w: np.sum(w) - 1.0}

    def p_vol(w):
        return float(np.sqrt(max(w @ cov @ w, 0.0)))

    def p_ret(w):
        return float(w @ mu)

    w0 = np.ones(n) / n
    gmv = minimize(p_vol, w0, method="SLSQP", bounds=bounds, constraints=[sum_one])
    targets = np.linspace(p_ret(gmv.x), float(mu.max()) * 0.99, 35)
    ef_vol, ef_ret = [], []
    for t in targets:
        cons = [sum_one, {"type": "eq", "fun": lambda w, tr=t: p_ret(w) - tr}]
        res = minimize(p_vol, w0, method="SLSQP", bounds=bounds, constraints=cons)
        if res.success:
            ef_vol.append(p_vol(res.x) * 100.0)
            ef_ret.append(t * 100.0)

    rng = np.random.default_rng(42)
    rand_w = rng.dirichlet(np.ones(n), size=2500)
    rand_ret = (rand_w @ mu) * 100.0
    rand_vol = np.sqrt(np.einsum("ij,jk,ik->i", rand_w, cov, rand_w)) * 100.0
    rand_sharpe = np.divide(rand_ret, rand_vol, out=np.zeros_like(rand_ret), where=rand_vol > 0)

    fig, ax = plt.subplots(figsize=(9.5, 6.5))
    sc = ax.scatter(rand_vol, rand_ret, c=rand_sharpe, cmap="viridis", s=8, alpha=0.45)
    ax.plot(ef_vol, ef_ret, color="#dc2626", linewidth=2.2, label="Efficient Frontier (Long-only)")
    ax.scatter(p_vol(gmv.x) * 100.0, p_ret(gmv.x) * 100.0, color="#111827", s=70, zorder=5, label="Min Variance (GMV)")
    for i, sym in enumerate(common.columns):
        v = np.sqrt(cov[i, i]) * 100.0
        r = mu[i] * 100.0
        ax.scatter(v, r, color="#ef4444", s=24, alpha=0.8)
        ax.annotate(sym, (v, r), xytext=(4, 3), textcoords="offset points", fontsize=6.5)

    fig.colorbar(sc, ax=ax, label="Sharpe (rf = 0)")
    ax.set_xlabel("Annualized Volatility (%)")
    ax.set_ylabel("Annualized Mean Return (%)")
    ax.set_title(
        f"Efficient Frontier ({unit_label}, THB, Long-only Markowitz) — 19 Assets Common Window\n"
        f"{common.index[0].date()} to {common.index[-1].date()} ({len(common)} {unit_short})"
    )
    ax.legend(frameon=True, loc="upper left")
    plt.savefig(fig_dir / "11_efficient_frontier_thb.png")
    plt.close(fig)

    # Per-frequency README
    asset_links = "\n".join(f"| `{symbol}` | [open chart](assets/{symbol}.png) |" for symbol in asset_symbols)
    md = f"""# EDA Report Figures — {unit_label} (v7 `src/data.py`)

สร้างจาก `data/raw/stock_data_10years.xlsx` (19 สินทรัพย์) และ `data/raw/usdthb.csv`
ช่วงวันที่: **`{START_DATE.date()}` ถึง `{END_DATE.date()}`** (สิ้นสุดงวดเต็มล่าสุด `{ret_p.index[-1].date()}`)

- ความถี่: **{unit_label}** (`annualization = {ann_factor}`)
- Common Window (Efficient Frontier): **`{common.index[0].date()}` ถึง `{common.index[-1].date()}` ({len(common)} {unit_short})**
- ไฟล์ CSV: `data/processed/{freq_name}/`
- กราฟรายสินทรัพย์: **{len(asset_symbols)} ภาพ** ใน `assets/` หนึ่งภาพต่อหุ้น/กองทุน ประกอบด้วย growth index, ผลตอบแทนรายงวด, drawdown และตัวชี้วัดสรุป

| สินทรัพย์ | กราฟรายตัว |
|---|---|
{asset_links}
"""
    (fig_dir / "README.md").write_text(md, encoding="utf-8")
    return len(common), str(common.index[0].date()), str(common.index[-1].date())


def write_root_readme(m_info: tuple[int, str, str], q_info: tuple[int, str, str]) -> None:
    md = f"""# EDA Report Figures (Generated Directly from v7 `src/data.py`)

สร้างจากข้อมูลชุดเดียวกับหน้าเว็บ Streamlit (`data/raw/stock_data_10years.xlsx` 19 สินทรัพย์ + `data/raw/usdthb.csv`)
ตัดช่วงวันที่ **`{START_DATE.date()}` ถึง `{END_DATE.date()}`** แยกโฟลเดอร์ตามความถี่ชัดเจน:

- **`monthly/`** — ผลตอบแทนรายเดือน (Common Window: `{m_info[1]}` → `{m_info[2]}`, {m_info[0]} เดือน)
- **`quarterly/`** — ผลตอบแทนรายไตรมาส (ไตรมาสรอบ Feb/May/Aug/Nov, Common Window: `{q_info[1]}` → `{q_info[2]}`, {q_info[0]} ไตรมาส)
- แต่ละโฟลเดอร์มีกราฟรายสินทรัพย์หนึ่งภาพต่อหุ้น/กองทุนใน `assets/` พร้อม growth index, ผลตอบแทนรายงวด, drawdown และสถิติสำคัญ

ข้อมูล CSV ที่แปลงแล้วเก็บแยกใน `data/processed/monthly/` และ `data/processed/quarterly/`
"""
    (OUT_FIG / "README.md").write_text(md, encoding="utf-8")


def main() -> None:
    # Remove old flat files from earlier single-frequency run if present
    for p in list(OUT_FIG.glob("*.png")):
        p.unlink()
    for p in list(OUT_DATA.glob("*_monthly*.csv")):
        p.unlink()

    px_raw, quality = load()
    px_thb = clip_period(px_raw)
    fx_s = fx().loc[START_DATE:END_DATE]

    quality = quality.copy()
    for s, x in px_thb.items():
        if not x.empty:
            quality.loc[s, "start"] = str(x.index[0].date())
            quality.loc[s, "end"] = str(x.index[-1].date())
            quality.loc[s, "n"] = len(x)

    OUT_DATA.mkdir(parents=True, exist_ok=True)
    OUT_FIG.mkdir(parents=True, exist_ok=True)
    quality.to_csv(OUT_DATA / "asset_summary.csv", encoding="utf-8-sig")
    pd.DataFrame(px_thb).sort_index().to_csv(OUT_DATA / "prices_daily_thb.csv", encoding="utf-8-sig")

    usd_syms = quality[quality["source"].str.contains("USD")].index.tolist()
    usd_px_raw = load_usd_only_for_fx_chart(usd_syms)

    m_info = generate_for_frequency("monthly", "ME", 12, "months", "Monthly", px_thb, quality, fx_s, usd_px_raw)
    q_info = generate_for_frequency("quarterly", "QE-NOV", 4, "quarters", "Quarterly", px_thb, quality, fx_s, usd_px_raw)
    write_root_readme(m_info, q_info)

    print(f"Monthly   -> Common window: {m_info[1]} to {m_info[2]} ({m_info[0]} months)")
    print(f"Quarterly -> Common window: {q_info[1]} to {q_info[2]} ({q_info[0]} quarters)")
    print("Done.")


if __name__ == "__main__":
    main()
