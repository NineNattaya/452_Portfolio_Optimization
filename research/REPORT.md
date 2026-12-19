# Model Selection Report

> **Historical snapshot (legacy experiment):** This report predates the 15 bps cost standard and the robust/dynamic-universe runners. Its figures use the assumptions stated below (including no transaction costs); do not compare its scores directly with the current outputs in `reports/models/README.md`.

พอร์ตที่ประเมินได้ 25/30 (ข้าม 5), สกุลเงินบาท, train 36 เดือน, rebalance 3 เดือน, Rf 2%, ไม่รวมค่าธรรมเนียม
## ค่ามัธยฐาน
|model|annual_return|annual_vol|sharpe|sortino|max_drawdown|var95|es95|turnover|weight_std|sharpe_first_half|sharpe_second_half|
|---|---|---|---|---|---|---|---|---|---|---|---|
|black_litterman|0.188|0.287|0.674|1.287|-0.251|0.095|0.125|0.691|0.18|0.563|0.801|
|equal_weight|0.133|0.13|0.895|1.621|-0.119|0.048|0.059|0.0|0.0|0.944|0.985|
|hrp|0.065|0.058|0.698|1.146|-0.052|0.018|0.024|0.116|0.027|0.786|0.664|
|markowitz|0.187|0.205|0.676|1.404|-0.203|0.072|0.092|0.349|0.116|0.927|0.745|
|risk_parity|0.097|0.084|0.815|1.455|-0.077|0.027|0.038|0.041|0.015|1.071|0.974|
## คะแนน (เกณฑ์: {'sharpe': (0.25, True), 'sortino': (0.1, True), 'max_drawdown': (0.2, True), 'es95': (0.1, False), 'turnover': (0.15, False), 'sharpe_first_half': (0.1, True), 'sharpe_second_half': (0.1, True)})
|model|score|
|---|---|
|risk_parity|3.7|
|hrp|2.8|
|markowitz|2.2|
|black_litterman|1.3|
**โมเดลหลัก: risk_parity** เลือกจากคะแนนอันดับรวมข้างต้น
![](return.png)
![](risk.png)
![](cumulative.png)
![](drawdown.png)
กราฟ cumulative/drawdown เป็นค่าเฉลี่ยผลตอบแทนของพอร์ตที่มีข้อมูลในเดือนนั้น (องค์ประกอบเปลี่ยนตามช่วง)
## ข้อดีและข้อจำกัด
- markowitz: ใช้ผลตอบแทนคาดหวังโดยตรง แต่ไวต่อค่าประมาณ น้ำหนักกระจุก และคำนวณไม่ได้หากไม่มีสินทรัพย์เกิน Rf
- black_litterman: ลดความสุดโต่งด้วย prior แต่ prior น้ำหนักเท่ากันและ views เป็นสมมติฐาน
- risk_parity: กระจายความเสี่ยง ไม่พึ่งผลตอบแทนคาดหวัง แต่อาจให้น้ำหนักสินทรัพย์ผันผวนต่ำมาก
- hrp: ไม่ต้องผกผัน covariance แต่ขึ้นกับการจัดกลุ่ม
- ข้อจำกัด: เลือกและรายงานจากช่วงข้อมูลเดียวกัน (ไม่มี holdout อิสระ); พอร์ตสุ่มทับซ้อนกันและช่วงทดสอบต่างกันระหว่างชุด; น้ำหนักเกณฑ์เป็นดุลพินิจ
- พอร์ตที่ข้าม: ["3: {'risk_parity': 'risk parity: ABNORMAL: '}", "16: {'risk_parity': 'risk parity: ABNORMAL: '}", "17: {'risk_parity': 'risk parity: ABNORMAL: '}", "18: {'risk_parity': 'risk parity: ABNORMAL: '}", "23: {'risk_parity': 'risk parity: ABNORMAL: '}"]

## ข้อสังเกตสำคัญ
เทียบค่า Sharpe ในตารางกับ equal_weight ด้วย: ในการรันวันที่ 13 ธ.ค. 2026 Equal Weight มีค่ามัธยฐาน Sharpe (0.895) สูงกว่าทั้ง 4 โมเดล จึงไม่มีหลักฐานว่าโมเดลหลักชนะ 1/N
