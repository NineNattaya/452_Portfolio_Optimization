# คู่มือโครงงาน Portfolio Optimization

โครงงานนี้ใช้ข้อมูลราคาหรือ NAV รายวันมาคำนวณผลตอบแทนรายเดือน แล้วเปรียบเทียบการจัดพอร์ต 4 วิธี ได้แก่ Markowitz, Black-Litterman, Risk Parity และ Hierarchical Risk Parity (HRP) กับพอร์ต Equal Weight (1/N)

> ผลลัพธ์เป็นการวิเคราะห์ข้อมูลย้อนหลังเพื่อการศึกษา ไม่ใช่คำแนะนำหรือการรับประกันผลตอบแทนในอนาคต

## 1. โครงสร้างโฟลเดอร์

```text
portfolio-optimization/
├── config/                         # รายชื่อสินทรัพย์และค่าการวิจัย
├── data/processed/daily/           # ข้อมูลราคาที่ใช้โดยตัวโปรแกรม
├── models/
│   ├── common/                     # โหลดข้อมูล, คำนวณผล, backtest และรายงาน
│   ├── markowitz/
│   ├── black_litterman/
│   ├── risk_parity/
│   ├── hrp/
│   └── run_research.py             # จุดเริ่มรันงานหลัก
├── reports/portfolio_optimization/ # ผลลัพธ์แยกตามชุดข้อมูล
├── tests/                          # Unit tests
└── requirements.txt                # Python packages ที่ต้องติดตั้ง
```

ให้เปิด Terminal ใน VS Code แล้วเปลี่ยนตำแหน่งมายังโฟลเดอร์ `portfolio-optimization` ก่อนรันคำสั่งทุกครั้ง:

```powershell
Set-Location 'D:\วิจัย\452_Portfolio_Optimization\portfolio-optimization'
```

## 2. ชุดข้อมูลที่เลือกใช้

แต่ละชุดข้อมูลกำหนดรายชื่อสินทรัพย์แยกกันใน `config/datasets.json` โปรแกรมจะไม่รวม Dataset A และ Dataset B ให้เอง

### Dataset A: General Assets

มีสินทรัพย์ 14 ตัว:

`MSFT`, `AAPL`, `NVDA`, `GOOGL`, `AMZN`, `META`, `TSM`, `AVGO`, `JNJ`, `SHV`, `TLT`, `SCB_SP500`, `SCB_SET50`, `KT_GOLD`

config กำหนดช่วงข้อมูลตั้งแต่ `2016-12-01` ถึง `2026-11-30` มีราคาสิ้นเดือน 120 จุด และคำนวณผลตอบแทนรายเดือนที่ครบทุกสินทรัพย์ได้ 119 เดือน ตั้งแต่ `2017-01-31` ถึง `2026-11-30` (ผลตอบแทนเดือนแรกต้องใช้ราคาของเดือนก่อนหน้า จึงเริ่มหลังราคาจุดแรกหนึ่งเดือน)

### Dataset B: CMU Provident Fund

มีสินทรัพย์ 5 ตัว:

`KT_PIF_A`, `KT_GEQ_A`, `KT_BOND`, `PVDKTFIX_1Y3Y`, `PVDKTSS`

config กำหนดช่วงข้อมูลตั้งแต่ `2019-12-01` ถึง `2026-11-30` โดยสินทรัพย์ 4 ตัวมีข้อมูลตั้งแต่เดือนธันวาคม 2019 แต่ `KT_GEQ_A` มีข้อมูลเริ่มในเดือนมิถุนายน 2021 เมื่อกำหนดให้ใช้ทั้ง 5 สินทรัพย์พร้อมกัน ช่วงผลตอบแทนรายเดือนที่ครบทุกตัวจึงมี 65 เดือน ตั้งแต่ `2021-07-31` ถึง `2026-11-30` ไม่มีการเติมหรือสร้างข้อมูลย้อนหลังขึ้นมา

### ไฟล์ข้อมูลต้นทาง

ตัวโหลดข้อมูลใช้ไฟล์ต่อไปนี้:

