"""Generate clean, easy-to-read visual reports in reports/figures/."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy.optimize import minimize


ASSET_ORDER = [
    "MSFT", "AAPL", "NVDA", "GOOGL", "AMZN", "META", "TSM", "AVGO",
    "JNJ", "SHV", "TLT", "SCB_SP500", "SCB_SET50", "KT_GOLD",
]


def get_asset_order(data: dict) -> list[str]:
    """Keep the established asset order and append any additional dataset assets."""
    assets = data["prices_quarterly"]["thb"].columns
    return [asset for asset in ASSET_ORDER if asset in assets] + [
        asset for asset in assets if asset not in ASSET_ORDER
    ]


def compute_asset_metrics(data: dict, currency: str) -> pd.DataFrame:
    """Compute core return, risk, Sharpe, and max drawdown metrics per asset."""
    meta = data["metadata"].set_index("asset")
    prices_q = data["prices_quarterly"][currency]
    returns_q = data["returns_quarterly"][currency]

    rows = []
    for asset in get_asset_order(data):
        p = prices_q[asset].dropna()
        r = returns_q[asset].dropna()
        wealth = pd.concat([pd.Series([1.0], index=[p.index[0]]), (1.0 + r).cumprod()])
        max_dd = float((wealth / wealth.cummax() - 1.0).min() * 100.0)

        total_ret = float((p.iloc[-1] / p.iloc[0] - 1.0) * 100.0)
        cagr = float(((1.0 + r).prod() ** (4.0 / len(r)) - 1.0) * 100.0)
        ann_mean = float(r.mean() * 4.0 * 100.0)
        ann_vol = float(r.std(ddof=1) * np.sqrt(4.0) * 100.0)
        sharpe = ann_mean / ann_vol if ann_vol > 0 else np.nan

        rows.append(
            {
                "Asset": asset,
                "Native": meta.loc[asset, "native_currency"],
                "StartDate": p.index[0],
                "EndDate": p.index[-1],
                "Quarters": len(r),
                "StartPrice": float(p.iloc[0]),
                "EndPrice": float(p.iloc[-1]),
                "TotalRet%": total_ret,
                "CAGR%": cagr,
                "AnnMean%": ann_mean,
                "AnnVol%": ann_vol,
                "Sharpe": float(sharpe),
                "MaxDD%": max_dd,
            }
        )
    return pd.DataFrame(rows).set_index("Asset")


def _solve_efficient_frontier(returns_q: pd.DataFrame) -> dict:
    """Compute long-only GMVP, Max Sharpe, Equal Weight, and Efficient Frontier points."""
    mu = (returns_q.mean() * 4.0).values
    cov = (returns_q.cov() * 4.0).values
    n = len(mu)
    bounds = tuple((0.0, 1.0) for _ in range(n))
    w0 = np.ones(n) / n
    sum_con = {"type": "eq", "fun": lambda w: np.sum(w) - 1.0}

    def stats(w: np.ndarray) -> tuple[float, float, float]:
        ret = float(w @ mu)
        vol = float(np.sqrt(max(float(w @ cov @ w), 0.0)))
        return vol * 100.0, ret * 100.0, (ret / vol if vol > 0 else 0.0)

    res_gmvp = minimize(lambda w: float(w @ cov @ w), w0, method="SLSQP", bounds=bounds, constraints=[sum_con])
    res_sr = minimize(
        lambda w: -(float(w @ mu) / np.sqrt(max(float(w @ cov @ w), 1e-12))),
        w0,
        method="SLSQP",
        bounds=bounds,
        constraints=[sum_con],
    )
    w_gmvp, w_sr = res_gmvp.x, res_sr.x
    gmvp_vol, gmvp_ret, gmvp_sr = stats(w_gmvp)

    ef_vols, ef_rets = [], []
    for target in np.linspace(gmvp_ret / 100.0, float(np.max(mu)) * 0.98, 35):
        cons = [sum_con, {"type": "eq", "fun": lambda w, t=target: float(w @ mu) - t}]
        res = minimize(lambda w: float(w @ cov @ w), w_gmvp, method="SLSQP", bounds=bounds, constraints=cons)
        if res.success:
            v, r, _ = stats(res.x)
            ef_vols.append(v)
            ef_rets.append(r)

    return {
        "gmvp": (gmvp_vol, gmvp_ret, gmvp_sr),
        "sharpe": stats(w_sr),
        "eq": stats(w0),
        "ef_vols": ef_vols,
        "ef_rets": ef_rets,
    }


def _add_footer_formula(fig, formula_text: str) -> None:
    """Place a subtle, uncluttered formula note at the bottom of the figure."""
    fig.text(0.5, 0.015, formula_text, ha="center", va="bottom", fontsize=9.5, color="#475569")


def generate_all_figures(
    data: dict,
    figures_dir: Path,
    currency: str = "thb",
    show: bool = False,
) -> list[Path]:
    """Generate 11 clean, single-purpose PNG figures in reports/figures/."""
    if not show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.style.use("seaborn-v0_8-whitegrid")
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Leelawadee UI"]
    plt.rcParams["axes.unicode_minus"] = False

    figures_dir.mkdir(parents=True, exist_ok=True)
    for old_png in figures_dir.glob("*.png"):
        old_png.unlink()

    cur = "thb" if currency == "both" else currency
    cur_label = cur.upper()
    asset_order = get_asset_order(data)
    metrics = compute_asset_metrics(data, cur)
    metrics_thb = compute_asset_metrics(data, "thb")
    metrics_usd = compute_asset_metrics(data, "usd")
    prices_q = data["prices_quarterly"][cur][asset_order]
    returns_q = data["returns_quarterly"][cur][asset_order]
    fx_q = data["fx_quarterly"]
    date_range = f"{prices_q.index[0]:%Y-%m-%d} -> {prices_q.index[-1]:%Y-%m-%d}"
    chart_height = max(6.4, len(asset_order) * 0.38)
    period_counts = metrics["Quarters"]

    saved: list[Path] = []

    def save_fig(fig, filename: str, tight_rect=(0, 0.045, 1, 1)) -> None:
        fig.tight_layout(rect=tight_rect)
        path = figures_dir / filename
        fig.savefig(path, dpi=160, bbox_inches="tight")
        saved.append(path)
        if not show:
            plt.close(fig)

    # 1. Normalized Growth (Base = 100) + USD/THB
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(13, 8.5), gridspec_kw={"height_ratios": [3.2, 1]}, sharex=True
    )
    norm_prices = prices_q.div(prices_q.bfill().iloc[0]) * 100.0
    cmap = plt.get_cmap("tab20")
    for idx, col in enumerate(asset_order):
        cagr = metrics.loc[col, "CAGR%"]
        asset_growth = norm_prices[col].dropna()
        ax1.plot(
            asset_growth.index,
            asset_growth,
            label=f"{col} ({cagr:+.1f}%/yr, {period_counts.loc[col]}q)",
            linewidth=1.8,
            color=cmap(idx % 20),
        )
    ax1.set_yscale("log")
    ax1.set_title(f"{len(asset_order)} Assets Cumulative Growth (Base = 100, Log Scale, {cur_label})", fontsize=13, fontweight="bold")
    ax1.set_ylabel("Wealth Index (Log)")
    ax1.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=8.5, frameon=True)
    ax1.grid(True, which="both", alpha=0.35)

    ax2.plot(fx_q.index, fx_q.values, color="#2c3e50", linewidth=2.0)
    ax2.fill_between(fx_q.index, fx_q.values, fx_q.min() * 0.98, alpha=0.12, color="#2c3e50")
    ax2.set_title("USD/THB Exchange Rate (Quarterly)", fontsize=10.5)
    ax2.set_ylabel("THB / USD")
    ax2.grid(True, alpha=0.35)
    _add_footer_formula(
        fig,
        rf"Formula: $\mathrm{{Index}}_t = (P_t / P_0) \times 100$,   $\mathrm{{CAGR}} = (\prod(1+r_q))^{{4/N}} - 1$   ({date_range}; N varies by asset)",
    )
    save_fig(fig, f"01_normalized_growth_{cur}.png")

    # 2. Start -> End & Total Return (%)
    fig, ax = plt.subplots(figsize=(11.5, chart_height))
    tr_sorted = metrics.sort_values("TotalRet%", ascending=True)
    tr_colors = ["#16a34a" if v >= 0 else "#dc2626" for v in tr_sorted["TotalRet%"]]
    bars = ax.barh(tr_sorted.index, tr_sorted["TotalRet%"], color=tr_colors, alpha=0.88)
    ax.axvline(0, color="#475569", linewidth=1)
    ax.set_xscale("symlog", linthresh=10)
    ax.set_title(f"Total Return & Start -> End Prices ({cur_label}, asset-specific windows)", fontsize=12.5, fontweight="bold")
    ax.set_xlabel("Total Return (%) — symmetric log scale")
    ax.set_xlim(
        min(tr_sorted["TotalRet%"].min() * 1.5, -150),
        max(tr_sorted["TotalRet%"].max() * 2.0, 100),
    )
    ax.set_xticks([-100, -10, 0, 10, 100, 1_000, 10_000])
    ax.set_xticklabels(["-100", "-10", "0", "10", "100", "1,000", "10,000"])
    for bar, asset in zip(bars, tr_sorted.index):
        w = bar.get_width()
        s_p = tr_sorted.loc[asset, "StartPrice"]
        e_p = tr_sorted.loc[asset, "EndPrice"]
        periods = int(tr_sorted.loc[asset, "Quarters"])
        label_txt = f"{w:+,.1f}%  ({periods}q, {s_p:,.1f} -> {e_p:,.1f})"
        ax.annotate(
            label_txt,
            (w if w >= 0 else 0, bar.get_y() + bar.get_height() / 2),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            ha="left",
            fontsize=8.3,
            color="#1e293b",
        )
    _add_footer_formula(
        fig,
        r"Formula: $\mathrm{Total\ Return\ (\%)} = (P_{\mathrm{end}} / P_{\mathrm{start}} - 1) \times 100$   (numbers show Start -> End price)",
    )
    save_fig(fig, f"02_total_return_{cur}.png")

    # 3. CAGR (% per year)
    fig, ax = plt.subplots(figsize=(10.5, chart_height))
    cagr_sorted = metrics.sort_values("CAGR%", ascending=True)
    cagr_colors = ["#2563eb" if v >= 0 else "#dc2626" for v in cagr_sorted["CAGR%"]]
    bars = ax.barh(cagr_sorted.index, cagr_sorted["CAGR%"], color=cagr_colors, alpha=0.88)
    ax.axvline(0, color="#475569", linewidth=1)
    ax.set_title(f"Compound Annual Growth Rate: CAGR ({cur_label}, asset-specific windows)", fontsize=13, fontweight="bold")
    ax.set_xlabel("CAGR (% per year)")
    ax.set_xlim(min(cagr_sorted["CAGR%"].min() - 8, -9), cagr_sorted["CAGR%"].max() * 1.18)
    for bar in bars:
        w = bar.get_width()
        ax.text(w + (0.7 if w >= 0 else -0.7), bar.get_y() + bar.get_height() / 2, f"{w:+.2f}%", va="center", ha="left" if w >= 0 else "right", fontsize=8.5, fontweight="bold")
    _add_footer_formula(
        fig,
        r"Formula: $\mathrm{CAGR} = \left(\prod_{t=1}^{N}(1+r_q)\right)^{4/N} - 1$   (N varies by asset)",
    )
    save_fig(fig, f"03_cagr_{cur}.png")

    # 4. Return Rate & Quarterly Return Distribution (Boxplot + Mean)
    fig, ax = plt.subplots(figsize=(11.5, chart_height))
    dist_order = metrics.sort_values("AnnMean%", ascending=True).index
    q_pct = returns_q[dist_order] * 100.0
    bp = ax.boxplot(
        [q_pct[a].dropna().values for a in dist_order],
        vert=False,
        patch_artist=True,
        tick_labels=list(dist_order),
    )
    for patch in bp["boxes"]:
        patch.set_facecolor("#bae6fd")
        patch.set_edgecolor("#0284c7")
        patch.set_linewidth(1.2)
    for med in bp["medians"]:
        med.set_color("#b91c1c")
        med.set_linewidth(1.8)
    ax.axvline(0, color="#475569", linestyle="--", linewidth=1)
    ax.set_title(f"Quarterly Return Distribution & Annualized Mean Return ({cur_label})", fontsize=12.8, fontweight="bold")
    ax.set_xlabel("Quarterly Return (%)")
    ax.set_xlim(-50, 96)
    for idx, asset in enumerate(dist_order, start=1):
        ann_m = metrics.loc[asset, "AnnMean%"]
        ax.text(78, idx, f"Mean: {ann_m:+.1f}%/yr", va="center", ha="left", fontsize=8.3, color="#0f172a", fontweight="bold")
    _add_footer_formula(
        fig,
        r"Formula: $r_q = P_t / P_{t-1} - 1$,   $\bar{r}_{\mathrm{ann}} = \mathrm{mean}(r_q) \times 4$   (box = IQR, red line = median, circles = outlier quarters)",
    )
    save_fig(fig, f"04_return_distribution_{cur}.png")

    # 5. Risk & Volatility (Annualized Volatility %)
    fig, ax = plt.subplots(figsize=(10.5, chart_height))
    vol_sorted = metrics.sort_values("AnnVol%", ascending=True)
    vol_colors = ["#16a34a" if v < 15 else "#f59e0b" if v < 30 else "#dc2626" for v in vol_sorted["AnnVol%"]]
    bars = ax.barh(vol_sorted.index, vol_sorted["AnnVol%"], color=vol_colors, alpha=0.88)
    ax.set_title(f"Risk & Volatility: Annualized Volatility ({cur_label}, Quarterly)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Annualized Volatility (% per year)")
    ax.set_xlim(0, vol_sorted["AnnVol%"].max() * 1.16)
    for bar in bars:
        w = bar.get_width()
        ax.text(w + 0.7, bar.get_y() + bar.get_height() / 2, f"{w:.2f}%", va="center", ha="left", fontsize=8.5, fontweight="bold")
    _add_footer_formula(
        fig,
        r"Formula: $\sigma_{\mathrm{ann}} = \sqrt{\frac{1}{N-1}\sum_{t=1}^{N}(r_q - \bar{r})^2} \times \sqrt{4}$   (N varies by asset)",
    )
    save_fig(fig, f"05_volatility_{cur}.png")

    # 6. Risk vs Return Scatter
    fig, ax = plt.subplots(figsize=(10.5, 6.8))
    colors = ["#2563eb" if n == "USD" else "#d97706" for n in metrics["Native"]]
    ax.scatter(metrics["AnnVol%"], metrics["CAGR%"], s=130, c=colors, alpha=0.85, edgecolors="white", linewidth=1.2)
    offsets = {"GOOGL": (-3.2, 1.4), "AMZN": (0.7, -1.2), "TSM": (0.7, 1.1), "AAPL": (0.7, -1.2)}
    for asset in asset_order:
        dx, dy = offsets.get(asset, (0.6, 0.0))
        ax.annotate(asset, (metrics.loc[asset, "AnnVol%"] + dx, metrics.loc[asset, "CAGR%"] + dy), fontsize=9, va="center")
    ax.axhline(0, color="#64748b", linestyle="--", linewidth=1)
    ax.set_title(f"Risk vs Return (Quarterly Annualized, {cur_label})", fontsize=13, fontweight="bold")
    ax.set_xlabel("Annualized Volatility (%)")
    ax.set_ylabel("CAGR (%)")
    ax.scatter([], [], c="#2563eb", label="Native USD Asset", s=100)
    ax.scatter([], [], c="#d97706", label="Native THB Asset", s=100)
    ax.legend(frameon=True)
    _add_footer_formula(
        fig,
        r"Formula: $\sigma_{\mathrm{ann}} = \mathrm{SD}(r_q) \times \sqrt{4}$,   $\mathrm{CAGR} = (\prod(1+r_q))^{4/N} - 1$   (N varies by asset)",
    )
    save_fig(fig, f"06_risk_return_{cur}.png")

    # 7. Risk-Adjusted Return (Sharpe Ratio)
    fig, ax = plt.subplots(figsize=(10.5, chart_height))
    sr_sorted = metrics.sort_values("Sharpe", ascending=True)
    sr_colors = ["#2563eb" if v >= 1.0 else "#0ea5e9" if v >= 0.5 else "#64748b" if v >= 0 else "#dc2626" for v in sr_sorted["Sharpe"]]
    bars = ax.barh(sr_sorted.index, sr_sorted["Sharpe"], color=sr_colors, alpha=0.88)
    ax.axvline(0, color="#475569", linewidth=1)
    ax.set_title(f"Risk-Adjusted Return: Sharpe Ratio ({cur_label}, rf = 0)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Sharpe Ratio")
    ax.set_xlim(min(sr_sorted["Sharpe"].min() - 0.25, -0.25), sr_sorted["Sharpe"].max() * 1.18)
    for bar in bars:
        w = bar.get_width()
        ax.text(w + (0.025 if w >= 0 else -0.025), bar.get_y() + bar.get_height() / 2, f"{w:.2f}", va="center", ha="left" if w >= 0 else "right", fontsize=8.5, fontweight="bold")
    _add_footer_formula(
        fig,
        r"Formula: $\mathrm{Sharpe} = (\bar{r}_{\mathrm{ann}} - r_f) / \sigma_{\mathrm{ann}}$,   where $\bar{r}_{\mathrm{ann}} = \mathrm{mean}(r_q) \times 4,\ \ r_f = 0$",
    )
    save_fig(fig, f"07_sharpe_ratio_{cur}.png")

    # 8. Max Drawdown Comparison
    fig, ax = plt.subplots(figsize=(10.5, chart_height))
    dd_sorted = metrics["MaxDD%"].sort_values()
    bar_colors = ["#dc2626" if v <= -35 else "#f59e0b" if v <= -20 else "#16a34a" for v in dd_sorted.values]
    bars = ax.barh(dd_sorted.index, dd_sorted.values, color=bar_colors, alpha=0.88)
    ax.set_title(f"Maximum Drawdown Comparison ({cur_label}, Quarterly)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Max Drawdown (%)")
    ax.set_xlim(min(dd_sorted.values) * 1.18, 2)
    for bar in bars:
        w = bar.get_width()
        ax.text(w - 0.8, bar.get_y() + bar.get_height() / 2, f"{w:.1f}%", va="center", ha="right", color="#1e293b", fontsize=8.5, fontweight="bold")
    _add_footer_formula(
        fig,
        r"Formula: $\mathrm{DD}_t = W_t / \max_{s \leq t}(W_s) - 1$,   $\mathrm{Max\ DD} = \min_t(\mathrm{DD}_t)$",
    )
    save_fig(fig, f"08_max_drawdown_{cur}.png")

    # 9. Correlation Heatmap
    corr = returns_q.corr()
    fig, ax = plt.subplots(figsize=(max(10.5, len(asset_order) * 0.58), max(8.8, len(asset_order) * 0.5)))
    ax.grid(False)
    im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1.0, vmax=1.0)
    ax.set_xticks(range(len(asset_order)))
    ax.set_yticks(range(len(asset_order)))
    ax.set_xticklabels(asset_order, rotation=45, ha="right", fontsize=9)
    ax.set_yticklabels(asset_order, fontsize=9)
    for i in range(len(asset_order)):
        for j in range(len(asset_order)):
            val = corr.iloc[i, j]
            txt_color = "white" if abs(val) > 0.55 else "#1e293b"
            ax.text(j, i, f"{val:.2f}", ha="center", va="center", color=txt_color, fontsize=7.8)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    ax.set_title(f"Quarterly Return Correlation Matrix ({cur_label}, pairwise overlaps)", fontsize=13, fontweight="bold")
    _add_footer_formula(
        fig,
        r"Formula: $\rho_{ij} = \mathrm{Cov}(r_i, r_j) / (\sigma_i \sigma_j)$   |   Pairwise complete quarters; sample windows vary by pair",
    )
    save_fig(fig, f"09_correlation_{cur}.png")

    # 10. Currency / FX Impact (THB vs USD)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, chart_height), sharey=True)
    order_fx = metrics_thb.sort_values("CAGR%", ascending=True).index
    y_pos = np.arange(len(order_fx))
    h = 0.36
    ax1.barh(y_pos + h / 2, metrics_thb.loc[order_fx, "CAGR%"], height=h, color="#0284c7", label="THB Basis")
    ax1.barh(y_pos - h / 2, metrics_usd.loc[order_fx, "CAGR%"], height=h, color="#f59e0b", label="USD Basis")
    ax1.axvline(0, color="#475569", linewidth=1)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(order_fx)
    ax1.set_title("CAGR: THB vs USD (% per year)", fontsize=11.5, fontweight="bold")
    ax1.set_xlabel("CAGR (%)")
    ax1.legend(loc="lower right", frameon=True)

    ax2.barh(y_pos + h / 2, metrics_thb.loc[order_fx, "AnnVol%"], height=h, color="#0284c7", label="THB Basis")
    ax2.barh(y_pos - h / 2, metrics_usd.loc[order_fx, "AnnVol%"], height=h, color="#f59e0b", label="USD Basis")
    ax2.set_title("Volatility: THB vs USD (% per year)", fontsize=11.5, fontweight="bold")
    ax2.set_xlabel("Annualized Volatility (%)")
    ax2.legend(loc="lower right", frameon=True)
    shv_idx = list(order_fx).index("SHV")
    ax2.annotate(
        f"FX Risk: {metrics_usd.loc['SHV', 'AnnVol%']:.2f}% -> {metrics_thb.loc['SHV', 'AnnVol%']:.2f}%",
        xy=(metrics_thb.loc["SHV", "AnnVol%"] + 0.4, shv_idx + h / 2),
        xytext=(19.5, shv_idx + 0.05),
        arrowprops=dict(arrowstyle="->", color="#1e293b"),
        fontsize=8.8,
        fontweight="bold",
        color="#0f172a",
    )
    fig.suptitle(
        f"USD/THB Currency Impact ({fx_q.iloc[0]:.2f} -> {fx_q.iloc[-1]:.2f}, {(fx_q.iloc[-1]/fx_q.iloc[0]-1)*100:+.1f}%)",
        fontsize=13,
        fontweight="bold",
    )
    _add_footer_formula(
        fig,
        r"Formula: $1 + r_{\mathrm{THB}} = (1 + r_{\mathrm{USD}})(1 + r_{\mathrm{FX}})$,   $\sigma_{\mathrm{THB}}^2 \approx \sigma_{\mathrm{USD}}^2 + \sigma_{\mathrm{FX}}^2 + 2\,\mathrm{Cov}(r_{\mathrm{USD}}, r_{\mathrm{FX}})$",
    )
    save_fig(fig, "10_fx_impact_thb_vs_usd.png", tight_rect=(0, 0.05, 1, 0.94))

    # Portfolio metrics must use one shared history window for all assets.
    common_returns = returns_q.dropna()
    common_start = common_returns.index[0].strftime("%Y-%m-%d")
    common_end = common_returns.index[-1].strftime("%Y-%m-%d")
    common_metrics = pd.DataFrame(
        {
            "AnnMean%": common_returns.mean() * 4.0 * 100.0,
            "AnnVol%": common_returns.std(ddof=1) * np.sqrt(4.0) * 100.0,
        }
    )
    ef = _solve_efficient_frontier(common_returns)
    fig, ax = plt.subplots(figsize=(10.5, 6.8))
    ax.plot(ef["ef_vols"], ef["ef_rets"], color="#0284c7", linewidth=2.6, label="Efficient Frontier (Long-Only)")
    ax.scatter(common_metrics["AnnVol%"], common_metrics["AnnMean%"], s=90, c="#64748b", alpha=0.75, label=f"{len(asset_order)} Individual Assets")
    for a in asset_order:
        dx, dy = offsets.get(a, (0.6, 0.0))
        ax.annotate(a, (common_metrics.loc[a, "AnnVol%"] + dx, common_metrics.loc[a, "AnnMean%"] + dy), fontsize=8.5, color="#334155", va="center")
    ax.scatter(*ef["gmvp"][:2], s=180, marker="D", c="#16a34a", edgecolors="black", zorder=5, label=f"GMVP (Vol {ef['gmvp'][0]:.1f}%, Ret {ef['gmvp'][1]:.1f}%, SR {ef['gmvp'][2]:.2f})")
    ax.scatter(*ef["sharpe"][:2], s=230, marker="*", c="#f59e0b", edgecolors="black", zorder=6, label=f"Max Sharpe (Vol {ef['sharpe'][0]:.1f}%, Ret {ef['sharpe'][1]:.1f}%, SR {ef['sharpe'][2]:.2f})")
    ax.scatter(*ef["eq"][:2], s=140, marker="s", c="#7c3aed", edgecolors="black", zorder=5, label=f"Equal Weight 1/{len(asset_order)} (Vol {ef['eq'][0]:.1f}%, Ret {ef['eq'][1]:.1f}%, SR {ef['eq'][2]:.2f})")
    ax.set_title(
        f"Portfolio Optimization: Efficient Frontier ({cur_label}, Long-Only, "
        f"Common Period {common_start} -> {common_end})",
        fontsize=13,
        fontweight="bold",
    )
    ax.set_xlabel("Portfolio Volatility (% per year)")
    ax.set_ylabel("Portfolio Expected Return (% per year)")
    ax.legend(loc="upper left", fontsize=8.8, frameon=True)
    _add_footer_formula(
        fig,
        r"Formula: $\mu_p = \mathbf{w}^T\boldsymbol{\mu}$,   $\sigma_p = \sqrt{\mathbf{w}^T\Sigma\mathbf{w}}$,   $\sum w_i = 1,\ w_i \geq 0$",
    )
    save_fig(fig, f"11_efficient_frontier_{cur}.png")

    if show:
        plt.show()

    return saved
