# Portfolio Optimization & Interactive Dashboard

เว็บแอปพลิเคชันวิเคราะห์การลงทุนและจัดพอร์ต (Streamlit) พร้อมชุดข้อมูล สคริปต์วิจัย กราฟ EDA และผลทดสอบแบบจำลอง Walk-forward
- **สินทรัพย์ทั้งหมด:** **19 ตัว** (หุ้น/ETF สหรัฐ 11 ตัว + กองทุนไทย/กองทุนสำรองเลี้ยงชีพ มช. 8 ตัว)
- **สกุลเงิน:** บาท (`THB`) — หุ้น/ETF สหรัฐแปลงจาก USD ด้วยอัตราแลกเปลี่ยน `USD/THB` (Federal Reserve H.10)
- **ช่วงข้อมูลมาตรฐานทั้งโครงการ:** **`2016-12-01` ถึง `2026-12-01`** (10 ปีเต็ม; ตัดเดือนที่ยังไม่ครบออกจึงสิ้นสุดเดือนเต็มล่าสุดที่ `2026-11-30`)

---

## 1. วิธีใช้งาน (รันจากโฟลเดอร์ root)

```powershell
# 1. ติดตั้งแพ็กเกจ (ทำครั้งแรกครั้งเดียว)
pip install -r requirements.txt

# 2. เปิดเว็บ Interactive Dashboard (Streamlit)
python -m streamlit run app.py

# 3. (ไม่บังคับ) รัน REST API
uvicorn api:app

# 4. รันสร้างกราฟ EDA 11 ภาพ + CSV (ทั้งรายเดือนและรายไตรมาส)
python research/generate_eda_reports.py

# 5. รันทดสอบแบบจำลอง Walk-forward แยก Dataset A (14 ตัว) และ Dataset B (กองทุน มช. 5 ตัว)
python research/run_datasets.py

# 6. รัน Unit Test (Backend)
python -m pytest tests/test_all.py
```

> **หมายเหตุสำหรับ Windows:** หากพิมพ์ `streamlit` ตรง ๆ แล้วขึ้นไม่รู้จักคำสั่ง ให้ใช้ `python -m streamlit run app.py` แทนครับ

---

## 2. แผนผังไฟล์และโฟลเดอร์ (อันไหนคืออะไร ทำหน้าที่อะไร)

