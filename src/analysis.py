import numpy as np, pandas as pd, functools
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from .data import load, monthly, fx_comparison
RF=0.02  # สมมติฐาน risk-free ต่อปี
def risk_level(annual_vol):
    """จัดระดับความผันผวนย้อนหลังต่อปีเพื่อสื่อสารความเสี่ยงรายสินทรัพย์"""
    if not np.isfinite(annual_vol) or annual_vol < 0: raise ValueError('annual_vol ต้องเป็นค่าจำกัดที่ไม่ติดลบ')
    if annual_vol < .05: return 'ต่ำ'
    if annual_vol < .15: return 'ปานกลาง'
    if annual_vol < .30: return 'สูง'
    return 'สูงมาก'
def metrics(r,ppy,rf=RF):
    r=r.dropna(); w=(1+r).cumprod(); ann=w.iloc[-1]**(ppy/len(r))-1; vol=r.std()*ppy**.5
    dd=(w/np.maximum(w.cummax(),1)-1).min(); var=-r.quantile(.05); down=np.sqrt((np.minimum(r-rf/ppy,0)**2).mean()*ppy)
    return dict(cumulative=w.iloc[-1]-1,annual_return=ann,mean=r.mean(),median=r.median(),std=r.std(),annual_vol=vol,skew=r.skew(),kurtosis=r.kurt(),max=r.max(),min=r.min(),sharpe=(r.mean()*ppy-rf)/vol,sortino=(r.mean()*ppy-rf)/down,max_drawdown=dd,calmar=ann/abs(dd) if dd else np.nan,var95=var,es95=-r[r<=-var].mean())
def stock_table():
    px,q=load()
    return pd.DataFrame({s:metrics(x.pct_change(),q.n[s]/((x.index[-1]-x.index[0]).days/365.25)) for s,x in px.items()}).T
def fx_impact(symbols):
    """สรุปและคืนผลตอบแทน USD, THB และ FX ที่จับคู่กันสำหรับสินทรัพย์สหรัฐ."""
    symbols=list(symbols)
    series=fx_comparison(symbols)
    summary={}
    for symbol in symbols:
        usd=series['usd'][symbol].dropna(); thb=series['thb'][symbol].dropna(); fx=series['fx'][symbol].dropna()
        summary[symbol]={
            'usd_annual_return':float(metrics(usd,12)['annual_return']),
            'usd_annual_vol':float(metrics(usd,12)['annual_vol']),
            'thb_annual_return':float(metrics(thb,12)['annual_return']),
            'thb_annual_vol':float(metrics(thb,12)['annual_vol']),
            'fx_annual_return':float(metrics(fx,12)['annual_return']),
            'fx_annual_vol':float(metrics(fx,12)['annual_vol']),
            'volatility_change_thb_minus_usd':float(metrics(thb,12)['annual_vol']-metrics(usd,12)['annual_vol']),
            'months':int(min(len(usd),len(thb),len(fx))),
        }
    def pack(frame):
        return {'dates':[str(i.date()) for i in frame.index],
                'assets':{s:[None if pd.isna(v) else float(v) for v in frame[s].values] for s in frame.columns}}
    return {'summary':summary,'monthly_returns':{'usd':pack(series['usd']),'thb':pack(series['thb']),'fx':pack(series['fx'])},
            'note':'ความผันผวน THB รวมผลตอบแทนสินทรัพย์ USD และ FX; ส่วนต่าง volatility เป็นการเปรียบเทียบ ไม่ใช่การแยก contribution แบบบวกตรง ๆ'}
def feats(r):
    return pd.DataFrame({'l1':r,'l2':r.shift(),'m3':r.rolling(3).mean(),'m12':r.rolling(12).mean(),'v6':r.rolling(6).std()})
MODELS={'historical_mean':None,'rolling_mean':None,'ridge':lambda:Ridge(alpha=1),'random_forest':lambda:RandomForestRegressor(30,max_depth=3,min_samples_leaf=5,random_state=0)}
@functools.lru_cache
def forecast(symbol,h):
    if h not in (1,3,6,12): raise ValueError('horizon ต้องเป็น 1,3,6,12')
    r=monthly([symbol])[symbol].dropna(); X=feats(r)
    y=np.expm1(np.log1p(r).rolling(h).sum()).shift(-h)
    def pred(t,name):
        hist=r.iloc[:t+1]
        if name=='historical_mean': return (1+hist.mean())**h-1
        if name=='rolling_mean': return (1+hist.tail(12).mean())**h-1
        tr=slice(11,t-h+1)  # เป้าหมายของ train ต้องรู้แล้ว ณ เวลา t
        return MODELS[name]().fit(X.iloc[tr],y.iloc[tr]).predict(X.iloc[[t]])[0]
    test=range(max(36,len(r)-h-36),len(r)-h)
    if len(test)<6: raise ValueError(f'{symbol}: ข้อมูลไม่พอสำหรับ {h} เดือน')
    ev={}
    for n in MODELS:
        e=np.array([pred(t,n)-y.iloc[t] for t in test]); ev[n]=dict(mae=np.abs(e).mean(),rmse=np.sqrt((e**2).mean()))
    best=min(ev,key=lambda n:ev[n]['rmse'])
    # ความเสี่ยง: เปรียบเทียบ rolling 12 เดือน กับ EWMA (lambda .94)
    vols={'rolling':r.rolling(12).std(),'ewma':np.sqrt((r**2).ewm(alpha=.06).mean())}
    real=np.sqrt((r**2).rolling(h).mean()).shift(-h)
    rerr={k:float(np.sqrt(((v-real).iloc[list(test)]**2).mean())) for k,v in vols.items()}
    rm=min(rerr,key=rerr.get)
    err=np.array([y.iloc[t]-pred(t,best) for t in test]); p=pred(len(r)-1,best)
    return dict(q10=float(p+np.quantile(err,.1)),q90=float(p+np.quantile(err,.9)),symbol=symbol,horizon=h,model=best,forecast_return=float(pred(len(r)-1,best)),mae=ev[best]['mae'],rmse=ev[best]['rmse'],baseline_rmse=ev['historical_mean']['rmse'],risk_model=rm,forecast_risk=float(vols[rm].iloc[-1]*h**.5),risk_rmse=rerr[rm],n_test=len(test),all_models=ev)
