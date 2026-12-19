import functools, numpy as np, pandas as pd, pytest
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
    for m in ('markowitz_robust','black_litterman_robust','black_litterman_shrink'):
        w=P.weights(R,m); assert w.max()<=.25+1e-8
    shrink_mu=P.expected_returns(R,'black_litterman_shrink')
    assert shrink_mu.shape==(len(S),) and np.isfinite(shrink_mu).all()
    assert np.isclose(P.weights(R,'hrp_average').sum(),1)
    assert np.isclose(P.weights(R,'risk_parity_ewma').sum(),1)
    with pytest.raises(ValueError): P.solve(lambda w:float(w@w),5,max_weight=.19)
    w=P.weights(R,'risk_parity'); c=w*(P.cov(R)@w); assert np.allclose(c/c.sum(),.2,atol=1e-3)
    r=P.optimize(S,['hrp'])['results']['hrp']; assert np.isclose(sum(r['risk_contribution'].values()),r['expected_vol'])
def test_no_lookahead(monkeypatch):
    a=P.backtest(S,['markowitz_minvol'])['weights']['markowitz_minvol'].iloc[0]
    R=P.common(S).copy(); R.iloc[36:]*=-3; monkeypatch.setattr(P,'common',lambda s:R)
    assert np.allclose(a,P.backtest(S,['markowitz_minvol'])['weights']['markowitz_minvol'].iloc[0])
def test_usd_thb_fx_comparison():
    usd=data.monthly(['MSFT'],currency='USD')['MSFT']
    thb=data.monthly(['MSFT'],currency='THB')['MSFT']
    fx=data.fx_monthly(['MSFT'])['MSFT']
    aligned=pd.concat([usd.rename('usd'),thb.rename('thb'),fx.rename('fx')],axis=1).dropna()
    assert len(aligned)>=36
    # Simple returns compound across USD and FX; allow small discrepancy from month-end/date alignment.
    assert np.allclose((1+aligned.usd)*(1+aligned.fx),1+aligned.thb,atol=.003,rtol=.003)
    assert data.monthly(currency='USD').columns.isin(data.fx_monthly().columns).all()
    with pytest.raises(ValueError): data.monthly(['SCB_SET50'],currency='USD')

def test_monthly_expanding_preserves_pre_inception_gaps():
    R=data.monthly_expanding(['KT_PIF_A','KT_BOND','PVDKTFIX_1Y3Y','PVDKTSS','KT_GEQ_A'])
    assert R['KT_PIF_A'].first_valid_index() < R['PVDKTFIX_1Y3Y'].first_valid_index()
    assert R['PVDKTFIX_1Y3Y'].first_valid_index() < R['KT_GEQ_A'].first_valid_index()
    assert R['PVDKTFIX_1Y3Y'].isna().any() and R['KT_GEQ_A'].isna().any()
    assert not (R['PVDKTFIX_1Y3Y'].fillna(0).equals(R['PVDKTFIX_1Y3Y']))

def test_dynamic_universe_enters_assets_after_minimum_history():
    assets=['KT_PIF_A','KT_BOND','PVDKTFIX_1Y3Y','PVDKTSS','KT_GEQ_A']
    R=data.monthly_expanding(assets)
    result=P.dynamic_universe_backtest(R,models=['equal_weight'],window=36,min_history=12,min_assets=2,cost_bps=15,rebalance=3)
    assert result['errors']=={}
    counts=result['universe'].drop_duplicates(['date','asset_count']).groupby('asset_count')['date'].nunique()
    assert set(counts.index)=={2,4,5}
    assert result['returns'].index.min()==pd.Timestamp('2018-01-31')
    weights=result['weights']['equal_weight']
    first=weights.iloc[0]
    assert np.isclose(first[['KT_PIF_A','KT_BOND']].sum(),1)
    assert np.isclose(first[['PVDKTFIX_1Y3Y','PVDKTSS','KT_GEQ_A']].sum(),0)
    assert (result['metrics']['annual_vol']>=0).all()

