# Portfolio model research — fixed and dynamic universe

ผลด้านล่างสร้างจากข้อมูลในเครื่อง (`2016-12-01` ถึง `2026-12-01`) และโมเดลใน `src/portfolio.py`.

## กติกาที่ใช้
- Walk-forward: ใช้ข้อมูลก่อนวันตัดสินใจเท่านั้น; rebalance ทุก 3 เดือน.
- Long-only, transaction cost **15 bps ต่อมูลค่าซื้อขาย**, risk-free 2.0% ต่อปี.
- Dynamic fund universe: เริ่มทดสอบเมื่อมีอย่างน้อย 2 สินทรัพย์และแต่ละตัวผ่านประวัติขั้นต่ำ **12 เดือน**; ช่วงฝึกขยายตามข้อมูลที่มีจนถึง 36 เดือน แล้วใช้ rolling 36 เดือน; ห้าม zero-fill.
- เพดาน robust แบบ adaptive: ใช้ 25% เมื่อมีอย่างน้อย 4 สินทรัพย์; universe ที่เล็กกว่านั้นใช้ไม่เกิน 1.5 เท่าของ equal-weight.
- Markowitz Max-Sharpe ใช้ MinVol fallback เฉพาะวันที่ไม่มีสินทรัพย์ใดมีผลตอบแทนคาดหวังเกิน Rf; วัน fallback บันทึกใน `dataset_b_dynamic/fallbacks.json`.
- ผล holdout ในโฟลเดอร์ Dataset A เคยถูกเปิดตรวจแล้ว จึงเป็น **exploratory/reused holdout** ไม่ใช่ fresh confirmatory test.
- กราฟและตารางสรุปหลักแสดงตัวแทนหนึ่งโมเดลต่อ family พร้อม Equal Weight; ผล variants ทั้งหมดเก็บไว้ในไฟล์ CSV.

## Fixed-universe runs
ผลเหล่านี้คงจำนวนสินทรัพย์ตลอดช่วงทดสอบ และไม่ควรเอาไปเทียบผลตอบแทนสะสมกับ Dynamic Universe โดยตรง เพราะช่วงเวลาและ universe ต่างกัน.

## Dataset A — Core Assets (14 Assets) (`dataset_a/`)
- **จำนวนสินทรัพย์:** 14 ตัว — `MSFT, AAPL, NVDA, GOOGL, AMZN, META, TSM, AVGO, JNJ, SHV, TLT, SCB_SP500, SCB_SET50, KT_GOLD`
- **ช่วงข้อมูลร่วม:** `2016-12-31` → `2026-11-30` (120 เดือน)
- **ช่วงทดสอบ:** `2021-12-31` → `2026-11-30` (60 เดือน; train 60 เดือน)

| model | annual_return_pct | annual_vol_pct | sharpe | sortino | max_drawdown_pct | cumulative_pct | avg_turnover_pct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| markowitz | 17.131 | 15.857 | 0.955 | 1.707 | -24.419 | 120.473 | 27.495 |
| black_litterman_shrink | 17.972 | 16.158 | 0.985 | 1.825 | -22.491 | 128.506 | 12.011 |
| risk_parity | 10.400 | 8.650 | 0.960 | 1.761 | -14.463 | 63.999 | 9.252 |
| hrp | 9.556 | 6.790 | 1.088 | 2.229 | -9.536 | 57.830 | 16.397 |
| equal_weight | 16.554 | 15.923 | 0.920 | 1.639 | -24.410 | 115.101 | 5.000 |

กราฟ: `cumulative_return.png`, `drawdown.png`, `latest_allocation.png`, `metrics_comparison.png`, `cumulative_return_small_multiples.png`, `drawdown_small_multiples.png`

Figures show one representative per model family (Markowitz, Black–Litterman, Risk Parity, HRP) plus Equal Weight; full variant results remain in CSV files.


---

## Dataset B — CMU PVD / KTAM Funds (5 Assets) (`dataset_b/`)
- **จำนวนสินทรัพย์:** 5 ตัว — `KT_PIF_A, KT_BOND, PVDKTFIX_1Y3Y, PVDKTSS, KT_GEQ_A`
- **ช่วงข้อมูลร่วม:** `2021-07-31` → `2026-11-30` (65 เดือน)
- **ช่วงทดสอบ:** `2024-07-31` → `2026-11-30` (29 เดือน; train 36 เดือน)