- `data/processed/daily/prices_daily_thb.csv` — ราคาที่แปลงเป็นเงินบาท ใช้คำนวณผลตอบแทน
- `data/processed/daily/prices_daily_local_raw.csv` — ข้อมูลราคาในสกุลเงินต้นทาง ใช้ตรวจสอบคุณภาพข้อมูล

ทั้งสองไฟล์ต้องมีคอลัมน์ `Date` และคอลัมน์ของสินทรัพย์ตามที่ระบุใน config หากไฟล์หรือคอลัมน์ที่กำหนดไม่มีอยู่ โปรแกรมจะแจ้งข้อผิดพลาดและหยุดทำงาน

## 3. การเตรียมและตรวจสอบข้อมูล

ขั้นตอนหลักของตัวโหลดข้อมูลมีดังนี้:

1. อ่านเฉพาะสินทรัพย์และช่วงวันที่ตาม config และเรียงข้อมูลตามวัน
2. ตรวจสอบวันที่ซ้ำ หากพบจะหยุดพร้อมแจ้งข้อผิดพลาด
3. ตรวจค่าที่อ่านไม่ได้ ราคาที่ไม่เป็นตัวเลข ราคาไม่ finite และราคาศูนย์หรือติดลบ
4. เลือกราคาล่าสุดที่มีในแต่ละเดือนเป็นราคาสิ้นเดือน
5. คำนวณผลตอบแทนอย่างง่ายด้วยสูตร `R_t = (NAV_t / NAV_(t-1)) - 1`
6. ใช้เฉพาะเดือนที่มีผลตอบแทนครบทุกสินทรัพย์ในชุดที่เลือก

ไม่มีการ backfill หรือเติมค่าจากอนาคต ข้อมูลรายวันบางวันที่หายไปอาจเกิดจากวันหยุดตลาด จึงควรอ่านร่วมกับจำนวนข้อมูลรายเดือนและช่วงเวลาที่สินทรัพย์มีข้อมูล

ก่อนเริ่มโมเดลจะสร้าง `data_quality_report.csv` รายงานจำนวนข้อมูลและสัญญาณที่ควรตรวจสอบ เช่น เดือนที่ขาดในช่วงข้อมูลของสินทรัพย์ ค่าราคาผิดปกติ ข้อมูลที่แปลงเป็นตัวเลขไม่ได้ และผลตอบแทนรายเดือนที่มีค่าสัมบูรณ์เกิน threshold (ค่าเริ่มต้น 50%) สถานะ `REVIEW` เป็นสัญญาณให้ตรวจสอบ ไม่ได้หมายความว่าโปรแกรมแก้ไขข้อมูลให้แล้ว และ outlier ไม่ได้ถูกลบโดยอัตโนมัติ

## 4. โมเดลที่มี

- **Markowitz** — สร้างพอร์ต Minimum Volatility และ Maximum Sharpe แบบ Long-only โดยประมาณ covariance ด้วย Ledoit-Wolf shrinkage
- **Black-Litterman** — ใช้ Equal-weight implied prior และนำผลไปจัดพอร์ต Maximum Sharpe ตั้งค่า views และ confidence ได้ใน config ค่าเริ่มต้นไม่มี views เพิ่มเติม จึงไม่มีการใส่มุมมองใหม่
- **Risk Parity** — ใช้ SciPy หาน้ำหนักที่ทำให้สัดส่วนความเสี่ยงจากสินทรัพย์แต่ละตัวใกล้เคียงเป้าหมาย พร้อมตรวจผลการ converge และ risk contribution
- **HRP** — ใช้ correlation distance, hierarchical clustering และ recursive bisection
- **Equal Weight** — benchmark ที่ให้น้ำหนักแต่ละสินทรัพย์เท่ากับ `1/N`

ทุกโมเดลใช้ข้อจำกัด Long-only และน้ำหนักรวมเท่ากับ 1 โมเดลไม่ hardcode รายชื่อสินทรัพย์ แต่รับรายชื่อจากชุดข้อมูลที่เลือก

## 5. ติดตั้งและเลือก Python ใน VS Code

เปิด PowerShell จากโฟลเดอร์โปรเจกต์ แล้วสร้าง virtual environment:

```powershell
python -m venv .venv
```

เปิดใช้งาน environment และติดตั้ง dependencies:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

หากไม่ต้องการ activate environment สามารถเรียก Python จาก environment โดยตรงได้:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

