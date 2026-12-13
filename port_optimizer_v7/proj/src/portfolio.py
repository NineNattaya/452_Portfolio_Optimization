import functools, json, math, pathlib, numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.cluster.hierarchy import linkage, leaves_list
from scipy.spatial.distance import squareform
from sklearn.covariance import LedoitWolf
from .data import load, monthly
from .analysis import RF, metrics, forecast
ALL=['markowitz','markowitz_minvol','black_litterman','risk_parity','hrp','equal_weight']
MIN_ASSETS,MAX_ASSETS=5,8; HORIZONS=(1,3,6,12)
def check(sym):
    """ตรวจฝั่ง backend ทุกครั้งก่อนคำนวณ: เป็น list ของ str, ไม่ซ้ำ, 5-8 ตัว (UI ปิดปุ่มเพียงอำนวยความสะดวก ไม่ใช่การป้องกัน)"""
    if isinstance(sym,(str,bytes)) or not isinstance(sym,(list,tuple)) or not all(isinstance(s,str) for s in sym): raise ValueError('รูปแบบรายการสินทรัพย์ไม่ถูกต้อง')
    if len(set(sym))!=len(sym): raise ValueError('เลือกสินทรัพย์ซ้ำกันไม่ได้')
    if len(sym)<MIN_ASSETS: raise ValueError(f'กรุณาเลือกอย่างน้อย {MIN_ASSETS} ตัว (เลือกมา {len(sym)} ตัว)')
    if len(sym)>MAX_ASSETS: raise ValueError(f'เลือกได้สูงสุด {MAX_ASSETS} ตัว (เลือกมา {len(sym)} ตัว)')
    bad=set(sym)-set(load()[0])
    if bad: raise ValueError(f'ไม่รู้จัก symbol: {bad}')
def cov(R): return LedoitWolf().fit(R).covariance_*12
def solve(f,n):
    best=minimize(f,np.ones(n)/n,bounds=[(0,1)]*n,constraints={'type':'eq','fun':lambda w:w.sum()-1},method='SLSQP',options={'ftol':1e-12,'maxiter':1000})
    if not best.success: raise RuntimeError('optimizer ไม่ลู่เข้า: '+best.message)
    w=np.clip(best.x,0,None); return w/w.sum()