def test_dynamic_universe_does_not_use_future_returns():
    assets=['KT_PIF_A','KT_BOND','PVDKTFIX_1Y3Y','PVDKTSS','KT_GEQ_A']
    R=data.monthly_expanding(assets)
    original=P.dynamic_universe_backtest(R,models=['risk_parity'],window=36,min_history=12,min_assets=2,cost_bps=15)
    changed=R.copy(); cutoff=changed.index[75]; changed.loc[cutoff:]=changed.loc[cutoff:]*-3
    altered=P.dynamic_universe_backtest(changed,models=['risk_parity'],window=36,min_history=12,min_assets=2,cost_bps=15)
    before=cutoff
    w1=original['weights']['risk_parity'].loc[original['weights']['risk_parity'].index<before]
    w2=altered['weights']['risk_parity'].loc[altered['weights']['risk_parity'].index<before]
    pd.testing.assert_frame_equal(w1,w2)

def test_dynamic_universe_transaction_cost_sensitivity():
    dates=pd.date_range('2020-01-31',periods=15,freq='ME')
    R=pd.DataFrame({'A':[.01,-.02,.03,-.01,.015,-.005,.02,-.015,.01,-.01,.025,-.02,.012,-.008,.018],
                    'B':[-.01,.01,-.02,.03,-.015,.002,-.01,.02,-.005,.015,-.02,.01,-.012,.025,-.01]},index=dates)
    free=P.dynamic_universe_backtest(R,models=['equal_weight'],window=6,min_history=2,min_assets=2,cost_bps=0,rebalance=3)
    costly=P.dynamic_universe_backtest(R,models=['equal_weight'],window=6,min_history=2,min_assets=2,cost_bps=100,rebalance=3)
    pd.testing.assert_frame_equal(free['weights']['equal_weight'],costly['weights']['equal_weight'])
    assert costly['returns']['equal_weight'].sum() < free['returns']['equal_weight'].sum()

def test_api():
    c=TestClient(app); assert len(c.get('/api/stocks').json())==19
    for bad in [S[:4],S[:4]+['XXX']]: assert c.post('/api/portfolio/optimize',json={'selected_stocks':bad}).status_code==422
    assert c.post('/api/portfolio/optimize',json={'selected_stocks':S,'forecast_horizon':2}).status_code==422
    fx=c.post('/api/analysis/fx-impact',json={'selected_stocks':['MSFT']})
    assert fx.status_code==200 and 'MSFT' in fx.json()['summary']
    assert c.post('/api/analysis/fx-impact',json={'selected_stocks':['SCB_SET50']}).status_code==422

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
def test_true_holdout_is_separate_and_horizon_purged(monkeypatch):
    P._select.cache_clear()
    R=P.common(S)
    calls=[]
    original=P._select.__wrapped__
    def select_development(key,h,rf,development_end=None,cost_bps=P.DEFAULT_COST_BPS):
        calls.append(development_end)
        return original(key,h,rf,development_end,cost_bps)
    monkeypatch.setattr(P,'_select',functools.lru_cache(maxsize=128)(select_development))
    result=P.select_model(S,3)
    n_hold=max(P.MIN_HOLDOUT,int(np.ceil(len(R)*P.HOLDOUT_FRACTION)))
    assert calls==[len(R)-n_hold-3]
    assert result['holdout']['purge_months']==3
    assert result['holdout']['period']==[str(R.index[-n_hold].date()),str(R.index[-1].date())]
    assert result['holdout']['status']=='reserved'
    holdout=P.evaluate_holdout(S,3)
    if holdout['status']=='ok':
        assert holdout['test_months']==n_hold
        assert holdout['purge_months']==3
        assert holdout['purge_period'][1] < holdout['holdout_period'][0]
        assert set(holdout['metrics'])==set(P.CANDIDATES+[P.BENCH])
    P._select.cache_clear()
def test_insufficient_evidence_not_forced(monkeypatch):
    P._select.cache_clear(); monkeypatch.setattr(P,'MIN_TEST',10**4)
    s=P.select_model(S,3); assert s['status']=='insufficient' and s['selected'] is None
    assert P.analyze(S,3)['optimization'] is None; P._select.cache_clear()