ใน VS Code ให้เลือก interpreter ของโปรเจกต์ด้วย `Ctrl+Shift+P` → `Python: Select Interpreter` → เลือก `.\.venv\Scripts\python.exe` เพื่อให้การรันและ Pylance ใช้ packages ชุดเดียวกัน

## 6. วิธีรันงาน

### รันทุกโมเดล

จากโฟลเดอร์โปรเจกต์ ใช้คำสั่ง:

```powershell
python -m models.run_research --dataset A --model all
python -m models.run_research --dataset B --model all
```

`--dataset` รับค่า `A` หรือ `B` ส่วน `--model all` จะรัน 4 ตระกูลโมเดลและ Equal Weight benchmark โดย Markowitz มี 2 กลยุทธ์ย่อย คือ Minimum Volatility และ Maximum Sharpe รายงานเปรียบเทียบโมเดลแสดง 5 กลยุทธ์ย่อย และแยกผล benchmark ไว้ต่างหาก

### รันเฉพาะโมเดล

เลือก `--model` ได้หนึ่งค่า:

```powershell
python -m models.run_research --dataset A --model markowitz
python -m models.run_research --dataset A --model black_litterman
python -m models.run_research --dataset A --model risk_parity
python -m models.run_research --dataset A --model hrp
```

การเลือกโมเดลเดี่ยวจะรัน Equal Weight benchmark ให้ด้วยเช่นกัน เปลี่ยน `A` เป็น `B` เพื่อใช้กับ Dataset B

Risk Parity มีคำสั่งทางเลือก:

```powershell
python -m models.risk_parity.run_risk_parity --dataset A
```

### เลือกไฟล์ config เอง

โดยปกติไม่ต้องระบุ เพราะโปรแกรมใช้ `config/datasets.json` และ `config/research.json` ให้อัตโนมัติ หากต้องการใช้ไฟล์อื่น ให้ส่ง path เพิ่ม:

```powershell
python -m models.run_research --dataset A --model all `
  --dataset-config config/datasets.json `
  --research-config config/research.json
```

คำสั่งต้องรันจากโฟลเดอร์โปรเจกต์เพื่อให้หาโมดูล, config และไฟล์ข้อมูลได้ถูกต้อง

## 7. Backtesting และค่าตั้งต้น

ค่าปัจจุบันกำหนดไว้ใน `config/research.json`:

| ค่า | Dataset A | Dataset B |
|---|---:|---:|
| ช่วง train | 84 เดือน | 36 เดือน |
| ช่วง test ต่อ fold | 12 เดือน | 12 เดือน |
| ระยะเลื่อน fold | 12 เดือน | 12 เดือน |
| ความถี่ rebalance | 3 เดือน | 3 เดือน |

การจัดพอร์ตแต่ละรอบใช้ข้อมูลในช่วง train ที่อยู่ก่อนช่วง test เท่านั้น จากนั้นจึงนำผลตอบแทน test มาประเมิน รอบ test ไม่ซ้อนกัน และทุกกลยุทธ์ใช้วันทดสอบชุดเดียวกัน ตัวเลข performance คำนวณจากผลตอบแทนในช่วง test เท่านั้น

ตัวเลขต่อไปนี้คือ **ช่วงทดสอบนอกตัวอย่างของ backtest เท่านั้น ไม่ใช่ช่วงข้อมูลทั้งหมด**:

- Dataset A มีผลตอบแทนรายเดือน 119 เดือน ตั้งแต่ `2017-01` ถึง `2026-11` ใช้ 84 เดือนแรกเป็นข้อมูล train (`2017-01` ถึง `2023-12`) ก่อนเริ่มทดสอบ ผลทดสอบที่นำมารวมจึงมี 35 เดือน (`2024-01` ถึง `2026-11`)
- Dataset B มีผลตอบแทนรายเดือนที่ครบทั้ง 5 สินทรัพย์ 65 เดือน ตั้งแต่ `2021-07` ถึง `2026-11` ใช้ 36 เดือนแรกเป็นข้อมูล train (`2021-07` ถึง `2024-06`) ก่อนเริ่มทดสอบ ผลทดสอบที่นำมารวมจึงมี 29 เดือน (`2024-07` ถึง `2026-11`)

