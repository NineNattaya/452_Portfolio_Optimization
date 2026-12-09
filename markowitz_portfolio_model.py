from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf

# ==============================================================================
# 1. ค้นหาโฟลเดอร์หลักและดึงข้อมูลผลตอบแทนรายไตรมาส (THB)
# ==============================================================================
CURRENT_DIR = Path(__file__).resolve().parent

if (CURRENT_DIR / "portfolio-optimization").exists():
    PROJECT_ROOT = CURRENT_DIR / "portfolio-optimization"
elif (CURRENT_DIR.parent / "data").exists():
    PROJECT_ROOT = CURRENT_DIR.parent
else:
    PROJECT_ROOT = CURRENT_DIR

RETURNS_PATH = PROJECT_ROOT / "data" / "processed" / "quarterly" / "returns_quarterly_thb.csv"
REPORTS_DIR = PROJECT_ROOT / "reports"

ASSETS = [
    "MSFT", "AAPL", "NVDA", "GOOGL", "AMZN", "META", "TSM", "AVGO",
    "JNJ", "SHV", "TLT", "SCB_SP500", "SCB_SET50", "KT_GOLD"
]

q_returns = pd.read_csv(RETURNS_PATH, index_col=0, parse_dates=True)[ASSETS].dropna()
print(f"โหลดข้อมูลสำเร็จ: {q_returns.shape[0]} ไตรมาส, {q_returns.shape[1]} สินทรัพย์\n")

# ==============================================================================
# 2. คำนวณ Input ของ Markowitz (Expected Return & Ledoit-Wolf Covariance)
# ==============================================================================
mu = q_returns.mean() * 4  # Annualized Mean Return
lw = LedoitWolf().fit(q_returns.values)
S = pd.DataFrame(lw.covariance_ * 4, index=ASSETS, columns=ASSETS)  # Annualized Covariance

n_assets = len(ASSETS)
RF_RATE = 0.02  # Risk-Free Rate 2% ต่อปี

def portfolio_stats(weights, mu_vec, cov_mat, rf=RF_RATE):
    ret = np.dot(weights, mu_vec)
    vol = np.sqrt(np.dot(weights.T, np.dot(cov_mat, weights)))
    sharpe = (ret - rf) / vol if vol > 0 else 0.0
    return ret, vol, sharpe

# ==============================================================================
# 3. รัน Markowitz Optimization ด้วย SciPy (SLSQP)
# ==============================================================================
bounds = tuple((0.0, 1.0) for _ in range(n_assets))
weight_constraint = {"type": "eq", "fun": lambda w: np.sum(w) - 1.0}
init_w = np.ones(n_assets) / n_assets

# พอร์ตที่ 1: Maximize Sharpe Ratio
res_sharpe = minimize(
    lambda w: -portfolio_stats(w, mu.values, S.values, RF_RATE)[2],
    init_w,
    method="SLSQP",
    bounds=bounds,
    constraints=weight_constraint,
    options={"ftol": 1e-12, "maxiter": 1000}
)
w_sharpe = pd.Series(res_sharpe.x, index=ASSETS)
w_sharpe[w_sharpe < 1e-4] = 0.0
w_sharpe /= w_sharpe.sum()
perf_sharpe = portfolio_stats(w_sharpe.values, mu.values, S.values, RF_RATE)

# พอร์ตที่ 2: Minimum Volatility
res_minvol = minimize(
    lambda w: portfolio_stats(w, mu.values, S.values, RF_RATE)[1],
    init_w,
    method="SLSQP",
    bounds=bounds,
    constraints=weight_constraint,
    options={"ftol": 1e-12, "maxiter": 1000}
)
w_minvol = pd.Series(res_minvol.x, index=ASSETS)
w_minvol[w_minvol < 1e-4] = 0.0
w_minvol /= w_minvol.sum()
perf_minvol = portfolio_stats(w_minvol.values, mu.values, S.values, RF_RATE)

# ==============================================================================
# 4. แสดงผลตารางสัดส่วนการลงทุนและประสิทธิภาพพอร์ต
# ==============================================================================
weights_table = pd.DataFrame({
    "Max Sharpe (%)": (w_sharpe * 100).round(2),
    "Min Volatility (%)": (w_minvol * 100).round(2)
})

metrics_table = pd.DataFrame({
    "Max Sharpe Portfolio": {
        "Expected Return (%/yr)": round(perf_sharpe[0] * 100, 2),
        "Annual Volatility (%/yr)": round(perf_sharpe[1] * 100, 2),
        "Sharpe Ratio": round(perf_sharpe[2], 2),
    },
    "Min Volatility Portfolio": {
        "Expected Return (%/yr)": round(perf_minvol[0] * 100, 2),
        "Annual Volatility (%/yr)": round(perf_minvol[1] * 100, 2),
        "Sharpe Ratio": round(perf_minvol[2], 2),
    }
}).T

print("=== 1. สัดส่วนการลงทุน (Portfolio Weights) ===")
print(weights_table)
print("\n=== 2. ตัวชี้วัดประสิทธิภาพพอร์ต (Performance Metrics) ===")
print(metrics_table)

# ==============================================================================
# 5. บันทึกผลลัพธ์และวาดกราฟ Efficient Frontier
# ==============================================================================
REPORTS_DIR.mkdir(exist_ok=True)
weights_table.to_csv(REPORTS_DIR / "markowitz_weights.csv")

# คำนวณจุดบนเส้น Efficient Frontier (ไล่ระดับ Target Return 40 จุด)
target_returns = np.linspace(perf_minvol[0], mu.max(), 40)
frontier_vols = []
frontier_rets = []

for target in target_returns:
    cons = (
        weight_constraint,
        {"type": "eq", "fun": lambda w, t=target: np.dot(w, mu.values) - t}
    )
    res = minimize(
        lambda w: portfolio_stats(w, mu.values, S.values, RF_RATE)[1],
        init_w,
        method="SLSQP",
        bounds=bounds,
        constraints=cons,
        options={"ftol": 1e-10, "maxiter": 500}
    )
    if res.success:
        frontier_vols.append(res.fun)
        frontier_rets.append(target)

fig, ax = plt.subplots(figsize=(9, 6))
ax.plot(np.array(frontier_vols) * 100, np.array(frontier_rets) * 100, "b-", linewidth=2, label="Efficient Frontier")

# พล็อตสินทรัพย์รายตัว
asset_vols = np.sqrt(np.diag(S.values)) * 100
asset_rets = mu.values * 100
ax.scatter(asset_vols, asset_rets, c="gray", alpha=0.6, label="Individual Assets")
for i, txt in enumerate(ASSETS):
    ax.annotate(txt, (asset_vols[i], asset_rets[i]), fontsize=8, xytext=(4, 2), textcoords="offset points")

# พล็อตจุด Max Sharpe และ Min Volatility
ax.scatter(perf_sharpe[1] * 100, perf_sharpe[0] * 100, marker="*", s=220, c="r", zorder=5, label="Max Sharpe")
ax.scatter(perf_minvol[1] * 100, perf_minvol[0] * 100, marker="o", s=120, c="g", zorder=5, label="Min Volatility")

ax.set_title("Markowitz Efficient Frontier (THB, Quarterly Annualized)")
ax.set_xlabel("Annualized Volatility (%)")
ax.set_ylabel("Expected Annual Return (%)")
ax.grid(True, linestyle="--", alpha=0.5)
ax.legend()
plt.tight_layout()
plt.savefig(REPORTS_DIR / "markowitz_efficient_frontier.png", dpi=150)
plt.show()