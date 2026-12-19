import functools, json, math, pathlib, numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.cluster.hierarchy import linkage, leaves_list
from scipy.spatial.distance import squareform
from sklearn.covariance import LedoitWolf
from .data import load, monthly
from .analysis import RF, metrics, forecast
ALL=['markowitz','markowitz_minvol','black_litterman','risk_parity','hrp','equal_weight',
    'markowitz_robust','black_litterman_robust','black_litterman_shrink','risk_parity_ewma','hrp_average']
MIN_ASSETS,MAX_ASSETS=5,8; HORIZONS=(1,3,6,12)
def check(sym):
    """ตรวจฝั่ง backend ทุกครั้งก่อนคำนวณ: เป็น list ของ str, ไม่ซ้ำ, 5-8 ตัว (UI ปิดปุ่มเพียงอำนวยความสะดวก ไม่ใช่การป้องกัน)"""
    if isinstance(sym,(str,bytes)) or not isinstance(sym,(list,tuple)) or not all(isinstance(s,str) for s in sym): raise ValueError('รูปแบบรายการสินทรัพย์ไม่ถูกต้อง')
    if len(set(sym))!=len(sym): raise ValueError('เลือกสินทรัพย์ซ้ำกันไม่ได้')
    if len(sym)<MIN_ASSETS: raise ValueError(f'กรุณาเลือกอย่างน้อย {MIN_ASSETS} ตัว (เลือกมา {len(sym)} ตัว)')
    if len(sym)>MAX_ASSETS: raise ValueError(f'เลือกได้สูงสุด {MAX_ASSETS} ตัว (เลือกมา {len(sym)} ตัว)')
    bad=set(sym)-set(load()[0])
    if bad: raise ValueError(f'ไม่รู้จัก symbol: {bad}')
def cov(R,method='ledoit_wolf'):
    values=R.to_numpy(dtype=float)
    if method=='ledoit_wolf': return LedoitWolf().fit(values).covariance_*12
    if method=='ewma':
        decay=.94; weights_=decay**np.arange(len(values)-1,-1,-1,dtype=float); weights_/=weights_.sum()
        mean=weights_@values; centered=values-mean
        return (centered.T*weights_)@centered*12
    raise ValueError(f'covariance method ไม่ถูกต้อง: {method}')
def solve(f,n,max_weight=1.0):
    if not 0 < max_weight <= 1 or n*max_weight < 1:
        raise ValueError('เพดานน้ำหนักต้องมากกว่า 0 และจำนวนสินทรัพย์คูณเพดานต้องไม่น้อยกว่า 1')
    best=minimize(f,np.ones(n)/n,bounds=[(0,max_weight)]*n,constraints={'type':'eq','fun':lambda w:w.sum()-1},method='SLSQP',options={'ftol':1e-12,'maxiter':1000})
    if not best.success: raise RuntimeError('optimizer ไม่ลู่เข้า: '+best.message)
    w=np.clip(best.x,0,None); return w/w.sum()
def cap_weights(weights_,max_weight=.25):
    values=np.asarray(weights_,dtype=float)
    if values.ndim!=1 or not np.isfinite(values).all() or np.any(values<0): raise ValueError('น้ำหนักต้องเป็นเวกเตอร์ long-only ที่เป็นค่าจำกัด')
    if not 0<max_weight<=1 or len(values)*max_weight<1: raise ValueError('เพดานน้ำหนักไม่สามารถรองรับน้ำหนักรวม 100%')
    low=float(values.min()-max_weight); high=float(values.max())
    for _ in range(80):
        shift=(low+high)/2; projected=np.clip(values-shift,0,max_weight)
        if projected.sum()>1: low=shift
        else: high=shift
    projected=np.clip(values-(low+high)/2,0,max_weight)
    return projected/projected.sum()
def max_weight_for_universe(n):
    """Use a 25% cap for n>=4; for smaller universes, cap at 1.5x equal weight."""
    if n<1: raise ValueError('จำนวนสินทรัพย์ต้องมากกว่า 0')
    return .25 if n>=4 else 1.5/n
def average_turnover(weight_history):
    if weight_history.empty: return 0.0
    changes=weight_history.diff().abs().sum(axis=1)
    changes.iloc[0]=weight_history.iloc[0].abs().sum()
    return float(changes.mean())