ช่วง test เริ่มหลังช่วง train เพื่อให้โมเดลคำนวณน้ำหนักจากข้อมูลก่อนหน้าแล้วจึงทดสอบกับข้อมูลถัดไป ส่วน `portfolio_weights.csv` เป็นน้ำหนักที่คำนวณจากข้อมูลที่มีทั้งหมดของชุดนั้น (in-sample) แยกต่างหาก ไม่ใช่น้ำหนักที่ใช้วัดผล backtest

ค่า `risk_free_rate_annual` เริ่มต้นเป็น `0.0` หมายถึง 0% ต่อปี หากเปลี่ยนเป็น `0.02` จะหมายถึง 2% ต่อปี

## 8. การปรับค่าใน config

### รายชื่อสินทรัพย์และช่วงวันที่

แก้ `config/datasets.json`:

- `assets` — รายชื่อคอลัมน์สินทรัพย์ที่ต้องการใช้ ต้องมีอยู่ในไฟล์ราคาทั้งสองไฟล์ และห้ามซ้ำ
- `start_date`, `end_date` — ช่วงวันที่ที่ต้องการอ่านข้อมูลในรูปแบบ `YYYY-MM-DD`
- `prices_file`, `source_prices_file` — path ของไฟล์ราคาที่ตัวโหลดใช้

การเปลี่ยนสินทรัพย์ควรตรวจคุณภาพข้อมูลและสร้างผลลัพธ์ใหม่ทุกครั้ง

### Backtest และ risk-free rate

แก้ `config/research.json`:

- `train_months`, `test_months`, `step_months` — กำหนดหน้าต่าง backtest เป็นจำนวนเดือน ค่า `step_months` ต้องไม่น้อยกว่า `test_months` เพื่อไม่ให้ช่วงทดสอบซ้อนกัน
- `rebalance_months` — จำนวนเดือนระหว่างการปรับน้ำหนัก
- `risk_free_rate_annual` — อัตราปลอดความเสี่ยงต่อปีในรูปทศนิยม
- `outlier_abs_return_threshold` — threshold ผลตอบแทนที่จะแจ้งเป็น outlier ไม่ใช่กฎลบข้อมูล

### Black-Litterman views

กำหนด `black_litterman.views` และ `black_litterman.view_confidences` แยกตาม Dataset ใน `config/research.json` ค่า view เป็นผลตอบแทนคาดหวังรายปีในรูปทศนิยม เช่น 0.05 หมายถึง 5% ต่อปี ส่วน confidence ต้องอยู่ระหว่าง 0 ถึง 1 และต้องมีค่าให้ทุก view ที่กำหนด

Dataset A กำหนด view สำหรับ MSFT ที่ผลตอบแทนคาดหวัง 10% ต่อปี และ confidence 0.5 ตามสมมติฐานที่ระบุสำหรับการทดลองนี้

ใส่เฉพาะมุมมองที่มีเหตุผลและทราบได้ ณ วันที่จัดพอร์ต ห้ามสร้าง views จากผลตอบแทนในอนาคต หากไม่กำหนด views ระบบจะใช้ neutral views และไม่ได้เพิ่มมุมมองพิเศษเข้าไป

## 9. ไฟล์ผลลัพธ์และวิธีอ่าน

ผลลัพธ์แยกตามชุดข้อมูลที่:

- `reports/portfolio_optimization/dataset_a/`
- `reports/portfolio_optimization/dataset_b/`

เปิด `reports/portfolio_optimization/dashboard.html` ในเว็บเบราว์เซอร์เพื่อดูตารางและกราฟผลโมเดล โดยสลับ Dataset A/B ได้ หน้าเว็บแสดง benchmark แยกจากโมเดลและสร้างใหม่หลังรันงานวิจัย

ไฟล์หลักที่สร้าง:

