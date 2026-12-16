import numpy as np, pytest
from fastapi.testclient import TestClient
from src import analysis as A, data, portfolio as P
from api import app
S=['MSFT','JNJ','TLT','SCB_SET50','KT_GOLD']
def test_risk_level_boundaries():
    assert A.risk_level(.0499) == 'ต่ำ'
    assert A.risk_level(.05) == 'ปานกลาง'
    assert A.risk_level(.15) == 'สูง'
    assert A.risk_level(.30) == 'สูงมาก'
    for bad in (float('nan'), float('inf'), -0.01):
        with pytest.raises(ValueError): A.risk_level(bad)

def test_weights_and_risk():
    R=P.common(S)
    for m in P.ALL:
        w=P.weights(R,m); assert w.min()>=0 and np.isclose(w.sum(),1) and np.isfinite(w).all()
    w=P.weights(R,'risk_parity'); c=w*(P.cov(R)@w); assert np.allclose(c/c.sum(),.2,atol=1e-3)
    r=P.optimize(S,['hrp'])['results']['hrp']; assert np.isclose(sum(r['risk_contribution'].values()),r['expected_vol'])
def test_no_lookahead(monkeypatch):
    a=P.backtest(S,['markowitz_minvol'])['weights']['markowitz_minvol'].iloc[0]
    R=P.common(S).copy(); R.iloc[36:]*=-3; monkeypatch.setattr(P,'common',lambda s:R)
    assert np.allclose(a,P.backtest(S,['markowitz_minvol'])['weights']['markowitz_minvol'].iloc[0])
def test_api():
    c=TestClient(app); assert len(c.get('/api/stocks').json())==19
    for bad in [S[:4],S[:4]+['XXX']]: assert c.post('/api/portfolio/optimize',json={'selected_stocks':bad}).status_code==422
    assert c.post('/api/portfolio/optimize',json={'selected_stocks':S,'forecast_horizon':2}).status_code==422

def test_backend_rejects_bad_selection():
    c=TestClient(app); ok=S+['AAPL']
    for bad in [S[:4],S+['AAPL','NVDA','AMZN','META'],S+[S[0]],[],S[:4]+['XXX']]:
        r=c.post('/api/portfolio/optimize',json={'selected_stocks':bad}); assert r.status_code==422,bad
        assert c.post('/api/portfolio/select-model',json={'selected_stocks':bad}).status_code==422
    assert c.post('/api/portfolio/optimize',json={'selected_stocks':ok,'investment_amount':-1}).status_code==422
    for n in (5,8):
        x=c.post('/api/portfolio/select-model',json={'selected_stocks':list(data.load()[0])[:n],'forecast_horizon':3}); assert x.status_code==200,x.text
def test_python_entrypoints_validate():
    for f in (P.analyze,P.optimize,P.backtest,P.select_model):
        with pytest.raises(ValueError): f(S[:4])
        with pytest.raises(ValueError): f(list(data.load()[0])[:9])
def test_select_model_writes_utf8_selection_report(monkeypatch,tmp_path):
    out={'status':'ok','selected':'hrp','reason':'ภาษาไทย','curves':None}
    monkeypatch.setattr(P,'LOG',tmp_path)
    monkeypatch.setattr(P,'_select',lambda *args:out)
    result=P.select_model(S,3)
    report=tmp_path/f"{'-'.join(sorted(S))}_h3.json"
    assert result is out and report.is_file()
    assert 'ภาษาไทย' in report.read_text(encoding='utf-8')
def test_model_selection_walk_forward_no_leak(monkeypatch):
    P._select.cache_clear(); a=P._select(tuple(sorted(S)),3,P.RF)
    # เปลี่ยนข้อมูลช่วงท้ายสุด 12 เดือน: น้ำหนักช่วงก่อนหน้า (ใช้ train ก่อนวันนั้น) ต้องไม่เปลี่ยน
    R=P.common(S).copy(); R.iloc[-12:]*=-3; monkeypatch.setattr(P,'common',lambda s:R); P._select.cache_clear()
    wa=P.backtest(S,['hrp'],rebalance=3)['weights']['hrp']; monkeypatch.undo()
    wb=P.backtest(S,['hrp'],rebalance=3)['weights']['hrp']; n=len(wa)-4
    assert np.allclose(wa.iloc[:n],wb.iloc[:n]); P._select.cache_clear()
    assert a['status'] in ('ok','insufficient') and a['test_months']>=P.MIN_TEST
def test_insufficient_evidence_not_forced(monkeypatch):
    P._select.cache_clear(); monkeypatch.setattr(P,'MIN_TEST',10**4)
    s=P.select_model(S,3); assert s['status']=='insufficient' and s['selected'] is None
    assert P.analyze(S,3)['optimization'] is None; P._select.cache_clear()