def covariance_method(model): return 'ewma' if model=='risk_parity_ewma' else 'ledoit_wolf'
def expected_returns(R,model,delta=2.5,tau=.05):
    n=R.shape[1]; sample=R.mean().to_numpy()*12
    if model=='markowitz_robust':
        target=float(sample.mean()); sampling_noise=float(np.mean(R.var(ddof=1).to_numpy())/len(R))*12
        spread=float(np.sum((sample-target)**2)); shrink=float(np.clip((n-2)*sampling_noise/max(spread,1e-16),0,1)) if n>2 else 1.
        return target+shrink*(sample-target)
    if model=='black_litterman_robust':
        S=cov(R); pi=delta*S@np.ones(n)/n
        sample_view=R.tail(12).to_numpy(); decay=.94
        ewma_weights=decay**np.arange(len(sample_view)-1,-1,-1,dtype=float); ewma_weights/=ewma_weights.sum()
        q=pi+.5*((ewma_weights@sample_view)*12-pi)
        tauS=tau*S; confidence=.25
        omega=np.diag(np.diag(tauS)*(1-confidence)/confidence)
        return pi+tauS@np.linalg.solve(tauS+omega,q-pi)
    if model=='black_litterman_shrink':
        S=cov(R); pi=delta*S@np.ones(n)/n
        sample_view=R.tail(12).to_numpy(); decay=.94
        ewma_weights=decay**np.arange(len(sample_view)-1,-1,-1,dtype=float); ewma_weights/=ewma_weights.sum()
        view_mean=ewma_weights@sample_view
        centered=sample_view-view_mean
        effective_n=1/np.sum(ewma_weights**2)
        view_variance=np.sum(ewma_weights[:,None]*centered**2,axis=0)*12**2/effective_n
        omega=np.diag(np.maximum(view_variance,1e-12))
        raw_view=view_mean*12
        signal=float(np.sum((raw_view-pi)**2))
        shrink=float(np.clip(1-(n-2)*np.trace(omega)/max(signal,1e-16),0,1)) if n>2 else 0.
        q=pi+shrink*(raw_view-pi)
        tauS=tau*S
        return pi+tauS@np.linalg.solve(tauS+omega,q-pi)
    return sample