| ไฟล์ | ความหมาย |
|---|---|
| `data_quality_report.csv` | คุณภาพและจำนวนข้อมูลแยกตามสินทรัพย์ |
| `portfolio_weights.csv` | น้ำหนัก, risk contribution และสถิติจากข้อมูลเต็มช่วง (in-sample) เฉพาะโมเดล |
| `benchmark_portfolio_weights.csv` | น้ำหนักและสถิติของ Equal Weight Benchmark แยกจากโมเดล |
| `black_litterman_returns.csv` | Prior, posterior, views และ confidence ของ Black-Litterman เมื่อเลือกโมเดลนี้ |
| `rebalance_weights.csv` | น้ำหนักของโมเดล ณ แต่ละรอบ rebalance ใน backtest |
| `benchmark_rebalance_weights.csv` | น้ำหนักของ Equal Weight Benchmark แยกต่างหาก |
| `monthly_backtest_returns.csv` | ผลตอบแทนรายเดือนในช่วงทดสอบของโมเดลเท่านั้น |
| `benchmark_monthly_backtest_returns.csv` | ผลตอบแทนรายเดือนของ benchmark เท่านั้น |
| `equity_curve.csv`, `drawdown.csv` | มูลค่าพอร์ตสะสมและ drawdown ของโมเดล |
| `benchmark_equity_curve.csv`, `benchmark_drawdown.csv` | มูลค่าพอร์ตสะสมและ drawdown ของ benchmark |
| `performance_metrics.csv`, `model_comparison.csv` | ตัวชี้วัดและตารางเปรียบเทียบโมเดลเท่านั้น |
| `benchmark_performance_metrics.csv` | ตัวชี้วัดของ benchmark โดยไม่รวมในการจัดอันดับโมเดล |
| `performance_ranking.csv` | ตารางจัดอันดับโมเดลตามผลตอบแทนต่อปีจากมากไปน้อย พร้อมตัวชี้วัดความเสี่ยง |

Equal Weight Benchmark ยังคงถูกคำนวณเพื่อใช้เป็น baseline แต่บันทึกผลและกราฟแยกจากโมเดล กราฟของโมเดลแสดงทั้ง 4 ตระกูลโมเดล โดย Markowitz มี 2 กลยุทธ์ย่อย (Maximum Sharpe และ Minimum Volatility) จึงอาจมี 5 เส้น/แถวของกลยุทธ์ในรายงานโมเดล

คอลัมน์สำคัญใน `model_comparison.csv`:

- `test_start`, `test_end`, `test_months` — ช่วงและจำนวนเดือนที่นำมาประเมิน
- `cumulative_return` — ผลตอบแทนสะสม
- `annualized_return` — ผลตอบแทนต่อปีแบบ annualized
- `annualized_volatility` — ความผันผวนต่อปี
- `sharpe_ratio` — Sharpe ratio ตาม risk-free rate ที่ตั้งไว้
- `maximum_drawdown` — การลดลงสูงสุดจากจุดสูงสุด ค่ามักเป็นลบ

ค่าผลตอบแทนและความผันผวนใน CSV เป็นทศนิยม เช่น `0.10` เท่ากับ 10%; ค่า drawdown `-0.08` เท่ากับลดลง 8% จากจุดสูงสุด ส่วน Sharpe ratio ไม่มีหน่วย ใน `portfolio_weights.csv` ค่า `weight` เป็นสัดส่วน 0 ถึง 1 และ `risk_contribution_pct` เป็นเปอร์เซ็นต์ของความเสี่ยงพอร์ต

กราฟ PNG ที่สร้างและวิธีอ่าน:

| ไฟล์กราฟ | กราฟแสดงอะไร | วิธีอ่านแกนและตัวเลข |
|---|---|---|
| `portfolio_allocation.png` | กราฟแท่งแนวนอน แสดงน้ำหนักสินทรัพย์ของโมเดลเท่านั้น ใช้น้ำหนักจากข้อมูลเต็มช่วง (in-sample) | แกนตั้งคือสินทรัพย์ แกนนอนคือ `Portfolio weight` ตั้งแต่ 0 ถึง 1 เช่น `0.25` หมายถึงลงทุน 25% ของพอร์ต น้ำหนักแต่ละกลยุทธ์รวมประมาณ 1 (100%) |
| `benchmark_portfolio_allocation.png` | กราฟน้ำหนัก Equal Weight Benchmark แยกจากโมเดล | แสดงน้ำหนักเท่ากันของสินทรัพย์ใน benchmark |
| `cumulative_return.png`, `drawdown.png` | เส้นมูลค่าพอร์ตสะสมและ drawdown ของโมเดลในช่วง test เท่านั้น | แกนนอนคือเดือนทดสอบ เส้นแต่ละเส้นแทนกลยุทธ์โมเดล; benchmark ไม่ถูกรวมในกราฟ |
| `benchmark_performance.png` | กราฟมูลค่าพอร์ตสะสมและ drawdown ของ Equal Weight Benchmark เท่านั้น | เป็นกราฟของ benchmark แยกต่างหาก ไม่มีเส้นของโมเดล |
| `performance_comparison.png` | กราฟแท่งแนวนอน 4 ช่อง เปรียบเทียบเฉพาะโมเดลจากผลช่วง test | แกนตั้งคือกลยุทธ์โมเดล แกนนอนแสดงผลตอบแทนต่อปี, ความผันผวนต่อปี, Sharpe ratio และการขาดทุนสูงสุด |
| `performance_ranking.png` | กราฟจัดอันดับผลตอบแทนต่อปีของโมเดลเท่านั้น โดยแถบสีทองคืออันดับสูงสุด | Benchmark ไม่รวมในการจัดอันดับ |

`performance_ranking.csv` และ `performance_ranking.png` นิยาม “อันดับดีที่สุด” จาก **ผลตอบแทนต่อปีในช่วง test สูงสุด** เท่านั้น ไม่ได้หมายความว่าเป็นพอร์ตที่เสี่ยงต่ำหรือเหมาะกับทุกคน ตารางจึงแสดงความผันผวน, Sharpe ratio และ maximum drawdown ประกอบ พร้อมเหตุผลใน `ranking_reason` หากเน้นผลตอบแทนต่อความเสี่ยงให้พิจารณา Sharpe ratio; หากเน้นการแกว่งน้อยหรือการขาดทุนจากจุดสูงสุดตื้น ให้ดูความผันผวนและ maximum drawdown เพิ่มเติม

ตัวเลขในกราฟที่เป็นสัดส่วนแสดงเป็นทศนิยม ไม่ได้พิมพ์เครื่องหมาย `%` กำกับทุกค่า เช่น `0.25` ของน้ำหนักคือ 25%, `0.10` ของ annualized return คือผลตอบแทนต่อปี 10%, `0.10` ของ annualized volatility คือความผันผวนต่อปี 10% และ `-0.10` ของ drawdown คือการลดลง 10% จากจุดสูงสุด ส่วน Sharpe ratio ไม่มีหน่วย จึงไม่ใช่เปอร์เซ็นต์ หน่วยของแต่ละช่องใน `performance_comparison.png` ต่างกัน ให้อ่านและเปรียบเทียบภายในช่องเดียวกันเท่านั้น

### วิธีอ่านค่าตัวเลข

| ตัวชี้วัด | วิธีแปลค่า | แนวทางเปรียบเทียบ |
|---|---|---|
| `cumulative_return` | ผลตอบแทนรวมตลอดช่วง test เช่น `0.10` คือเพิ่มขึ้น 10%; `-0.10` คือลดลง 10% | ค่าสูงกว่าหมายถึงผลตอบแทนรวมดีกว่าในช่วงนั้น |
| `annualized_return` | ผลตอบแทนต่อปีแบบทบต้นที่ปรับจากความยาวของช่วง test เช่น `0.10` คือประมาณ 10% ต่อปี | ค่าสูงกว่าหมายถึงผลตอบแทนต่อปีสูงกว่าในอดีต ไม่ใช่การคาดการณ์อนาคต |
| `annualized_volatility` | ความผันผวนของผลตอบแทนรายเดือนที่ปรับเป็นรายปี เช่น `0.10` คือความผันผวนต่อปี 10% ไม่ได้หมายความว่าจะขาดทุน 10% | ค่าต่ำกว่าหมายถึงผลตอบแทนแกว่งน้อยกว่า แต่ควรพิจารณาควบคู่กับผลตอบแทน |
| `sharpe_ratio` | ผลตอบแทนส่วนเกินเมื่อเทียบกับความผันผวน โดยใช้ risk-free rate ใน config | ค่าสูงกว่าหมายถึงผลตอบแทนต่อความเสี่ยงดีกว่าในช่วงเดียวกัน; ค่าติดลบหมายถึงผลตอบแทนส่วนเกินเฉลี่ยติดลบ |
| `maximum_drawdown` | การลดลงมากที่สุดจากจุดสูงสุดก่อนหน้า เช่น `-0.10` คือเคยลดลง 10% จากจุดสูงสุด | ค่ายิ่งใกล้ศูนย์ยิ่งหมายถึงการลดลงจากจุดสูงสุดน้อย; ค่าติดลบมากหมายถึง drawdown ลึกกว่า |