| model | annual_return_pct | annual_vol_pct | sharpe | sortino | max_drawdown_pct | cumulative_pct | avg_turnover_pct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| markowitz | 4.329 | 6.539 | 0.375 | 0.582 | -4.546 | 10.784 | 35.455 |
| black_litterman_shrink | 3.817 | 3.815 | 0.478 | 0.693 | -2.927 | 9.476 | 11.999 |
| risk_parity | 2.445 | 1.557 | 0.276 | 0.363 | -1.336 | 6.010 | 11.870 |
| hrp | 2.012 | 0.815 | -0.004 | -0.005 | -0.679 | 4.931 | 12.346 |
| equal_weight | 3.853 | 3.693 | 0.502 | 0.729 | -2.824 | 9.568 | 10.000 |

กราฟ: `cumulative_return.png`, `drawdown.png`, `latest_allocation.png`, `metrics_comparison.png`, `cumulative_return_small_multiples.png`, `drawdown_small_multiples.png`

Figures show one representative per model family (Markowitz, Black–Litterman, Risk Parity, HRP) plus Equal Weight; full variant results remain in CSV files.


---

## Dataset A — Reused 24-month holdout (exploratory)
- Validation-only selected model: `hrp`; validation period `2021-12-31` → `2024-11-30`.
- Holdout period `2024-12-31` → `2026-11-30` (24 months), with 15 bps cost.
- **Not a fresh confirmatory holdout:** these results were previously inspected during model development.

| model | is_selected | annual_return_pct | annual_vol_pct | sharpe | max_drawdown_pct | avg_turnover_pct |
| --- | --- | --- | --- | --- | --- | --- |
| markowitz | False | 22.379 | 14.130 | 1.366 | -8.458 | 26.043 |
| black_litterman_shrink | False | 17.080 | 14.608 | 1.018 | -9.275 | 20.163 |
| risk_parity | False | 15.029 | 7.989 | 1.550 | -3.142 | 17.601 |
| hrp | True | 13.737 | 6.621 | 1.684 | -2.106 | 25.121 |
| equal_weight | False | 17.657 | 14.017 | 1.091 | -9.165 | 12.500 |

---

## Dataset B — Dynamic Expanding Universe (`dataset_b_dynamic/`)
- กองทุน: `KT_PIF_A, KT_BOND, PVDKTFIX_1Y3Y, PVDKTSS, KT_GEQ_A`
- ข้อมูลรายเดือน: `2017-01-31` → `2026-11-30`; out-of-sample เริ่ม `2018-01-31` ถึง `2026-11-30` (107 เดือน).
- Universe schedule ตามจำนวนกองทุนที่เข้าเกณฑ์:
| asset_count | first_date | last_date | months |
| --- | --- | --- | --- |
| 2 | 2018-01-31 00:00:00 | 2020-08-31 00:00:00 | 32 |
| 4 | 2020-09-30 00:00:00 | 2022-06-30 00:00:00 | 22 |
| 5 | 2022-07-31 00:00:00 | 2026-11-30 00:00:00 | 53 |
- Models ที่คำนวณไม่สำเร็จ: `{}`
- Fallback dates: `{'markowitz': ['2022-01-31', '2022-04-30', '2022-07-31', '2022-10-31', '2023-01-31', '2023-04-30', '2023-07-31', '2023-10-31', '2024-01-31']}`

| model | annual_return_pct | annual_vol_pct | sharpe | sortino | max_drawdown_pct | cumulative_pct | avg_turnover_pct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| markowitz | 3.344 | 8.424 | 0.197 | 0.265 | -18.945 | 34.085 | 30.603 |
| black_litterman_shrink | 1.802 | 5.333 | -0.013 | -0.017 | -12.294 | 17.263 | 7.229 |
| risk_parity | 2.077 | 3.572 | 0.034 | 0.047 | -6.311 | 20.113 | 9.692 |
| hrp | 1.932 | 2.698 | -0.018 | -0.027 | -3.941 | 18.605 | 11.250 |
| equal_weight | 2.585 | 5.543 | 0.128 | 0.174 | -10.322 | 25.550 | 6.486 |

ไฟล์ dynamic: `cumulative_return.png`, `drawdown.png`, กราฟ metric รายตัว, `performance_metrics.csv`, `minimum_history_sensitivity.csv` (12/24/36 เดือน), `universe_schedule.csv`, `universe_by_month.csv`, `input_returns_monthly.csv`, `monthly_returns.csv`, และน้ำหนัก rebalance.
กราฟอ่านรายโมเดล: `cumulative_return_small_multiples.png` และ `drawdown_small_multiples.png` ในแต่ละโฟลเดอร์ แสดงแยก panel และเทียบ Equal Weight ด้วยเส้นประ.
ความไวต่อต้นทุน: `cost_sensitivity.csv` และ `cost_sensitivity.png` เปรียบเทียบ 0/15/30/50 bps บนช่วงเวลาและ universe เดียวกัน; เป็น scenario analysis ไม่ใช่ holdout ใหม่.