def weights(R,model,delta=2.5,tau=.05,rf=RF,previous=None,cost_bps=0,rebalance=3):
    n=R.shape[1]; S=cov(R,covariance_method(model)); mu=expected_returns(R,model,delta,tau); vol=lambda w:np.sqrt(max(w@S@w,1e-16))
    prior=np.ones(n)/n if previous is None else np.asarray(previous,dtype=float)
    if prior.shape!=(n,): raise ValueError('previous weights มีจำนวนสินทรัพย์ไม่ตรงกับผลตอบแทน')
    trading_cost=cost_bps/1e4*12/max(rebalance,1)
    if model=='equal_weight': return np.ones(n)/n
    if model=='markowitz':
        if mu.max()<=rf: raise RuntimeError('ไม่มีสินทรัพย์ที่ผลตอบแทนเกิน risk-free')
        return solve(lambda w:-(w@mu-rf)/vol(w),n)
    if model=='markowitz_minvol': return solve(lambda w:w@S@w*100,n)
    if model in ('markowitz_robust','black_litterman_robust','black_litterman_shrink'):
        risk_aversion=2.5; l2=.03 if model=='markowitz_robust' else .01
        return solve(lambda w:-(w@mu-rf-risk_aversion/2*(w@S@w)-trading_cost*np.abs(w-prior).sum()-l2*(w@w)),n,max_weight=max_weight_for_universe(n))
    if model=='black_litterman':
        pi=delta*S@(np.ones(n)/n); q=R.tail(12).mean().values*12; tS=tau*S
        post=pi+tS@np.linalg.solve(tS+np.diag(np.diag(tS)),q-pi)
        return solve(lambda w:-(w@post-delta/2*w@S@w),n)
    if model in ('risk_parity','risk_parity_ewma'):
        # convex formulation: min 0.5 y'Cy - mean(log y)
        C=S/np.sqrt(np.outer(np.diag(S),np.diag(S))); s=np.sqrt(np.diag(S))
        y=np.ones(n)/np.sqrt(n)
        for _ in range(10000):
            for i in range(n):
                off=C[i]@y-C[i,i]*y[i]; y[i]=(-off+np.sqrt(off*off+4*C[i,i]/n))/(2*C[i,i])
            if np.abs(y*(C@y)-1/n).max()<1e-10: break
        else: raise RuntimeError('risk parity: ไม่ลู่เข้า')
        w=y/s; w=w/w.sum()
        return cap_weights(w,max_weight=max_weight_for_universe(n)) if model=='risk_parity_ewma' else w
    if model in ('hrp','hrp_average'):
        d=np.sqrt(np.clip((1-R.corr().values)/2,0,1)); np.fill_diagonal(d,0)
        method='average' if model=='hrp_average' else 'single'
        order=list(leaves_list(linkage(squareform(d,checks=False),method))); w=np.ones(n); groups=[order]
        def cv(i):
            V=S[np.ix_(i,i)]; a=1/np.diag(V); a/=a.sum(); return a@V@a
        while groups:
            g=groups.pop()
            if len(g)<2: continue
            a,b=g[:len(g)//2],g[len(g)//2:]; al=1-cv(a)/(cv(a)+cv(b)); w[a]*=al; w[b]*=1-al; groups+=[a,b]
        return cap_weights(w,max_weight=max_weight_for_universe(n)) if model=='hrp_average' else w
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
        model_cov=cov(R,covariance_method(m)); model_mu=expected_returns(R,m)
        v=float(np.sqrt(w@model_cov@w)); mrc=model_cov@w/v; rc=w*mrc
        h=metrics(R@w,12,rf)  # ย้อนหลังแบบ in-sample, rebalance รายเดือน
        out[m]=dict(weights=dict(zip(sym,w.tolist())),expected_return=float(w@model_mu),expected_vol=v,sharpe=(float(w@model_mu)-rf)/v,forecast_return=float(sum(a*f['forecast_return'] for a,f in zip(w,fc))),forecast_vol=float(np.sqrt(w@E@w)),marginal_rc=dict(zip(sym,mrc.tolist())),risk_contribution=dict(zip(sym,rc.tolist())),risk_contribution_pct=dict(zip(sym,(rc/v).tolist())),historical={k:float(h[k]) for k in ['cumulative','annual_return','annual_vol','max_drawdown','var95','es95','sharpe']})
    return dict(period=[str(R.index[0].date()),str(R.index[-1].date())],months=len(R),horizon=horizon,results=out)
def backtest(sym,models=ALL,window=36,cost_bps=0,rf=RF,rebalance=3,_R=None,_start=None):
    check(sym); R=common(sym) if _R is None else _R
    if len(R)<window+12: raise ValueError('ข้อมูลไม่พอสำหรับ backtest')
    test_start=window if _start is None else max(window,int(_start))
    if test_start>=len(R): raise ValueError('จุดเริ่ม backtest อยู่นอกช่วงข้อมูล')
    ret,hist,fail={},{},{}
    for m in models:
        out=[]; W={}; held=np.zeros(len(sym))
        try:
            for k,t in enumerate(range(test_start,len(R))):
                cost=0
                if k%rebalance==0:
                    w=weights(R.iloc[t-window:t],m,rf=rf,previous=held,cost_bps=cost_bps,rebalance=rebalance); cost=np.abs(w-held).sum()*cost_bps/1e4; held=w; W[R.index[t]]=w
                x=R.iloc[t].values; p=held@x; out.append((1-cost)*(1+p)-1); held=held*(1+x)/(1+p)
        except RuntimeError as e: fail[m]=str(e); continue
        ret[m]=pd.Series(out,R.index[test_start:]); hist[m]=pd.DataFrame(W,index=sym).T
    D=pd.DataFrame(ret)
    return dict(returns=D,weights=hist,errors=fail,metrics=pd.DataFrame({m:metrics(D[m],12,rf) for m in D}).T)

def dynamic_universe_backtest(R,models=ALL,window=36,min_history=12,min_assets=2,cost_bps=15,rf=RF,rebalance=3):
    """Walk-forward backtest with a point-in-time expanding universe; missing pre-inception returns are never filled."""
    if not isinstance(R,pd.DataFrame) or R.empty or R.columns.has_duplicates or R.index.has_duplicates:
        raise ValueError('R ต้องเป็น DataFrame ที่มีแถวและคอลัมน์ไม่ซ้ำ')
    if window<1 or min_history<1 or min_assets<1 or rebalance<1 or cost_bps<0:
        raise ValueError('window, min_history, min_assets และ rebalance ต้องเป็นบวก และ cost_bps ต้องไม่ติดลบ')
    R=R.sort_index().astype(float)
    if not np.isfinite(R.to_numpy()[R.notna().to_numpy()]).all():
        raise ValueError('ผลตอบแทนที่มีข้อมูลต้องเป็น finite')
    returns={}; histories={}; errors={}; fallbacks={}; universe_rows=[]
    for model in models:
        held=np.zeros(R.shape[1]); previous_active=()
        model_returns=[]; model_dates=[]; weights_by_date={}
        try:
            for t in range(len(R)):
                historical=R.iloc[max(0,t-window):t]
                observed=historical.notna().sum()
                available_now=R.iloc[t].notna().to_numpy()
                held_missing=np.flatnonzero((held>1e-12)&~available_now)
                if len(held_missing):
                    missing_names=R.columns[held_missing].tolist()
                    raise ValueError(f'ผลตอบแทนของสินทรัพย์ที่ถืออยู่หายไป ณ {R.index[t]}: {missing_names}')
                active=tuple(np.flatnonzero(observed.to_numpy()>=min_history))
                if len(active)<min_assets:
                    continue
                if not available_now[list(active)].all():
                    missing_names=[R.columns[i] for i in active if not available_now[i]]
                    raise ValueError(f'ผลตอบแทนของสินทรัพย์ที่ผ่านเกณฑ์ประวัติขาดหาย ณ {R.index[t]}: {missing_names}')
                train=historical.iloc[:,list(active)].dropna(how='any')
                if len(train)<min_history:
                    continue
                active_changed=active!=previous_active
                should_rebalance=(not model_dates or (len(model_dates)%rebalance==0) or active_changed)
                if should_rebalance:
                    prior=held[list(active)]
                    use_minvol_fallback=model=='markowitz' and expected_returns(train,model).max()<=rf
                    target=weights(train,'markowitz_minvol' if use_minvol_fallback else model,rf=rf,previous=prior,cost_bps=cost_bps,rebalance=rebalance)
                    if use_minvol_fallback:
                        fallbacks.setdefault(model,[]).append(str(R.index[t].date()))
                    target_full=np.zeros(R.shape[1]); target_full[list(active)]=target
                    turnover=float(np.abs(target_full-held).sum())
                    cost=turnover*cost_bps/1e4
                    held=target_full
                    weights_by_date[R.index[t]]=held.copy()
                else:
                    cost=0.0
                observation=R.iloc[t].to_numpy()
                invested=np.flatnonzero(held>0)
                if not len(invested) or not np.isfinite(observation[invested]).all():
                    raise ValueError(f'ผลตอบแทนของสินทรัพย์ที่ถืออยู่หายไป ณ {R.index[t]}')
                portfolio_return=float(held[invested]@observation[invested])
                model_returns.append((1-cost)*(1+portfolio_return)-1)
                model_dates.append(R.index[t])
                held[invested]=held[invested]*(1+observation[invested])/(1+portfolio_return)
                previous_active=active
                universe_rows.append({'date':R.index[t],'model':model,'assets':[R.columns[i] for i in active],'asset_count':len(active)})
        except (RuntimeError,ValueError,np.linalg.LinAlgError) as exc:
            errors[model]=str(exc)
            continue
        if model_returns:
            returns[model]=pd.Series(model_returns,index=model_dates,name=model)
            histories[model]=pd.DataFrame.from_dict(weights_by_date,orient='index',columns=R.columns).fillna(0.0)
        else:
            errors[model]=f'ไม่มีผลทดสอบที่มีอย่างน้อย {min_assets} สินทรัพย์และประวัติขั้นต่ำ {min_history} เดือน'
    result_returns=pd.DataFrame(returns)
    result_universe=pd.DataFrame(universe_rows).drop_duplicates(['date','model']).sort_values(['date','model'])
    result_metrics=pd.DataFrame({m:metrics(result_returns[m].dropna(),12,rf) for m in result_returns}).T if not result_returns.empty else pd.DataFrame()
    return {'returns':result_returns,'weights':histories,'errors':errors,'fallbacks':fallbacks,'universe':result_universe,'metrics':result_metrics,
            'window':window,'min_history':min_history,'min_assets':min_assets,'cost_bps':cost_bps,'rebalance':rebalance}
def production():
    import json; return json.load(open('research/production_model.json'))['model']

# ---------- ตรวจคำขอ + เลือกโมเดลอัตโนมัติ ----------
def validate_request(sym,horizon,amount=None):
    check(sym)
    if isinstance(horizon,bool) or horizon not in HORIZONS: raise ValueError('ระยะเวลาลงทุนต้องเป็น 1, 3, 6 หรือ 12 เดือน')
    if amount is not None and (isinstance(amount,bool) or not isinstance(amount,(int,float)) or not math.isfinite(amount) or amount<=0): raise ValueError('จำนวนเงินลงทุนต้องเป็นตัวเลขมากกว่า 0')
    return list(sym)
CANDIDATES=['markowitz','markowitz_minvol','black_litterman','risk_parity','hrp',
            'markowitz_robust','black_litterman_robust','black_litterman_shrink','risk_parity_ewma','hrp_average']; BENCH='equal_weight'
WINDOW=36; MIN_TEST=24; MIN_ROLL=12
HOLDOUT_FRACTION=.20; MIN_HOLDOUT=12; DEFAULT_COST_BPS=15
# (น้ำหนัก, ค่ามากดีกว่า?) — รวม 1.0 ; ใช้อันดับของ 4 โมเดล ไม่รวม benchmark
CRITERIA={'annual_return':(.10,True),'annual_vol':(.10,False),'sharpe':(.20,True),'max_drawdown':(.15,True),'es_h':(.10,False),'turnover':(.15,False),'sharpe_worst_half':(.20,True)}
LOG=pathlib.Path('research/selection_runs')
def _es(r,h):
    x=((1+r).rolling(h).apply(np.prod,raw=True)-1).dropna() if h>1 else r
    if len(x)<MIN_ROLL: return np.nan
    return float(-x[x<=x.quantile(.05)].mean())
@functools.lru_cache(maxsize=128)
def _select(key,h,rf,development_end=None,cost_bps=DEFAULT_COST_BPS):
    sym=list(key); R=common(sym)
    if development_end is not None: R=R.iloc[:development_end]
    n_test=len(R)-WINDOW
    out=dict(status='insufficient',selected=None,reason='',horizon=h,assets=sym,window=WINDOW,rebalance_months=min(h,3),test_months=int(max(n_test,0)),min_test_months=MIN_TEST,
             data_period=[str(R.index[0].date()),str(R.index[-1].date())],test_period=None,table=[],benchmark=None,beats_benchmark=None,errors={},curves=None)
    if n_test<MIN_TEST:
        out['reason']=f'ช่วงข้อมูลร่วมของสินทรัพย์ที่เลือกให้ช่วงทดสอบ walk-forward เพียง {max(n_test,0)} เดือน (ต้องการอย่างน้อย {MIN_TEST} เดือน) หลักฐานไม่พอจะเลือกโมเดล'; return out
    b=backtest(sym,CANDIDATES+[BENCH],window=WINDOW,cost_bps=cost_bps,rf=rf,rebalance=min(h,3),_R=R); D=b['returns']; out['errors']=b['errors']; out['test_period']=[str(D.index[0].date()),str(D.index[-1].date())]
    rows={}
    for m in D:
        r=D[m]; x=metrics(r,12,rf); W=b['weights'][m]; half=len(r)//2
        rows[m]=dict(model=m,annual_return=x['annual_return'],annual_vol=x['annual_vol'],sharpe=x['sharpe'],sortino=x['sortino'],max_drawdown=x['max_drawdown'],es_h=_es(r,h),
                     turnover=average_turnover(W),sharpe_worst_half=min(metrics(r[:half],12,rf)['sharpe'],metrics(r[half:],12,rf)['sharpe']),test_months=len(r))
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
def select_model(sym,horizon=3,rf=RF,cost_bps=DEFAULT_COST_BPS):
    """เลือกโมเดลบน development set เท่านั้น; true holdout ใช้ผ่าน evaluate_holdout หลังตรึงวิธีทดลองแล้ว."""
    validate_request(sym,horizon); R=common(sym)
    holdout_months=max(MIN_HOLDOUT,int(math.ceil(len(R)*HOLDOUT_FRACTION)))
    holdout_start=len(R)-holdout_months
    purge_months=horizon
    development_end=holdout_start-purge_months
    out=_select(tuple(sorted(sym)),horizon,rf,development_end,cost_bps)
    out['holdout']={'status':'reserved','fraction':HOLDOUT_FRACTION,'purge_months':purge_months,'months':holdout_months,
                    'period':[str(R.index[holdout_start].date()),str(R.index[-1].date())],
                    'note':'กันข้อมูลช่วงนี้ออกจากการเลือกโมเดล; เรียก evaluate_holdout แยกหลังตรึงการทดลองแล้ว'}
    try:
        LOG.mkdir(parents=True,exist_ok=True); f=LOG/f"{'-'.join(sorted(sym))}_h{horizon}.json"
        with f.open('w',encoding='utf-8') as fp:
            json.dump({k:v for k,v in out.items() if k!='curves'},fp,ensure_ascii=False,indent=1,default=float)
    except OSError: pass
    return out

def evaluate_holdout(sym,horizon=3,rf=RF,cost_bps=DEFAULT_COST_BPS):
    """ประเมินโมเดลที่เลือกบน true holdout แยกจากขั้นเลือก; ควรเรียกหลังตรึงพารามิเตอร์แล้วเท่านั้น."""
    validate_request(sym,horizon); R=common(sym)
    holdout_months=max(MIN_HOLDOUT,int(math.ceil(len(R)*HOLDOUT_FRACTION)))
    holdout_start=len(R)-holdout_months; purge_months=horizon
    development_end=holdout_start-purge_months
    if development_end<WINDOW+MIN_TEST:
        return {'status':'insufficient','reason':'ข้อมูลหลังแบ่ง holdout และ purge เหลือ development ไม่พอสำหรับ train/walk-forward validation',
                'development_months':development_end,'required_development_months':WINDOW+MIN_TEST,
                'holdout_months':holdout_months,'purge_months':purge_months}
    selection=_select(tuple(sorted(sym)),horizon,rf,development_end,cost_bps)
    if selection.get('status')!='ok':
        return {'status':'insufficient','reason':selection.get('reason','development selection failed'),
                'selected':None,'holdout_months':holdout_months,'purge_months':purge_months}
    start_date=R.index[holdout_start]
    # Backtest emits monthly OOS returns using only past observations; purge rows are excluded from selection.
    comparison_models=list(dict.fromkeys([*CANDIDATES,BENCH]))
    result=backtest(sym,comparison_models,window=WINDOW,cost_bps=cost_bps,rf=rf,
                    rebalance=min(horizon,3),_R=R,_start=holdout_start)
    test=result['returns'].loc[start_date:]
    if len(test)<MIN_HOLDOUT:
        return {'status':'insufficient','reason':'ช่วง true holdout ที่ใช้ได้สั้นกว่าขั้นต่ำ',
                'selected':selection['selected'],'holdout_months':len(test),'purge_months':purge_months}
    keep=('cumulative','annual_return','annual_vol','max_drawdown','var95','es95','sharpe')
    holdout_metrics={m:{k:float(v) for k,v in metrics(test[m],12,rf).items() if k in keep} for m in test}
    curves={m:{'dates':[str(i.date()) for i in test.index],
               'cumulative':[float(v) for v in ((1+test[m]).cumprod()-1).values],
               'drawdown':[float(v) for v in (((1+test[m]).cumprod()/np.maximum((1+test[m]).cumprod().cummax(),1))-1).values]}
            for m in test}
    turnover={m:average_turnover(frame) for m,frame in result['weights'].items()}
    return {'status':'ok','selected':selection['selected'],'benchmark':BENCH,'cost_bps':cost_bps,
            'development_period':[str(R.index[0].date()),str(R.index[development_end-1].date())],
            'purge_period':[str(R.index[development_end].date()),str(R.index[holdout_start-1].date())],
            'holdout_period':[str(start_date.date()),str(R.index[-1].date())],
            'purge_months':purge_months,'test_months':len(test),'metrics':holdout_metrics,'equity_curves':curves,'turnover':turnover,
            'beats_equal_weight':bool(holdout_metrics[selection['selected']]['sharpe']>holdout_metrics[BENCH]['sharpe']) if BENCH in holdout_metrics else None}
def analyze(sym,horizon=3,amount=None,rf=RF):
    """จุดเข้าเดียวสำหรับ UI/API: ตรวจ 5-8 ตัว → เลือกโมเดล → หาน้ำหนัก; ถ้าหลักฐานไม่พอจะไม่บังคับเลือก (optimization=None)"""
    sym=validate_request(sym,horizon,amount); sel=select_model(sym,horizon,rf)
    if sel['status']!='ok': return dict(selection=sel,optimization=None,model=None)
    return dict(selection=sel,optimization=optimize(sym,[sel['selected']],horizon,rf),model=sel['selected'])
