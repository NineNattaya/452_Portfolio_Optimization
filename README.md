# Port Optimizer (v4)
เว็บวิเคราะห์การลงทุนและจัดพอร์ต (Streamlit) · สินทรัพย์ 19 ตัว · สกุลเงินบาท

## วิธีรัน
```
pip install -r requirements.txt
streamlit run app.py        # เว็บ
uvicorn api:app             # REST API (ไม่บังคับ)
python -m pytest            # เทสต์ (backend + UI workflow)
python -m research.run                # วิจัยโมเดล (เดิม) -> research/REPORT.md, results.xlsx
python -m research.selection_report   # หลักฐานของระบบเลือกโมเดลอัตโนมัติ -> research/selection_summary.md, selection_report.csv
```
ข้อมูล: `data/raw/stock_data_10years.xlsx` (ราคา/NAV) และ `usdthb.csv` (อัปเดตไฟล์เมื่อมีข้อมูลใหม่)

## โครงสร้าง
| ไฟล์ | หน้าที่ |
|---|---|
| `app.py` | 5 หน้า: Overview, Stock Analysis, Stock Comparison, Portfolio Builder, Portfolio Comparison |
| `src/ui.py` | ธีม Dark/Light, CSS, ไอคอน Lucide, การ์ดเลือกสินทรัพย์, ตาราง, pie — **ไม่มีสูตรการเงิน** |
| `src/assets.py` | ชื่อ/ประเภท/สี/โลโก้ของสินทรัพย์ (แหล่งเดียวของ identity ทุกหน้า) |
| `src/data.py`, `analysis.py`, `portfolio.py` | โหลดข้อมูล+แปลง THB, ตัวชี้วัด/พยากรณ์, โมเดลจัดพอร์ต/backtest/เลือกโมเดล (เดิม + ส่วนใหม่) |
| `api.py` | REST API: ตรวจ 5–8 ตัวซ้ำฝั่ง server |
| `assets/logos/*.svg` | โลโก้แบรนด์จริง (simple-icons, CC0) |

## สิ่งที่เพิ่ม/แก้ใน v4
1. **ธีม Dark/Light** สวิตช์ใน sidebar เปลี่ยนทันทีไม่ต้อง reload (CSS, กราฟ Plotly, ตาราง) · จำค่าด้วย localStorage + `?theme=` (เข้าครั้งแรกใช้ Dark)
2. **การ์ดสินทรัพย์** ทั้ง 19 ตัวพร้อมโลโก้/placeholder, ค้นหา ticker/ชื่อ, คลิกทั้งการ์ดเพื่อเลือก/ยกเลิก, ใช้ทุกหน้าที่เลือกสินทรัพย์
3. **Overview**: การ์ดสรุป 4 ใบอยู่บนสุด (คำนวณจากช่วงวันที่ที่เลือก ไม่ hardcode) · Correlation Matrix เหลือกราฟเดียว สลับ Show/Hide Values
4. **Portfolio Builder**: บังคับ 5–8 ตัว (UI + `portfolio.check()` + API) · แสดงความผันผวนย้อนหลังและระดับความเสี่ยงรายสินทรัพย์ก่อนกด Analyze · หลังจัดพอร์ตแสดงสัดส่วนลงทุนและผลตอบแทน โดยไม่แสดงตัวชี้วัดความเสี่ยงของพอร์ต
5. **Portfolio Comparison**: โหลดพอร์ตใหม่จาก Builder อัตโนมัติ · พอร์ตเดิมกรอกน้ำหนัก % พร้อม validation · **pie 2 กราฟ** สีประจำสินทรัพย์เดียวกัน · สรุปว่าอะไรดีขึ้น/แย่ลง/trade-off