```text
452_Portfolio_Optimization/
├── app.py                   # เว็บแอปหลัก (Streamlit)
├── api.py                   # REST API (ตรวจเงื่อนไข 5–8 สินทรัพย์ฝั่ง server)
├── requirements.txt         # รายชื่อ Python library ที่ต้องติดตั้ง
├── README.md                # คู่มือหลักของโปรเจกต์ (ไฟล์นี้)
├── .streamlit/config.toml   # ตั้งค่าธีม/หน้าตาเริ่มต้นของ Streamlit
│
├── assets/logos/            # ไฟล์โลโก้แบรนด์หุ้นสำหรับแสดงบนการ์ดในหน้าเว็บ
│
├── data/
│   ├── raw/                 # ข้อมูลดิบต้นฉบับ (ห้ามแก้ไฟล์นี้)
│   │   ├── stock_data_10years.xlsx   # ราคาปิดหุ้น/ETF และ NAV กองทุนทั้ง 19 ตัว
│   │   └── usdthb.csv                # อัตราแลกเปลี่ยน USD/THB (1981–2026)
│   └── processed/           # ข้อมูลที่แปลงเป็น THB และตัดช่วง 2016-12-01..2026-12-01 แล้ว
│       ├── asset_summary.csv         # สรุปคุณภาพข้อมูลและช่วงวันที่ของทั้ง 19 ตัว
│       ├── prices_daily_thb.csv      # ราคาปิดรายวัน (THB)
│       ├── monthly/                  # ชุดรายเดือน (120 / 87 / 65 เดือน)
│       │   ├── prices_monthly_thb.csv
│       │   ├── returns_monthly_thb.csv
│       │   ├── summary_stats_monthly.csv
│       │   └── correlation_monthly_thb.csv
│       └── quarterly/                # ชุดรายไตรมาส (40 / 29 / 21 ไตรมาส)
│           ├── prices_quarterly_thb.csv
│           ├── returns_quarterly_thb.csv
│           ├── summary_stats_quarterly.csv
│           └── correlation_quarterly_thb.csv
│
├── src/                     # โค้ดหลัก (Engine) ของทั้งแอปและงานวิจัย
│   ├── data.py              # โหลด Excel + CSV, แปลง USD→THB, ตัดช่วง 2016-12-01..2026-12-01
│   ├── analysis.py          # คำนวณตัวชี้วัด (Return, Vol, Sharpe, MDD, VaR, ES) และค่าพยากรณ์
│   ├── portfolio.py         # โมเดลจัดพอร์ต 4 ตัว + 1/N, Walk-forward Backtest, ระบบเลือกโมเดลอัตโนมัติ
│   ├── assets.py            # ข้อมูลชื่อเต็ม ประเภท สี และพาธโลโก้ของสินทรัพย์ทั้ง 19 ตัว
│   ├── ui.py                # ส่วนแสดงผลหน้าเว็บ (CSS, Dark/Light theme, การ์ด, กราฟ Plotly)
│   └── icons.json           # ไอคอน SVG (Lucide) ที่ใช้ในหน้าเว็บ
│
├── reports/                 # ผลลัพธ์พร้อมนำไปใส่รายงาน/สไลด์นำเสนอ
│   ├── figures/             # กราฟ EDA 11 ภาพ (ทศนิยม 3 ตำแหน่ง)
│   │   ├── README.md        # คู่มืออ่านกราฟ EDA + สูตรคำนวณครบ 11 ภาพ
│   │   ├── monthly/         # กราฟรายเดือน (01..11_*.png + README.md)
│   │   └── quarterly/       # กราฟรายไตรมาส (01..11_*.png + README.md)
│   └── models/              # ผลรัน Backtest แยก 2 ชุดวิจัย (Dataset A & Dataset B)
│       ├── README.md        # คู่มือสูตร ตัวแปร วิธีอ่านกราฟ และการวิเคราะห์ผลลัพธ์ละเอียด
│       ├── dataset_a/       # หุ้น/ETF/กองทุนหลัก 14 ตัว (train 60M / test 60M)
│       └── dataset_b/       # กองทุนสำรองเลี้ยงชีพ มช. / KTAM 5 ตัว (train 36M / test 29M)
│
├── research/                # สคริปต์รันวิจัยและผลทดสอบเดิม
│   ├── generate_eda_reports.py  # สร้างกราฟใน reports/figures/ และ CSV ใน data/processed/
│   ├── run_datasets.py          # รัน Backtest แยก Dataset A/B ลง reports/models/
│   ├── run.py                   # สคริปต์เดิม: สุ่มพอร์ต 30 ชุดเพื่อหาโมเดลหลัก -> REPORT.md, results.xlsx
│   ├── selection_report.py      # สคริปต์เดิม: ทดสอบระบบเลือกโมเดลอัตโนมัติ -> selection_summary.md
│   ├── REPORT.md, results.xlsx, all_runs.csv, production_model.json
│   ├── selection_summary.md, selection_report.csv, selection_summary.csv
│   ├── cumulative.png, drawdown.png, return.png, risk.png
│   └── selection_runs/          # (gitignored) log JSON จริงทุกครั้งที่ผู้ใช้กด Analyze บนเว็บ
│
└── tests/                   # ชุดทดสอบอัตโนมัติ
    ├── test_all.py          # ทดสอบ Backend (ข้อมูล, โมเดล, no look-ahead, API)
    └── test_ui.py           # ทดสอบหน้าเว็บ Streamlit
```

---

## 3. อยากดูอะไร ให้เปิดไฟล์ไหน?

