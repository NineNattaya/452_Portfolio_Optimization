import pandas as pd, numpy as np, functools
PATH='data/raw/stock_data_10years.xlsx'
START_DATE=pd.Timestamp('2016-12-01')
END_DATE=pd.Timestamp('2026-12-01')
@functools.lru_cache(maxsize=1)
def fx():
    d=pd.read_csv('data/raw/usdthb.csv',parse_dates=['Date']); return d.set_index('Date')['Exchange rate'].dropna()
@functools.lru_cache
def _load_all():
    px,usd_px,fx_px,q={},{},{},[]
    for s,v in pd.read_excel(PATH,sheet_name=None,header=None).items():
        yahoo=v.iat[0,0]=='Price'
        d=v.iloc[3 if yahoo else 1:]
        x=pd.Series(pd.to_numeric(d[1],errors='coerce').values,index=pd.DatetimeIndex(pd.to_datetime(d[0]),name='date'),name='price').sort_index()
        dup=int(x.index.duplicated().sum()); na=int(x.isna().sum())
        x=x[~x.index.duplicated()].dropna(); x=x[x>0]
        if yahoo:
            rates=fx().reindex(x.index,method='ffill',tolerance=pd.Timedelta('7D')).dropna()
            usd_px[s]=x.reindex(rates.index)
            fx_px[s]=rates
            x=usd_px[s]*rates
        x=x.loc[START_DATE:END_DATE]
        if yahoo:
            usd_px[s]=usd_px[s].loc[START_DATE:END_DATE]
            fx_px[s]=fx_px[s].loc[START_DATE:END_DATE]
        px[s]=x; r=x.pct_change()
        q.append(dict(symbol=s,source='สหรัฐ (แปลง USD เป็น THB)' if yahoo else 'กองทุนไทย (NAV)',start=str(x.index[0].date()),end=str(x.index[-1].date()),n=len(x),missing=na,duplicates=dup,moves_over_20pct=int((r.abs()>.2).sum()),max_gap_days=int(x.index.to_series().diff().dt.days.max()),zero_return_share=round(float((r==0).mean()),3)))
    return px,pd.DataFrame(q).set_index('symbol'),usd_px,fx_px
@functools.lru_cache(maxsize=1)
def load():
    """ราคา THB สำหรับแอปเดิม พร้อม metadata; ใช้ usd_monthly/fx_comparison เมื่อต้องแยก FX"""
    px,quality,_,_=_load_all()
    return px,quality
def _monthly_returns(prices,symbols):
    missing=set(symbols)-set(prices)
    if missing: raise ValueError(f'ไม่มีข้อมูลราคาสำหรับ: {sorted(missing)}')
    if not symbols: raise ValueError('ต้องระบุสินทรัพย์อย่างน้อย 1 ตัว')
    latest=min(prices[s].index[-1] for s in symbols)
    end=latest if latest.is_month_end else latest+pd.offsets.MonthEnd(-1)
    m=pd.DataFrame({s:prices[s].resample('ME').last() for s in symbols}).loc[:end]
    return m.pct_change(fill_method=None).iloc[1:]
def monthly(symbols=None,currency='THB'):
    """ผลตอบแทนรายเดือน; USD ใช้เฉพาะสินทรัพย์สหรัฐ ส่วน THB เป็นสกุลฐานเดิมของแอป."""
    if currency not in ('USD','THB'):
        raise ValueError("currency ต้องเป็น 'USD' หรือ 'THB'")
    thb,_,usd,_=_load_all()
    symbols=list(symbols) if symbols else list(usd if currency=='USD' else thb)
    if currency=='USD':
        non_us=set(symbols)-set(usd)
        if non_us:
            raise ValueError(f"เปรียบเทียบสกุล USD ได้เฉพาะสินทรัพย์สหรัฐ: {sorted(non_us)}")
        prices=usd
    else:
        prices=thb
    return _monthly_returns(prices,symbols)
def monthly_expanding(symbols):
    """Monthly THB returns with pre-inception gaps preserved for point-in-time universe backtests."""
    symbols=list(symbols)
    if not symbols: raise ValueError('ต้องระบุสินทรัพย์อย่างน้อย 1 ตัว')
    prices,_,_,_=_load_all()
    missing=set(symbols)-set(prices)
    if missing: raise ValueError(f'ไม่มีข้อมูลราคาสำหรับ: {sorted(missing)}')
    latest=min(prices[s].index[-1] for s in symbols)
    last_complete=latest if latest.is_month_end else latest+pd.offsets.MonthEnd(-1)
    monthly_prices=pd.DataFrame({s:prices[s].resample('ME').last() for s in symbols}).loc[:last_complete]
    return monthly_prices.pct_change(fill_method=None).iloc[1:]
def fx_comparison(symbols):
    """คืนผลตอบแทนรายเดือน USD/THB ของสินทรัพย์สหรัฐชุดเดียวกัน เพื่อแยกผลค่าเงิน."""
    symbols=list(symbols)
    usd=monthly(symbols,currency='USD')
    thb=monthly(symbols,currency='THB')
    common=usd.index.intersection(thb.index)
    return {'usd':usd.loc[common], 'thb':thb.loc[common], 'fx':fx_monthly(symbols).loc[common]}
def fx_monthly(symbols=None):
    """การเปลี่ยนแปลง FX รายเดือนที่จับคู่กับวันสิ้นเดือนของราคาสินทรัพย์สหรัฐ."""
    symbols=list(symbols) if symbols is not None else list(_load_all()[2])
    _,_,usd,fx_prices=_load_all()
    missing=set(symbols)-set(fx_prices)
    if missing: raise ValueError(f"ไม่มีอนุกรม FX สำหรับสินทรัพย์สหรัฐ: {sorted(missing)}")
    end=min(usd[s].index[-1] for s in symbols)+pd.offsets.MonthEnd(0)
    rates=pd.DataFrame({s:fx_prices[s].resample('ME').last() for s in symbols}).loc[:end]
    return rates.pct_change(fill_method=None).iloc[1:]
