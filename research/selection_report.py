"""python -m research.selection_report : รันระบบเลือกโมเดลอัตโนมัติ (src.portfolio.select_model) กับพอร์ตสุ่ม แล้วบันทึกหลักฐาน
ผลลัพธ์: research/selection_report.csv (รายโมเดลต่อพอร์ต/ระยะเวลา) และ research/selection_summary.md — ใช้โค้ดชุดเดียวกับหน้าเว็บ"""
import numpy as np, pandas as pd
from src import data, portfolio as P
rng = np.random.default_rng(42); syms = list(data.load()[0]); rows, summ = [], []
for i in range(12):
    S = sorted(rng.choice(syms, int(rng.integers(5, 9)), replace=False).tolist())
    for h in (3, 12):
        try: s = P.select_model(S, h)
        except (ValueError, RuntimeError) as e: summ.append(dict(portfolio=i, horizon=h, assets=' '.join(S), status='error', selected=None, beats_equal_weight=None, test_months=None, note=str(e))); continue
        summ.append(dict(portfolio=i, horizon=h, assets=' '.join(S), status=s['status'], selected=s['selected'], beats_equal_weight=s['beats_benchmark'], test_months=s['test_months'], note=s['reason'] if s['status'] != 'ok' else ''))
        for m in s['table'] + ([dict(s['benchmark'], model='equal_weight')] if s['benchmark'] else []): rows.append(dict(portfolio=i, horizon=h, assets=' '.join(S), **m))
D = pd.DataFrame(rows); X = pd.DataFrame(summ); D.to_csv('research/selection_report.csv', index=False); X.to_csv('research/selection_summary.csv', index=False)
ok = X[X.status == 'ok']
md = f"""# Automatic model selection — evidence
พอร์ตสุ่ม 12 ชุด (seed 42, 5–8 สินทรัพย์) × ระยะเวลา 3 และ 12 เดือน = {len(X)} การรัน · train 36 เดือน, ปรับพอร์ตทุก min(h,3) เดือน, Rf 2%, ไม่รวมค่าธรรมเนียม
- เลือกโมเดลได้: {len(ok)} · หลักฐานไม่พอ/ผิดพลาด: {len(X)-len(ok)}
- ความถี่ที่แต่ละโมเดลถูกเลือก: {ok.selected.value_counts().to_dict()}
- โมเดลที่เลือกมี Sharpe สูงกว่า Equal Weight (1/N) ในช่วงทดสอบ: {int((ok.beats_equal_weight == True).sum())}/{len(ok)}
- ข้อจำกัด: พอร์ตสุ่มทับซ้อนกัน; ช่วงทดสอบเป็นข้อมูลชุดเดียวกับที่ใช้ให้คะแนน (ไม่มี holdout อิสระ); น้ำหนักเกณฑ์เป็นดุลพินิจ
"""
open('research/selection_summary.md', 'w').write(md); print(md); print(X.drop(columns='assets').to_string())
