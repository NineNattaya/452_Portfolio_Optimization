import pandas as pd, numpy as np, functools
PATH='data/raw/stock_data_10years.xlsx'
START_DATE=pd.Timestamp('2016-12-01')
END_DATE=pd.Timestamp('2026-12-01')
def fx():
    d=pd.read_csv('data/raw/usdthb.csv',parse_dates=['Date']); return d.set_index('Date')['Exchange rate'].dropna()
@functools.lru_cache
def load():
    px,q={},[]
    for s,v in pd.read_excel(PATH,sheet_name=None,header=None).items():
        yahoo=v.iat[0,0]=='Price'
        d=v.iloc[3 if yahoo else 1:]
        x=pd.Series(pd.to_numeric(d[1],errors='coerce').values,index=pd.DatetimeIndex(pd.to_datetime(d[0]),name='date'),name='price').sort_index()
        dup=int(x.index.duplicated().sum()); na=int(x.isna().sum())
        x=x[~x.index.duplicated()].dropna(); x=x[x>0]
        if yahoo: x=(x*fx().reindex(x.index,method='ffill',tolerance=pd.Timedelta('7D'))).dropna()
        x=x.loc[START_DATE:END_DATE]
        px[s]=x; r=x.pct_change()
        q.append(dict(symbol=s,source='สหรัฐ (แปลง USD เป็น THB)' if yahoo else 'กองทุนไทย (NAV)',start=str(x.index[0].date()),end=str(x.index[-1].date()),n=len(x),missing=na,duplicates=dup,moves_over_20pct=int((r.abs()>.2).sum()),max_gap_days=int(x.index.to_series().diff().dt.days.max()),zero_return_share=round(float((r==0).mean()),3)))
    return px,pd.DataFrame(q).set_index('symbol')
def monthly(symbols=None):
    """ผลตอบแทนรายเดือน ตัดเดือนที่ยังไม่ครบ (เดือนล่าสุดของชุดข้อมูลที่จบก่อน) ไม่ forward fill"""
    px,_=load(); end=min(x.index[-1] for x in px.values())+pd.offsets.MonthEnd(0)
    m=pd.DataFrame({s:px[s].resample('ME').last() for s in (symbols or px)}).loc[:end]
    return m.pct_change(fill_method=None).iloc[1:]