| สิ่งที่ต้องการดู | ให้เปิดที่ |
|---|---|
| **ใช้งานหน้าเว็บจริง** (5 หน้า: Overview, Stock Analysis, Stock Comparison, Portfolio Builder, Portfolio Comparison) | รัน `python -m streamlit run app.py` |
| **ดูภาพรวมสินทรัพย์ 19 ตัว (กราฟ 01–11)** | [`reports/figures/README.md`](reports/figures/README.md) แล้วดูภาพใน `monthly/` หรือ `quarterly/` |
| **ดูตารางสถิติ/ราคา/ผลตอบแทน CSV** | `data/processed/monthly/` หรือ `data/processed/quarterly/` |
| **ดูผลรันโมเดล 4 ตัว + `1/N` (แยก 14 ตัว กับกองทุน มช. 5 ตัว)** | [`reports/models/README.md`](reports/models/README.md) และกราฟใน `dataset_a/`, `dataset_b/` |
| **เช็คว่าหน้าเว็บเลือกโมเดลไหนและคะแนนเท่าไร** | `research/selection_runs/<ชื่อหุ้นที่เลือก>_h<เดือน>.json` |

---

## 4. โมเดลที่ใช้และวิธีเลือกโมเดลอัตโนมัติบนหน้าเว็บ

### แบบจำลองทั้ง 4 ตัว + Benchmark (`src/portfolio.py`)
1. **Markowitz (`markowitz`):** หาพอร์ต Max Sharpe Ratio (Long-only, `Ledoit-Wolf covariance`)
2. **Black-Litterman (`black_litterman`):** ผสม Prior น้ำหนักเท่ากัน (`1/N`) กับ Views โมเมนตัม 12 เดือน (`He & Litterman, 1999`)
3. **Risk Parity (`risk_parity`):** แบ่งน้ำหนักให้ทุกสินทรัพย์รับความเสี่ยงเท่ากัน (`Spinu, 2013` convex formulation)
4. **Hierarchical Risk Parity (`hrp`):** จัดกลุ่มสินทรัพย์แบบ Single-linkage Clustering และแบ่งน้ำหนักแบบ Recursive Bisection (`López de Prado, 2016`)
5. **Equal Weight (`equal_weight`):** แบ่งเงินเท่ากัน `1/N` เป็นเกณฑ์อ้างอิง (`DeMiguel et al., 2009`)

*(ดูสูตรคณิตศาสตร์ ตัวแปร และวิธีอ่านกราฟทั้งหมดแบบละเอียดได้ที่ [`reports/models/README.md`](reports/models/README.md))*

### การเลือกโมเดลอัตโนมัติเมื่อผู้ใช้กด Analyze บนหน้าเว็บ
ทุกครั้งที่ผู้ใช้เลือกสินทรัพย์ **5–8 ตัว** และระยะเวลาลงทุน (`1, 3, 6, 12` เดือน) ระบบจะ **รัน Walk-forward Backtest จริง** (`train = 36 เดือน`, ปรับพอร์ตทุก `min(horizon, 3)` เดือน, ไม่มี look-ahead) แล้วจัดอันดับ 4 โมเดลด้วยคะแนนถ่วงน้ำหนัก:

| เกณฑ์ | น้ำหนัก | ทิศทาง |
|---|---:|---|
| Sharpe Ratio (`Rf = 2%`) | `20%` | มากดีกว่า |
| Sharpe ของครึ่งเวลาที่แย่กว่า (`sharpe_worst_half`) | `20%` | มากดีกว่า |
| Max Drawdown | `15%` | ใกล้ `0` ดีกว่า |
| Turnover (ความนิ่งของน้ำหนัก) | `15%` | น้อยดีกว่า |
| Annual Return | `10%` | มากดีกว่า |
| Annual Volatility | `10%` | น้อยดีกว่า |
| Expected Shortfall 95% (`es_h`) | `10%` | น้อยดีกว่า |

