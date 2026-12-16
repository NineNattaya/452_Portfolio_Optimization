"""python -m research.run : walk-forward บนพอร์ตสุ่ม 30 ชุด (seed 42) แล้วเลือกโมเดลหลัก"""
import json, numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from src import data, portfolio as P
M=['markowitz','black_litterman','risk_parity','hrp','equal_weight']; rng=np.random.default_rng(42); syms=list(data.load()[0])
rows=[]; rets={m:[] for m in M}; fail=[]
for i in range(30):
    S=list(rng.choice(syms,int(rng.integers(5,9)),replace=False))
    try: b=P.backtest(S,M)
    except ValueError as e: fail.append(f'{i}: {e}'); continue
    if b['errors']: fail.append(f"{i}: {b['errors']}"); continue
    D=b['returns']; half=len(D)//2
    for m in M:
        W=b['weights'][m]; x=b['metrics'].loc[m]; rets[m].append(D[m])
        rows.append(dict(portfolio=i,model=m,assets=' '.join(S),**x[['annual_return','annual_vol','sharpe','sortino','max_drawdown','var95','es95']],turnover=W.diff().abs().sum(axis=1).iloc[1:].mean(),weight_std=W.std().mean(),sharpe_first_half=P.metrics(D[m][:half],12)['sharpe'],sharpe_second_half=P.metrics(D[m][half:],12)['sharpe']))
R=pd.DataFrame(rows); T=R.drop(columns=['portfolio','assets']).groupby('model').median()
# เกณฑ์: อันดับเฉลี่ยถ่วงน้ำหนัก (ค่ามาก=ดี) เฉพาะ 4 โมเดล ไม่รวม benchmark
crit={'sharpe':(.25,True),'sortino':(.1,True),'max_drawdown':(.2,True),'es95':(.1,False),'turnover':(.15,False),'sharpe_first_half':(.1,True),'sharpe_second_half':(.1,True)}
C=T.drop('equal_weight'); score=sum(w*C[k].rank(ascending=up) for k,(w,up) in crit.items()).sort_values(ascending=False); best=score.index[0]
json.dump(dict(model=best,scores=score.to_dict()),open('research/production_model.json','w'))
with pd.ExcelWriter('research/results.xlsx') as x: T.to_excel(x,sheet_name='median'); R.to_excel(x,sheet_name='all_runs',index=False); score.to_excel(x,sheet_name='score')
R.to_csv('research/all_runs.csv',index=False)
A={m:pd.concat(v,axis=1).mean(axis=1) for m,v in rets.items()}; A=pd.DataFrame(A).sort_index(); G=(1+A).cumprod()
for n,d,kind in [('return',T.annual_return,'bar'),('risk',T.annual_vol,'bar'),('cumulative',G-1,'line'),('drawdown',G/np.maximum(G.cummax(),1)-1,'line')]:
    ax=d.plot(kind=kind,figsize=(9,4),title=n); ax.set_ylabel('ratio'); ax.set_xlabel('model' if kind=='bar' else 'date'); plt.tight_layout(); plt.savefig(f'research/{n}.png'); plt.close()
def md(d): d=d.round(3).reset_index(); return '\n'.join(['|'+'|'.join(map(str,d.columns))+'|','|'+'---|'*d.shape[1]]+['|'+'|'.join(map(str,r))+'|' for r in d.values])
open('research/REPORT.md','w').write(f"""# Model Selection Report
พอร์ตที่ประเมินได้ {R.portfolio.nunique()}/30 (ข้าม {len(fail)}), สกุลเงินบาท, train 36 เดือน, rebalance 3 เดือน, Rf 2%, ไม่รวมค่าธรรมเนียม
## ค่ามัธยฐาน
{md(T)}
## คะแนน (เกณฑ์: {crit})
{md(score.to_frame('score'))}
**โมเดลหลัก: {best}** เลือกจากคะแนนอันดับรวมข้างต้น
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
- พอร์ตที่ข้าม: {fail}
""")
print(T.round(3).to_string()); print(score.round(2),len(fail))