def weights(R,model,delta=2.5,tau=.05,rf=RF):
    n=R.shape[1]; S=cov(R); mu=R.mean().values*12; vol=lambda w:np.sqrt(w@S@w)
    if model=='equal_weight': return np.ones(n)/n
    if model=='markowitz':
        if mu.max()<=rf: raise RuntimeError('ไม่มีสินทรัพย์ที่ผลตอบแทนเกิน risk-free')
        return solve(lambda w:-(w@mu-rf)/vol(w),n)
    if model=='markowitz_minvol': return solve(lambda w:w@S@w*100,n)
    if model=='black_litterman':
        pi=delta*S@(np.ones(n)/n); q=R.tail(12).mean().values*12; tS=tau*S
        post=pi+tS@np.linalg.solve(tS+np.diag(np.diag(tS)),q-pi)
        return solve(lambda w:-(w@post-delta/2*w@S@w),n)
    if model=='risk_parity':
        # convex formulation: min 0.5 y'Cy - mean(log y)
        C=S/np.sqrt(np.outer(np.diag(S),np.diag(S))); s=np.sqrt(np.diag(S))
        y=np.ones(n)/np.sqrt(n)
        for _ in range(10000):
            for i in range(n):
                off=C[i]@y-C[i,i]*y[i]; y[i]=(-off+np.sqrt(off*off+4*C[i,i]/n))/(2*C[i,i])
            if np.abs(y*(C@y)-1/n).max()<1e-10: break
        else: raise RuntimeError('risk parity: ไม่ลู่เข้า')
        w=y/s; return w/w.sum()
    if model=='hrp':
        d=np.sqrt(np.clip((1-R.corr().values)/2,0,1)); np.fill_diagonal(d,0)
        order=list(leaves_list(linkage(squareform(d,checks=False),'single'))); w=np.ones(n); groups=[order]
        def cv(i):
            V=S[np.ix_(i,i)]; a=1/np.diag(V); a/=a.sum(); return a@V@a
        while groups:
            g=groups.pop()
            if len(g)<2: continue
            a,b=g[:len(g)//2],g[len(g)//2:]; al=1-cv(a)/(cv(a)+cv(b)); w[a]*=al; w[b]*=1-al; groups+=[a,b]
        return w
    raise ValueError('model ไม่ถูกต้อง: '+model)
def common(sym):
    R=monthly(sym).dropna()
    if len(R)<36: raise ValueError(f'ช่วงข้อมูลร่วมมีเพียง {len(R)} เดือน (ต้อง 36)')
    return R
def optimize(sym,models=ALL,horizon=3,rf=RF):
    check(sym); R=common(sym); S=cov(R); mu=R.mean().values*12
    fc=[forecast(s,horizon) for s in sym]; E=np.cov(R.T,aweights=.94**np.arange(len(R))[::-1])*horizon/1
    out={}
    for m in models:
        try: w=weights(R,m,rf=rf)
        except RuntimeError as e: out[m]={'error':str(e)}; continue
        v=float(np.sqrt(w@S@w)); mrc=S@w/v; rc=w*mrc
        h=metrics(R@w,12,rf)  # ย้อนหลังแบบ in-sample, rebalance รายเดือน
        out[m]=dict(weights=dict(zip(sym,w.tolist())),expected_return=float(w@mu),expected_vol=v,sharpe=(float(w@mu)-rf)/v,forecast_return=float(sum(a*f['forecast_return'] for a,f in zip(w,fc))),forecast_vol=float(np.sqrt(w@E@w)),marginal_rc=dict(zip(sym,mrc.tolist())),risk_contribution=dict(zip(sym,rc.tolist())),risk_contribution_pct=dict(zip(sym,(rc/v).tolist())),historical={k:float(h[k]) for k in ['cumulative','annual_return','annual_vol','max_drawdown','var95','es95','sharpe']})
    return dict(period=[str(R.index[0].date()),str(R.index[-1].date())],months=len(R),horizon=horizon,results=out)
def backtest(sym,models=ALL,window=36,cost_bps=0,rf=RF,rebalance=3):
    check(sym); R=common(sym)
    if len(R)<window+12: raise ValueError('ข้อมูลไม่พอสำหรับ backtest')
    ret,hist,fail={},{},{}
    for m in models:
        out=[]; W={}; held=np.zeros(len(sym))
        try:
            for k,t in enumerate(range(window,len(R))):
                cost=0
                if k%rebalance==0:
                    w=weights(R.iloc[t-window:t],m,rf=rf); cost=np.abs(w-held).sum()*cost_bps/1e4; held=w; W[R.index[t]]=w
                x=R.iloc[t].values; p=held@x; out.append((1-cost)*(1+p)-1); held=held*(1+x)/(1+p)
        except RuntimeError as e: fail[m]=str(e); continue
        ret[m]=pd.Series(out,R.index[window:]); hist[m]=pd.DataFrame(W,index=sym).T
    D=pd.DataFrame(ret)
    return dict(returns=D,weights=hist,errors=fail,metrics=pd.DataFrame({m:metrics(D[m],12,rf) for m in D}).T)
def production():
    import json; return json.load(open('research/production_model.json'))['model']

# ---------- ตรวจคำขอ + เลือกโมเดลอัตโนมัติ ----------
def validate_request(sym,horizon,amount=None):
    check(sym)
    if isinstance(horizon,bool) or horizon not in HORIZONS: raise ValueError('ระยะเวลาลงทุนต้องเป็น 1, 3, 6 หรือ 12 เดือน')
    if amount is not None and (isinstance(amount,bool) or not isinstance(amount,(int,float)) or not math.isfinite(amount) or amount<=0): raise ValueError('จำนวนเงินลงทุนต้องเป็นตัวเลขมากกว่า 0')
    return list(sym)
CANDIDATES=['markowitz','black_litterman','risk_parity','hrp']; BENCH='equal_weight'
WINDOW=36; MIN_TEST=24; MIN_ROLL=12
# (น้ำหนัก, ค่ามากดีกว่า?) — รวม 1.0 ; ใช้อันดับของ 4 โมเดล ไม่รวม benchmark
CRITERIA={'annual_return':(.10,True),'annual_vol':(.10,False),'sharpe':(.20,True),'max_drawdown':(.15,True),'es_h':(.10,False),'turnover':(.15,False),'sharpe_worst_half':(.20,True)}
LOG=pathlib.Path('research/selection_runs')
def _es(r,h):
    x=((1+r).rolling(h).apply(np.prod,raw=True)-1).dropna() if h>1 else r
    if len(x)<MIN_ROLL: return np.nan
    return float(-x[x<=x.quantile(.05)].mean())
@functools.lru_cache(maxsize=128)
def _select(key,h,rf):
    sym=list(key); R=common(sym); n_test=len(R)-WINDOW
    out=dict(status='insufficient',selected=None,reason='',horizon=h,assets=sym,window=WINDOW,rebalance_months=min(h,3),test_months=int(max(n_test,0)),min_test_months=MIN_TEST,
             data_period=[str(R.index[0].date()),str(R.index[-1].date())],test_period=None,table=[],benchmark=None,beats_benchmark=None,errors={},curves=None)
    if n_test<MIN_TEST:
        out['reason']=f'ช่วงข้อมูลร่วมของสินทรัพย์ที่เลือกให้ช่วงทดสอบ walk-forward เพียง {max(n_test,0)} เดือน (ต้องการอย่างน้อย {MIN_TEST} เดือน) หลักฐานไม่พอจะเลือกโมเดล'; return out
    b=backtest(sym,CANDIDATES+[BENCH],window=WINDOW,rf=rf,rebalance=min(h,3)); D=b['returns']; out['errors']=b['errors']; out['test_period']=[str(D.index[0].date()),str(D.index[-1].date())]
    rows={}
    for m in D:
        r=D[m]; x=metrics(r,12,rf); W=b['weights'][m]; half=len(r)//2
        rows[m]=dict(model=m,annual_return=x['annual_return'],annual_vol=x['annual_vol'],sharpe=x['sharpe'],sortino=x['sortino'],max_drawdown=x['max_drawdown'],es_h=_es(r,h),
                     turnover=float(W.diff().abs().sum(axis=1).iloc[1:].mean()) if len(W)>1 else 0.,sharpe_worst_half=min(metrics(r[:half],12,rf)['sharpe'],metrics(r[half:],12,rf)['sharpe']),test_months=len(r))
    T=pd.DataFrame(rows).T; out['benchmark']=T.loc[BENCH].to_dict() if BENCH in T.index else None
    C=T.loc[[m for m in CANDIDATES if m in T.index]]
    if len(C)<2: out['reason']=f'โมเดลที่คำนวณสำเร็จมีไม่ถึง 2 โมเดล ({out["errors"]}) จึงเปรียบเทียบไม่ได้'; return out
    sc=sum(w*C[k].astype(float).rank(ascending=up) for k,(w,up) in CRITERIA.items()); C=C.assign(score=sc).sort_values('score',ascending=False)
    ok=C[C.sharpe>0]
    out['table']=[{**v,'model':m,'reliable':bool(m in ok.index)} for m,v in C.to_dict('index').items()]
    if ok.empty: out['reason']='ไม่มีโมเดลใดให้ Sharpe Ratio เป็นบวกในช่วงทดสอบ walk-forward จึงไม่เลือกโมเดล'; return out
    best=ok.score.idxmax(); out.update(status='ok',selected=best,reason=f'คะแนนรวมสูงสุดจาก walk-forward {len(D)} เดือน (train {WINDOW} เดือน เลื่อนทีละ {min(h,3)} เดือน) โดยใช้ข้อมูลก่อนวันตัดสินใจเท่านั้น')
    if BENCH in T.index: out['beats_benchmark']=bool(T.loc[best,'sharpe']>T.loc[BENCH,'sharpe'])
    out['curves']=((1+D[[m for m in D]]).cumprod()-1)
    return out
def select_model(sym,horizon=3,rf=RF):
    """เลือกโมเดลอัตโนมัติด้วย walk-forward (ไม่มี look-ahead: weights ณ เดือน t ใช้เฉพาะ R[t-36:t]) ผลถูก cache ตามชุดสินทรัพย์+ระยะเวลา"""
    validate_request(sym,horizon); out=_select(tuple(sorted(sym)),horizon,rf)
    try:
        LOG.mkdir(parents=True,exist_ok=True); f=LOG/f"{'-'.join(sorted(sym))}_h{horizon}.json"
        with f.open('w',encoding='utf-8') as fp:
            json.dump({k:v for k,v in out.items() if k!='curves'},fp,ensure_ascii=False,indent=1,default=float)
    except OSError: pass
    return out
def analyze(sym,horizon=3,amount=None,rf=RF):
    """จุดเข้าเดียวสำหรับ UI/API: ตรวจ 5-8 ตัว → เลือกโมเดล → หาน้ำหนัก; ถ้าหลักฐานไม่พอจะไม่บังคับเลือก (optimization=None)"""
    sym=validate_request(sym,horizon,amount); sel=select_model(sym,horizon,rf)
    if sel['status']!='ok': return dict(selection=sel,optimization=None,model=None)
    return dict(selection=sel,optimization=optimize(sym,[sel['selected']],horizon,rf),model=sel['selected'])
