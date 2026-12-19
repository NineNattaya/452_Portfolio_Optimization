from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from src import data, analysis as A, portfolio as P
app=FastAPI(title='Portfolio DSS')
LAST={}
class Req(BaseModel):
    selected_stocks:list[str]
    models:list[str]=P.ALL
    forecast_horizon:int=3
    investment_amount:float|None=None
class FxReq(BaseModel):
    selected_stocks:list[str]
class BT(Req):
    window:int=Field(36,ge=24); cost_bps:float=Field(0,ge=0)
def known(s):
    if s not in data.load()[0]: raise HTTPException(404,'ไม่พบ symbol')
def run(f):
    try: return f()
    except (ValueError,RuntimeError) as e: raise HTTPException(422,str(e))
@app.get('/api/stocks')
def stocks(): return data.load()[1].reset_index().to_dict('records')
@app.get('/api/stocks/{s}')
def stock(s:str):
    known(s); x=data.load()[0][s]
    return {**data.load()[1].loc[s].to_dict(),'latest_price':float(x.iloc[-1]),'prices':{str(k.date()):v for k,v in x.items()}}
@app.get('/api/stocks/{s}/analysis')
def analysis(s:str): known(s); return A.stock_table().loc[s].to_dict()
@app.get('/api/stocks/{s}/forecast')
def fc(s:str,horizon:int=3): known(s); return run(lambda:A.forecast(s,horizon))
@app.post('/api/analysis/fx-impact')
def fx_impact(r:FxReq):
    return run(lambda:A.fx_impact(r.selected_stocks))
@app.post('/api/portfolio/select-model')
def select(r:Req): return run(lambda:{k:v for k,v in P.select_model(r.selected_stocks,r.forecast_horizon).items() if k!='curves'})
@app.post('/api/portfolio/evaluate-holdout')
def evaluate_holdout(r:Req): return run(lambda:P.evaluate_holdout(r.selected_stocks,r.forecast_horizon))
@app.post('/api/portfolio/optimize')
def opt(r:Req):
    # validate_request (5-8 ตัว, ไม่ซ้ำ, รู้จัก symbol, horizon, amount) ทำงานซ้ำฝั่ง server ทุกครั้ง ไม่พึ่ง UI
    def go():
        x=P.analyze(r.selected_stocks,r.forecast_horizon,r.investment_amount); x['selection']={k:v for k,v in x['selection'].items() if k!='curves'}; return x
    LAST['optimize']=run(go); return LAST['optimize']
@app.get('/api/portfolio/results')
def results(): return LAST