ไม่มีเกณฑ์ตัวเลขเดียวที่บอกว่าโมเดล “ดี” สำหรับทุกกรณี ควรเปรียบเทียบกลยุทธ์บน Dataset และช่วง test เดียวกัน และเลือกดูหลายตัวชี้วัดร่วมกัน เช่น กลยุทธ์หนึ่งอาจได้ผลตอบแทนสูงกว่า แต่อาจมีความผันผวนหรือ drawdown สูงกว่าด้วย ค่า Sharpe ที่สูงมากจากข้อมูลช่วงสั้นหรือความผันผวนต่ำมากก็ไม่ควรตีความว่าโมเดลจะทำได้เช่นนั้นในอนาคต

### ข้อควรระวังเมื่อรันโมเดลเดี่ยว

การรันแต่ละครั้งเขียนผลลงในโฟลเดอร์ของ Dataset เดิม และไฟล์ตาราง/กราฟบางไฟล์จะถูกเขียนทับตามโมเดลที่รัน หากรันโมเดลเดี่ยว ตารางเปรียบเทียบและน้ำหนักอาจมีเฉพาะโมเดลนั้นกับ Equal Weight ไฟล์ Black-Litterman เก่าที่เคยสร้างไว้ก็อาจยังอยู่ หากรันโมเดลอื่นที่ไม่ใช่ Black-Litterman

หากต้องการผลเปรียบเทียบครบทุกโมเดล ให้รัน `--model all` ใหม่ก่อนอ่านตาราง และหากต้องการเก็บผลจากการทดลองหลาย config ให้คัดลอกโฟลเดอร์รายงานแต่ละรอบไปเก็บแยกไว้ก่อนรันครั้งถัดไป

## 10. การทดสอบ

รันจากโฟลเดอร์โปรเจกต์:

```powershell
python -m unittest discover -s tests -p "test_*.py"
python -m unittest discover -s models\risk_parity -p "test_*.py"
```

## 11. แก้ปัญหาเบื้องต้น

- **ขึ้น `No module named ...`** — ตรวจว่าเลือก Python interpreter ที่ติดตั้ง `requirements.txt` แล้ว หรือ activate `.venv` ก่อนรัน
- **ขึ้น `No module named models...` หรือหา config/data ไม่พบ** — ตรวจตำแหน่งปัจจุบันด้วย `Get-Location` และ `Set-Location` ไปยังโฟลเดอร์ `portfolio-optimization`
- **ขึ้นว่าไม่พบสินทรัพย์ในไฟล์ราคา** — ตรวจชื่อใน `config/datasets.json` ว่าตรงกับหัวคอลัมน์ใน `prices_daily_thb.csv` และ `prices_daily_local_raw.csv`
- **ข้อมูลมีสถานะ `REVIEW`** — เปิด `data_quality_report.csv` ตรวจแถวและคอลัมน์ที่ถูก flag ก่อนตัดสินใจว่าจะใช้ข้อมูลต่อหรือไม่
- **ผล Dataset B เริ่มช้ากว่าช่วง config** — วันที่เริ่มผลตอบแทนร่วมขึ้นกับวันที่สินทรัพย์ทุกตัวมีราคาจริง โดยเฉพาะ `KT_GEQ_A`; ระบบไม่สร้างข้อมูลย้อนหลังเพื่อให้ช่วงยาวขึ้น

ข้อมูลย้อนหลังและจำนวนตัวอย่าง โดยเฉพาะ Dataset B มีข้อจำกัด ผล backtest จึงควรอ่านเป็นผลการศึกษาในช่วงเวลาที่ระบุ ไม่ใช่การรับประกันผลในอนาคต