## การเลือกโมเดลอัตโนมัติ
ผู้สมัคร: Markowitz, Black-Litterman, Risk Parity, HRP · benchmark: Equal Weight (1/N)
- Walk-forward: ณ เดือน t ประมาณน้ำหนักจากผลตอบแทนรายเดือน 36 เดือน **ก่อน** t เท่านั้น (เทสต์ `test_no_lookahead`, `test_model_selection_walk_forward_no_leak`) ปรับพอร์ตทุก min(horizon,3) เดือน
- เกณฑ์ (อันดับถ่วงน้ำหนัก): Sharpe .20, Sharpe ของครึ่งที่แย่กว่า .20, Max Drawdown .15, Turnover .15 (ความนิ่งของน้ำหนัก), ผลตอบแทน .10, ความผันผวน .10, ES95 ของผลตอบแทนราย horizon เดือน .10
- ความน่าเชื่อถือขั้นต่ำ: ช่วงทดสอบ ≥ 24 เดือน, สำเร็จ ≥ 2 โมเดล, โมเดลที่เลือกต้อง Sharpe > 0 ไม่เช่นนั้นแสดง "หลักฐานไม่เพียงพอ"
- Cache ด้วย `lru_cache` ตาม (ชุดสินทรัพย์, horizon) และบันทึก JSON ใน `research/selection_runs/`
- **ข้อจำกัด**: คะแนนและรายงานใช้ช่วงข้อมูลเดียวกัน (ไม่มี holdout อิสระ) · ในพอร์ตสุ่ม 24 รัน โมเดลที่เลือกมี Sharpe สูงกว่า 1/N เพียง 10 รัน (ดู `research/selection_summary.md`) — หน้าเว็บจะเตือนเมื่อโมเดลที่เลือกไม่ชนะ 1/N

## สูตรหลัก
- ผลตอบแทน/ความผันผวนต่อปี: ทบต้นจากรายวัน, σ×√(วันต่อปี) · พอร์ต: รายเดือน ×12 · Rf = 2%
- ความเสี่ยงพอร์ต σ²p = wᵀΣw ด้วย Ledoit-Wolf covariance (ไม่ใช่ค่าเฉลี่ยของความผันผวนรายตัว) · risk contribution = wᵢ(Σw)ᵢ/σp
- ระดับความเสี่ยงรายสินทรัพย์ใน Portfolio Builder ใช้ความผันผวนย้อนหลังต่อปี: ต่ำ <5%, ปานกลาง 5–<15%, สูง 15–<30%, สูงมาก ≥30% · เป็นเกณฑ์อธิบาย ไม่ใช่มาตรฐานสากลหรือการรับประกันอนาคต
- USD→THB: ใช้อัตรา H.10 วันเดียวกันหรือก่อนหน้าไม่เกิน 7 วัน (ไม่เติมข้อมูลสังเคราะห์) · กองทุนไทยเป็น THB · ไม่รวมค่าธรรมเนียม/ภาษี

## ข้อจำกัดที่ควรรู้
- **โลโก้**: มีโลโก้แบรนด์จริงเฉพาะ AAPL, NVDA, GOOGL, META, AVGO (จาก simple-icons) ส่วนอีก 14 ตัว (เช่น MSFT, AMZN, TSM, JNJ, ETF, กองทุนไทยทั้งหมด) ไม่มีไฟล์โลโก้ที่ถูกต้องในแหล่งที่เข้าถึงได้ จึงใช้ placeholder แสดง ticker — ใส่ไฟล์ `assets/logos/<ชื่อ>.svg` แล้วแก้ `INFO` ใน `src/assets.py` เพื่อเพิ่ม
- ชื่อเต็มของกองทุนไทยในชุดข้อมูลไม่ได้ระบุ ใช้รหัสกองทุนเป็นชื่อ (ประเภทเดาจากรหัสเฉพาะที่ชัดเจน เช่น SET50, ทองคำ, ตราสารหนี้)
- ไฟล์ราคาเป็นคอลัมน์ Close/Price ไม่สามารถยืนยันได้ว่าปรับเงินปันผลแล้วหรือไม่
- ผลคาดการณ์และผลย้อนหลังเป็นประมาณการ ไม่ใช่การรับประกัน