- หากช่วงทดสอบ < `24` เดือน, คำนวณสำเร็จ < `2` โมเดล, หรือไม่มีโมเดลใด `Sharpe > 0` ระบบจะแจ้งว่า **"หลักฐานไม่เพียงพอ"** และไม่บังคับแนะนำ
- ผลรันจริงจะถูกบันทึกเป็นไฟล์ JSON ใน `research/selection_runs/`

---

## 5. ข้อจำกัดสำคัญที่ควรรู้

- **แหล่งข้อมูล (เทียบกับข้อ 5.1.1 / 7.1):** ข้อมูลปัจจุบันอ่านจากไฟล์ Excel/CSV ในเครื่อง (`data/raw/`) ตาม `src/data.py` **ไม่ได้ดึงข้อมูลกองทุนจากผู้ให้บริการภายนอกผ่าน API แบบเรียลไทม์** (ไฟล์ `api.py` เป็น REST API ของตัวแอปเอง)
- **ความเสี่ยง Selection Bias ในการเลือกโมเดล:** แม้การคำนวณน้ำหนักในแต่ละรอบของ backtest จะใช้ข้อมูลย้อนหลังเท่านั้น (no look-ahead) แต่การเลือก *"โมเดลที่ดีที่สุด"* ใน `select_model()` ใช้ผลทดสอบย้อนหลังทั้งช่วงมาจัดอันดับโดยตรง จึงยังมีโอกาสเกิด selection bias ในระดับการเลือกโมเดล — ควรมีช่วง **holdout อิสระ** หรือ **nested walk-forward** ก่อนสรุปว่าโมเดลที่เลือกชนะจริงในอนาคต
- **Black-Litterman & Library (เทียบกับข้อ 7.2):** `Black-Litterman` ใช้ผลตอบแทนย้อนหลัง 12 เดือนเป็นมุมมองเชิงโมเมนตัม (`momentum view`) ไม่ใช่มุมมองจากนักวิเคราะห์/ตลาด และโค้ดคำนวณเขียนด้วย `numpy`, `scipy`, และ `scikit-learn` (`LedoitWolf`) โดยตรง **ไม่ได้ใช้ `PyPortfolioOpt`**
- **ข้อมูลดิบ (`data/raw/stock_data_10years.xlsx`)** เก็บประวัติทั้งหมดตามต้นฉบับ (เช่น `KT_BOND` มีตั้งแต่ปี 2011) แต่โค้ดใน `src/data.py` และสคริปต์รายงานทั้งหมดจะ **ตัดช่วงวันที่เหลือ `2016-12-01` ถึง `2026-12-01`** ก่อนนำไปคำนวณเสมอ
- **กองทุนไทยที่ตั้งหลังปี 2016:** `PVDKTFIX_1Y3Y` และ `PVDKTSS` เริ่ม `2019-08-15`, `KT_GEQ_A` เริ่ม `2021-06-22`
- **ค่า `Risk-free Rate`:** ระบบโมเดลและหน้าเว็บ (`src/portfolio.py`, `reports/models/`) ใช้ **`Rf = 2%`**; ส่วนกราฟ EDA (`reports/figures/`) ใช้ **`Rf = 0%`** เพื่อเทียบกับผล EDA เดิมของกลุ่ม
- **ค่าธรรมเนียมและภาษี:** ไม่รวมค่าธรรมเนียมการซื้อขาย/สับเปลี่ยนกองทุน (`cost_bps = 0`) และภาษี
- **UI Tests (`tests/test_ui.py`):** หลังจากปรับ UI ใน branch `frontend_v1` การทดสอบ `tests/test_ui.py` จะยังไม่ผ่าน (`KeyError: 'nav'`) แต่ชุดทดสอบ Backend (`tests/test_all.py`) **ผ่านครบ 9/9 ข้อ**
- ผลลัพธ์เป็นเครื่องมือสนับสนุนการตัดสินใจและงานวิจัย ไม่ใช่คำแนะนำการลงทุนเฉพาะบุคคล
