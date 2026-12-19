import os, logging, numpy as np, pandas as pd, streamlit as st, plotly.express as px, plotly.graph_objects as go
from src import data, analysis as A, portfolio as P, ui, assets as AS
st.set_page_config(page_title='Port Optimizer', layout='wide', initial_sidebar_state='expanded')
ui.begin()
prices, Q = data.load(); syms = list(prices)
TH = {'annual_return': 'ผลตอบแทนต่อปี (%)', 'cumulative': 'ผลตอบแทนสะสม (%)', 'annual_vol': 'ความผันผวนต่อปี (%)', 'sharpe': 'Sharpe (ผลตอบแทนส่วนเกินต่อความเสี่ยง)', 'max_drawdown': 'ขาดทุนสูงสุดจากจุดสูงสุด (%)', 'var95': 'VaR 95% ต่อวัน (%)', 'es95': 'Expected Shortfall 95% ต่อวัน (%)', 'mean': 'ผลตอบแทนเฉลี่ยรายวัน (%)', 'std': 'ความผันผวนรายวัน (%)', 'forecast_return': 'ผลตอบแทนคาดการณ์ 3 เดือน (%)', 'forecast_risk': 'ความเสี่ยงคาดการณ์ 3 เดือน (%)'}
RET_UNIT = 'Annualised return (% p.a.)'; VOL_UNIT = 'Annualised volatility (% p.a.)'
MODEL = {'markowitz': 'Markowitz (Max Sharpe) · legacy', 'black_litterman': 'Black-Litterman · legacy', 'risk_parity': 'Risk Parity · Ledoit–Wolf', 'hrp': 'HRP · single linkage', 'equal_weight': 'Equal Weight (1/N) — benchmark',
         'markowitz_minvol':'Markowitz · minimum volatility',
         'markowitz_robust':'Markowitz · shrinkage + 25% cap','black_litterman_robust':'Black–Litterman · damped view + 25% cap',
         'black_litterman_shrink':'Black–Litterman · empirical view shrinkage + adaptive Ω',
         'risk_parity_ewma':'Risk Parity · EWMA covariance','hrp_average':'HRP · average linkage'}
def pct(d):
    d = d.copy()
    for c in d.columns:
        if c != 'sharpe': d[c] = d[c] * 100
    return d.rename(columns=TH)
table, chart, cards = ui.table, ui.chart, ui.cards
def lines(d, title, y, desc, cmap=None, x='วันที่'):
    f = px.line(d, color_discrete_map=cmap or {}, color_discrete_sequence=ui.COL); chart(f, title, x, y, desc, height=420)
@st.cache_data
def stats(start, end):
    out = {}
    for s, x in prices.items():
        x = x.loc[start:end]
        if len(x) > 30: out[s] = A.metrics(x.pct_change(), len(x) / max((x.index[-1] - x.index[0]).days / 365.25, .1))
    return pd.DataFrame(out).T
lo = min(x.index[0] for x in prices.values()).date(); hi = max(x.index[-1] for x in prices.values()).date()
TAG = 'ข้อมูลถึง ' + hi.strftime('%d/%m/%Y')
def date_range(k):
    """ตัวเลือกช่วงเวลา (UI เท่านั้น) คืนค่า (start,end) หรือ None ถ้ายังเลือกไม่ครบ"""
    a, b = st.columns([1, 2]); n = a.selectbox('ช่วงย้อนหลัง', ['กำหนดเอง', 1, 3, 5, 10], key=k + '_n', format_func=lambda v: v if isinstance(v, str) else f'{v} ปีล่าสุด')
    rng = b.date_input('ช่วงวันที่', (lo, hi), lo, hi, key=k + '_r', disabled=n != 'กำหนดเอง', format='DD/MM/YYYY')
    if n != 'กำหนดเอง': rng = ((pd.Timestamp(hi) - pd.DateOffset(years=n)).date(), hi)
    if len(rng) < 2: ui.empty('เลือกวันสิ้นสุด', 'กรุณาเลือกวันที่สิ้นสุดของช่วงเวลา', 'calendar-range'); return None
    return rng
def ext(s, f):
    s = s.dropna(); return (f(s), s[f(s)]) if len(s) else (None, None)
def hm(C, show):
    """Correlation matrix: กราฟเดียว สลับแค่ตัวเลขในช่องด้วย texttemplate (สี สเกล ขนาด ข้อมูลเหมือนเดิม)"""
    f = go.Figure(go.Heatmap(z=C.values, x=list(C.columns), y=list(C.index), zmin=-1, zmax=1, colorscale=ui.diverging(), xgap=1, ygap=1,
        texttemplate='%{z:.2f}' if show else None, textfont=dict(size=10), hovertemplate='%{y} × %{x}<br>Correlation: %{z:.2f}<extra></extra>',
        colorbar=dict(title='ρ', tickvals=[-1, -.5, 0, .5, 1], ticktext=['-1', '-0.5', '0', '+0.5', '+1'], outlinewidth=0, thickness=14)))
    f.update_yaxes(autorange='reversed'); f.update_xaxes(tickangle=-45); return f

def overview():
    ui.page_head('Overview', 'สรุปผลตอบแทนและความเสี่ยงย้อนหลังของสินทรัพย์ทั้งหมด คำนวณใหม่ตามช่วงวันที่ที่เลือก', TAG)
    rng = date_range('ov')
    if rng is None: return
    s, e = rng; p = ui.pal()
    with st.spinner('กำลังคำนวณ'): T = stats(s, e)
    if T.empty: ui.empty('ข้อมูลไม่เพียงพอ', f'ไม่มีสินทรัพย์ที่มีข้อมูลมากกว่า 30 รายการในช่วง {s} ถึง {e} กรุณาขยายช่วงวันที่', 'inbox'); return
    skipped = [x for x in syms if x not in T.index]
    ui.section('Summary')
    (hr, hv), (lr, lv), (hh, hhv), (ll, llv) = ext(T.annual_return, pd.Series.idxmax), ext(T.annual_return, pd.Series.idxmin), ext(T.annual_vol, pd.Series.idxmax), ext(T.annual_vol, pd.Series.idxmin)
    if len(T) < 2 or hr is None or hh is None: ui.empty('ข้อมูลไม่เพียงพอสำหรับจัดอันดับ', 'ต้องมีสินทรัพย์อย่างน้อย 2 รายการในช่วงที่เลือก', 'triangle-alert')
    else:
        sub = f'จาก {len(T)} สินทรัพย์ · {s} ถึง {e}'
        cards([dict(name='Highest Return', icon='trending-up', ticker=hr, value=f'{hv*100:+.2f}', unit='% ต่อปี', sub=sub, tone='pos' if hv > 0 else 'neg', accent='green'),
               dict(name='Lowest Return', icon='trending-down', ticker=lr, value=f'{lv*100:+.2f}', unit='% ต่อปี', sub=sub, tone='pos' if lv > 0 else 'neg', accent='gray'),
               dict(name='Highest Volatility', icon='activity', ticker=hh, value=f'{hhv*100:.2f}', unit='% ต่อปี', sub=sub, accent='amber'),
               dict(name='Lowest Volatility', icon='waves', ticker=ll, value=f'{llv*100:.2f}', unit='% ต่อปี', sub=sub, accent='blue')])
    ui.note('<b>นิยาม</b> · Return = ผลตอบแทนต่อปีแบบทบต้น (annualised) จากราคา/NAV เป็นบาท · Volatility = ส่วนเบี่ยงเบนมาตรฐานของผลตอบแทนรายวัน × √(จำนวนวันซื้อขายต่อปี) · ใช้นิยามเดียวกันทั้งเว็บไซต์' + (f'<br>ไม่นำมาคำนวณ (ข้อมูลไม่เกิน 30 รายการในช่วงนี้): {", ".join(skipped)}' if skipped else ''))
    ui.section('Charts')
    r = (T.annual_return.dropna() * 100).sort_values(ascending=False)
    v = (T.annual_vol.dropna() * 100).sort_values(ascending=False)
    chart(go.Figure(go.Bar(x=r.index, y=r, marker_color=[p['POS'] if v_ >= 0 else p['NEG'] for v_ in r], customdata=[AS.name(i) for i in r.index], hovertemplate='<b>%{x}</b> · %{customdata}<br>Return: %{y:.2f}% p.a.<extra></extra>')), 'Stock Return Comparison', 'Asset (ticker)', RET_UNIT, 'ผลตอบแทนต่อปีของแต่ละสินทรัพย์ (เขียว = บวก, เหลืองเข้ม = ลบ) ดูว่าตัวใดให้ผลตอบแทนสูงหรือต่ำกว่ากัน', height=420)
    ar, sh, av = T.annual_return.dropna(), T.sharpe.dropna(), T.annual_vol.dropna()
    c1, c2 = st.columns(2)
    with c1:
        with ui.card():
            ui.head('ภาพรวมสินทรัพย์', f'สัดส่วนจาก {len(T)} สินทรัพย์ในช่วงที่เลือก')
            ui.rings([('ผลตอบแทนเป็นบวก', (ar > 0).mean() * 100 if len(ar) else 0, f'{int((ar > 0).sum())} จาก {len(ar)} ตัว', p['POS']), ('Sharpe > 1', (sh > 1).mean() * 100 if len(sh) else 0, f'{int((sh > 1).sum())} จาก {len(sh)} ตัว', p['EMERALD']),
                      ('ผันผวน < 15%/ปี', (av < .15).mean() * 100 if len(av) else 0, f'{int((av < .15).sum())} จาก {len(av)} ตัว', p['AMBER'])])
    with c2:
        with ui.card():
            ui.head('Sharpe สูงสุด 5 อันดับ', 'ผลตอบแทนส่วนเกินต่อความเสี่ยง (ยิ่งสูงยิ่งดี)')
            top5 = sh.sort_values(ascending=False).head(5); mx = max(float(top5.max()), 1e-9) if len(top5) else 1
            ui.hbars([(k, f'{x_:.2f}', max(float(x_), 0) / mx, AS.color(k)) for k, x_ in top5.items()])
    chart(go.Figure(go.Bar(x=v.index, y=v, marker_color=p['BLUE'], customdata=[AS.name(i) for i in v.index], hovertemplate='<b>%{x}</b> · %{customdata}<br>Volatility: %{y:.2f}% p.a.<extra></extra>')), 'Stock Volatility Comparison', 'Asset (ticker)', VOL_UNIT, 'ความผันผวนต่อปี ยิ่งสูงยิ่งหมายถึงราคาแกว่งมาก ใช้ประเมินระดับความเสี่ยงของแต่ละสินทรัพย์', height=420)
    sc = pd.DataFrame({'Ticker': T.index, 'vol': T.annual_vol.values * 100, 'ret': T.annual_return.values * 100})
    f = go.Figure(go.Scatter(x=sc.vol, y=sc.ret, mode='markers+text', text=sc.Ticker, textposition='top center', textfont=dict(size=10), cliponaxis=False, marker=dict(size=14, color=[AS.color(t) for t in sc.Ticker], line=dict(color=p['PANEL'], width=1)),
        customdata=np.c_[[AS.name(t) for t in sc.Ticker], [AS.kind(t) for t in sc.Ticker]], hovertemplate='<b>%{text}</b> · %{customdata[0]}<br>%{customdata[1]}<br>Volatility: %{x:.2f}% p.a.<br>Return: %{y:.2f}% p.a.<extra></extra>'))
    chart(f, 'Risk vs. Return', VOL_UNIT, RET_UNIT, 'แต่ละจุดคือหนึ่งสินทรัพย์: แกน X = ความเสี่ยง, แกน Y = ผลตอบแทน จุดซ้ายบนให้ผลตอบแทนสูงต่อความเสี่ยงที่น้อยกว่า', height=520)
    M = data.monthly().loc[s:e]; C = M.corr(min_periods=24)
    if M.dropna(how='all').shape[0] < 24 or C.isna().all().all(): ui.empty('คำนวณ Correlation ไม่ได้', 'ช่วงที่เลือกมีข้อมูลรายเดือนน้อยกว่า 24 เดือน กรุณาขยายช่วงวันที่', 'triangle-alert')
    else:
        def tog(): st.radio('Correlation labels', ['Show Values', 'Hide Values'], horizontal=True, key='corr_vals', label_visibility='collapsed')
        chart(hm(C, st.session_state.get('corr_vals', 'Show Values') == 'Show Values'), 'Correlation Matrix', 'Asset (ticker)', 'Asset (ticker)', 'สหสัมพันธ์ของผลตอบแทนรายเดือนแต่ละคู่ (-1 ถึง +1) ค่าต่ำหรือติดลบช่วยกระจายความเสี่ยง ไม่ใช่ความสัมพันธ์เชิงเหตุและผล · สลับ Show/Hide Values ได้', height=660, top=tog)
    with ui.card():
        ui.head('Maximum Drawdown', 'การลดลงมากที่สุดจากจุดสูงสุดก่อนหน้า (แถบยาว = ขาดทุนหนัก)')
        d = (T.max_drawdown.dropna() * 100).sort_values(); mx = max(float(d.abs().max()), 1e-9) if len(d) else 1
        ui.hbars([(k, f'{x_:.1f}%', abs(float(x_)) / mx) for k, x_ in d.items()], p['AMBER'], two=True)
    W = (1 + M.fillna(0)).cumprod().where(M.notna()) - 1
    if len(W): lines(W * 100, 'Cumulative Return (monthly, THB)', 'Cumulative return (%)', 'ผลตอบแทนสะสมรายเดือน แต่ละตัวเริ่มนับจากวันที่มีข้อมูล คลิกชื่อในคำอธิบายกราฟเพื่อซ่อน/แสดงเส้น', {t: AS.color(t) for t in W.columns})
    ui.section('Detailed data')
    D = pct(T[['annual_return', 'cumulative', 'annual_vol', 'sharpe', 'max_drawdown', 'var95', 'es95']]); D.insert(0, 'ประเภท', Q.source.reindex(D.index)); D.index.name = 'สินทรัพย์'
    def flt(d):
        a, b = st.columns([2, 1]); t = a.multiselect('กรองตามสินทรัพย์', list(d.index), key='ov_f1', placeholder='ทั้งหมด'); k = b.multiselect('กรองตามประเภท', sorted(d['ประเภท'].unique()), key='ov_f2', placeholder='ทั้งหมด')
        m = pd.Series(True, d.index)
        if t: m &= d.index.isin(t)
        if k: m &= d['ประเภท'].isin(k)
        return d[m]
    table(f'Detailed Stock Data ({s} ถึง {e})', D, 'ค่าย้อนหลัง ไม่ใช่ค่าคาดการณ์ · คลิกหัวคอลัมน์เพื่อเรียงลำดับ', filters=flt)

def single():
    ui.page_head('Stock Analysis', 'วิเคราะห์สินทรัพย์รายตัว: ราคา ผลตอบแทน ความเสี่ยง และค่าคาดการณ์', TAG)
    with ui.card():
        ui.head('เลือกสินทรัพย์', 'คลิกการ์ดเพื่อเลือกสินทรัพย์ที่ต้องการวิเคราะห์ (เลือกได้ครั้งละ 1 ตัว)')
        sel, _ = ui.asset_picker('sa', syms, multi=False, lo=1, default=['NVDA'])
        h = st.selectbox('ระยะคาดการณ์ (เดือน)', [1, 3, 6, 12], 1)
    if not sel: ui.empty('ยังไม่ได้เลือกสินทรัพย์', 'คลิกการ์ดสินทรัพย์ด้านบน', 'chart-no-axes-combined'); return
    s = sel[0]; x = prices[s]; r = x.pct_change().dropna(); c = AS.color(s)
    st.markdown(f'<div class=chips><span class="chip stock-focus" style="--stock-color:{c}">{AS.badge(s,36)}<span>{s}<br><small style="font-weight:400">{AS.name(s)} · {AS.kind(s)}</small></span></span></div>', unsafe_allow_html=True)
    with st.spinner('กำลังคำนวณค่าคาดการณ์'): f = A.forecast(s, h)
    T = stats(lo, hi); t = T.loc[s]
    cards([dict(name='ราคา/NAV ล่าสุด', icon='banknote', value=f'{x.iloc[-1]:,.2f}', unit='บาท', accent='blue'), dict(name='ผลตอบแทนต่อปี', icon='trending-up', value=f'{t.annual_return:.1%}', tone='pos' if t.annual_return > 0 else 'neg', accent='green'),
           dict(name='ความผันผวนต่อปี', icon='activity', value=f'{t.annual_vol:.1%}', accent='amber'), dict(name='Sharpe Ratio', icon='percent', value=f'{t.sharpe:.2f}', accent='gray'),
           dict(name='Maximum Drawdown', icon='trending-down', value=f'{t.max_drawdown:.1%}', tone='neg'),
           dict(name=f'คาดการณ์ {h} เดือน', icon='target', value=f'{f["forecast_return"]:.1%}', tone='pos' if f['forecast_return'] > 0 else 'neg'), dict(name=f'ความเสี่ยง {h} เดือน', icon='waves', value=f'{f["forecast_risk"]:.1%}')], layout='stock-analysis')
    ui.note(f'ข้อมูล {x.index[0].date()} ถึง {x.index[-1].date()} จำนวน {len(x)} รายการ · ค่าคาดการณ์ เป็นเพียงค่าประมาณจากข้อมูลในอดีต ไม่ใช่การรับประกันผลตอบแทนในอนาคต')
    table('ตัวชี้วัดผลตอบแทนและความเสี่ยงย้อนหลัง', pct(T.loc[[s], ['cumulative', 'mean', 'annual_return', 'std', 'annual_vol', 'sharpe', 'max_drawdown', 'var95', 'es95']]).rename_axis('สินทรัพย์'))
    def one(d, title, y, desc, name, ht=None):
        d = d.rename(name) if hasattr(d, 'rename') else d; chart(px.line(d.to_frame(), color_discrete_sequence=[c]), title, 'วันที่', y, desc, area=True, height=ht)
    ui.section('Charts')
    one(x, 'แนวโน้มราคา/NAV (ข้อมูลย้อนหลัง)', 'ราคา/NAV (บาท)', 'แสดงราคาตามเวลา เพื่อดูแนวโน้ม', s, 440)
    c1, c2 = st.columns(2)
    with c1: one(((1 + r).cumprod() - 1) * 100, 'ผลตอบแทนสะสม', 'ผลตอบแทนสะสม (%)', 'ใช้ติดตามผลตอบแทนย้อนหลัง', s)
    with c2: one((x / x.cummax() - 1) * 100, 'Drawdown', 'Drawdown (%)', 'แสดงการลดลงจากจุดสูงสุดก่อนหน้า', s)
    c1, c2 = st.columns(2)
    with c1: one(x.pct_change(252) * 100, 'Rolling Return 1 ปี', 'ผลตอบแทน 1 ปี (%)', 'ใช้ดูผลตอบแทนของการถือครองหนึ่งปีในแต่ละช่วง', s)
    with c2: one(r.rolling(63).std() * np.sqrt(252) * 100, 'Rolling Volatility 63 วัน', 'ความผันผวน (% ต่อปี)', 'ใช้ตรวจสอบการเปลี่ยนแปลงของระดับความเสี่ยง', s)
    if s in data.fx_monthly().columns:
        comparison=data.fx_comparison([s]); usd_r=comparison['usd'][s].dropna(); thb_r=comparison['thb'][s].dropna(); fx_r=comparison['fx'][s].dropna()
        aligned=pd.concat([usd_r.rename('หุ้น USD'),thb_r.rename('หุ้นแปลงเป็น THB'),fx_r.rename('USD/THB')],axis=1).dropna()
        cumulative=(1+aligned).cumprod().sub(1).mul(100)
        ui.section('USD vs THB · FX Impact')
        lines(cumulative,'ผลตอบแทนสะสม: USD เทียบ THB และ FX','ผลตอบแทนสะสม (%)','USD คือผลตอบแทนหุ้นในสกุลเดิม; THB รวมผลหุ้นกับค่าเงิน; FX แสดงการเปลี่ยนแปลงค่า USD/THB')
        impact=A.fx_impact([s])['summary'][s]
        fx_table=pd.DataFrame([{
            'ผลตอบแทนต่อปี USD (%)':impact['usd_annual_return']*100,
            'Volatility ต่อปี USD (%)':impact['usd_annual_vol']*100,
            'ผลตอบแทนต่อปี THB (%)':impact['thb_annual_return']*100,
            'Volatility ต่อปี THB (%)':impact['thb_annual_vol']*100,
            'Volatility FX ต่อปี (%)':impact['fx_annual_vol']*100,
            'ส่วนต่าง Volatility THB−USD (จุดเปอร์เซ็นต์)':impact['volatility_change_thb_minus_usd']*100,
        }],index=[s]); fx_table.index.name='สินทรัพย์'
        table('สรุปผลกระทบสกุลเงินจากข้อมูลรายเดือน',fx_table,'ผลตอบแทน THB เกิดจากการทบต้นร่วมของหุ้น USD และ USD/THB; ส่วนต่าง volatility ไม่ใช่ contribution ที่บวกแยกกันได้')
    g = px.histogram(r * 100, nbins=80); g.update_traces(marker_color=ui.pal()['BLUE'], hovertemplate='ผลตอบแทน %{x}%<br>จำนวน %{y} วัน<extra></extra>')
    chart(g, 'การกระจายผลตอบแทนรายวัน', 'ผลตอบแทนรายวัน (%)', 'จำนวนวัน', 'ใช้ดูความถี่ของผลตอบแทนแต่ละระดับ', height=340)
    m = data.monthly([s])[s].dropna(); d = m.index[-1] + pd.offsets.MonthEnd(h); fc = st.columns(2)
    for cc, (title, hist, val, band, unit) in zip(fc, [(f'ผลตอบแทนราย {h} เดือน: ข้อมูลจริง (ย้อนหลัง) และค่าคาดการณ์', (1 + m).rolling(h).apply(np.prod) - 1, f['forecast_return'], (f['q10'], f['q90']), 'ผลตอบแทน (%)'), (f'ความผันผวนราย {h} เดือน: ข้อมูลจริง (ย้อนหลัง) และค่าคาดการณ์', np.sqrt((m ** 2).rolling(h).mean() * h), f['forecast_risk'], None, 'ความผันผวน (%)')]):
        g = go.Figure([go.Scatter(x=hist.index, y=hist * 100, name='ข้อมูลจริง (ย้อนหลัง)', line=dict(color=c)), go.Scatter(x=[d], y=[val * 100], name='ค่าคาดการณ์ (ไม่รับประกัน)', mode='markers', marker=dict(size=12, symbol='diamond', color=ui.pal()['AMBER']), error_y=None if band is None else dict(type='data', symmetric=False, array=[(band[1] - val) * 100], arrayminus=[(val - band[0]) * 100], color=ui.pal()['AMBER']))])
        with cc: chart(g, title, 'วันที่', unit, 'เทียบค่าจริงกับค่าคาดการณ์ ช่วงแนวตั้ง (ถ้ามี) คือช่วง 80% จากความคลาดเคลื่อนในอดีต — เป็นค่าประมาณ ไม่ใช่การรับประกัน')

def compare():
    ui.page_head('Stock Comparison', 'จัดอันดับและเปรียบเทียบสินทรัพย์ตามช่วงเวลาและเกณฑ์ที่เลือก', TAG)
    with ui.card():
        ui.head('เลือกสินทรัพย์ที่ต้องการเปรียบเทียบ', 'เลือกอย่างน้อย 2 ตัว (ไม่จำกัดสูงสุด) — สินทรัพย์ที่เลือกจะแสดงเป็นชิปด้านบนเสมอ')
        sel, ok = ui.asset_picker('sc', syms, multi=True, lo=2, default=['NVDA', 'MSFT', 'TLT', 'SCB_SET50'])
        rng = date_range('cp')
    if not ok: ui.empty('เลือกสินทรัพย์อย่างน้อย 2 ตัว', 'เพื่อเริ่มเปรียบเทียบ', 'arrow-left-right'); return
    if rng is None: return
    t = stats(*rng); sel = [x for x in sel if x in t.index]
    miss = [x for x in st.session_state['sel_sc'] if x not in t.index]
    if miss: st.warning('ไม่มีข้อมูลเพียงพอในช่วงที่เลือก (ตัดออก): ' + ', '.join(miss))
    if len(sel) < 2: ui.empty('ข้อมูลไม่เพียงพอ', 'สินทรัพย์ที่มีข้อมูลในช่วงนี้น้อยกว่า 2 ตัว', 'inbox'); return
    late = [s for s in sel if prices[s].index[0].date() > rng[0] + pd.Timedelta('7D')]
    if late: st.warning('ข้อมูลไม่ครบตั้งแต่วันเริ่มต้น: ' + ', '.join(late))
    with st.spinner('กำลังคำนวณค่าคาดการณ์'): f = pd.DataFrame([A.forecast(s, 3) for s in sel]).set_index('symbol')
    t = t.loc[sel].join(f[['forecast_return', 'forecast_risk']]); p = ui.pal()
    opts = {'ผลตอบแทนสูงสุด': ('annual_return', False), 'ผลตอบแทนต่ำสุด': ('annual_return', True), 'ความเสี่ยงต่ำสุด': ('annual_vol', True), 'ความเสี่ยงสูงสุด': ('annual_vol', False), 'Sharpe สูงสุด': ('sharpe', False), 'Drawdown น้อยสุด': ('max_drawdown', False), 'Forecast Return สูงสุด': ('forecast_return', False), 'Forecast Risk ต่ำสุด': ('forecast_risk', True)}
    cards([dict(name='Highest Return', icon='trending-up', ticker=t.annual_return.idxmax(), value=f'{t.annual_return.max()*100:+.2f}', unit='% ต่อปี', accent='green'),
           dict(name='Lowest Volatility', icon='waves', ticker=t.annual_vol.idxmin(), value=f'{t.annual_vol.min()*100:.2f}', unit='% ต่อปี', accent='blue'),
           dict(name='Best Sharpe', icon='percent', ticker=t.sharpe.idxmax(), value=f'{t.sharpe.max():.2f}', accent='amber'),
           dict(name='Smallest Drawdown', icon='trending-down', ticker=t.max_drawdown.idxmax(), value=f'{t.max_drawdown.max()*100:.1f}', unit='%', accent='gray')])
    with ui.card():
        ui.head('เกณฑ์การจัดอันดับ', 'เลือกตัวชี้วัดที่ต้องการใช้เรียงลำดับสินทรัพย์')
        o = st.selectbox('จัดลำดับตาม', list(opts))
    k, up = opts[o]; t = t.sort_values(k, ascending=up); t.insert(0, 'อันดับ', range(1, len(t) + 1))
    mul = 1 if k == 'sharpe' else 100
    g = go.Figure(go.Bar(x=t.index, y=t[k] * mul, marker_color=[AS.color(i) for i in t.index], customdata=np.c_[[AS.name(i) for i in t.index], t['อันดับ'], t.annual_return * 100, t.annual_vol * 100],
        hovertemplate='<b>%{x}</b> · %{customdata[0]}<br>อันดับ %{customdata[1]}<br>ผลตอบแทน: %{customdata[2]:.2f}% p.a.<br>ความผันผวน: %{customdata[3]:.2f}% p.a.<br>' + TH[k].split(' (')[0] + ': %{y:.2f}<extra></extra>'))
    chart(g, 'อันดับสินทรัพย์: ' + o, 'สินทรัพย์ (ticker)', TH[k], 'ชี้เมาส์เพื่อดูรายละเอียด ใช้เปรียบเทียบตามเกณฑ์ที่เลือก (สีประจำสินทรัพย์เหมือนกันทุกหน้า)', height=380)
    L = [('Return', 'annual_return', 100, 'ผลตอบแทนต่อปี (% p.a.)'), ('Volatility', 'annual_vol', 100, 'ความผันผวนต่อปี (% p.a.)'), ('Sharpe Ratio', 'sharpe', 1, 'Sharpe (ไม่มีหน่วย)'), ('Maximum Drawdown', 'max_drawdown', 100, 'Max drawdown (%)')]
    for (a, b), cols in zip([(L[0], L[1]), (L[2], L[3])], [st.columns(2)] * 2):
        for (ti, kk, m, yl), cc in zip((a, b), cols):
            with cc: chart(go.Figure(go.Bar(x=t.index, y=t[kk] * m, marker_color=[AS.color(i) for i in t.index], hovertemplate='<b>%{x}</b><br>' + ti + ': %{y:.2f}<extra></extra>')), ti, 'สินทรัพย์ (ticker)', yl, f'เปรียบเทียบ {ti} ในช่วงเวลาเดียวกัน')
    px_ = pd.DataFrame({s: prices[s].loc[rng[0]:rng[1]] for s in sel}); base = px_.apply(lambda c: c / c.dropna().iloc[0] * 100 if c.notna().any() else c)
    lines(base, 'ราคาปรับฐานเป็น 100 ณ วันแรกที่มีข้อมูล', 'ดัชนี (วันแรก = 100)', 'ดูการเติบโตเปรียบเทียบของสินทรัพย์ที่เลือก (สกุลเงินบาท)', {s: AS.color(s) for s in sel})
    T2 = pct(t[['annual_return', 'annual_vol', 'sharpe', 'max_drawdown', 'forecast_return', 'forecast_risk']]); T2.insert(0, 'อันดับ', t['อันดับ']); T2.index.name = 'สินทรัพย์'
    table('ตารางเปรียบเทียบผลตอบแทนและความเสี่ยงตามช่วงเวลาที่เลือก (ค่าคาดการณ์ใช้ข้อมูลล่าสุด ไม่รับประกันผล)', T2)

def evaluate(w, R, h):
    w = w.reindex(R.columns).fillna(0).values; S = P.cov(R); v = np.sqrt(w @ S @ w); er = w @ R.mean().values * 12; r = R @ w; m = P.metrics(r, 12)
    f = sum(a * A.forecast(s, h)['forecast_return'] for a, s in zip(w, R.columns) if a > 0); E = np.cov(R.T, aweights=.94 ** np.arange(len(R))[::-1])
    hr = ((1 + r).rolling(h).apply(np.prod) - 1).dropna(); var = -hr.quantile(.05)
    return {'ผลตอบแทนคาดหวังต่อปี (%)': er * 100, 'ผลตอบแทนย้อนหลังต่อปี (%)': m['annual_return'] * 100, f'ผลตอบแทนคาดการณ์ {h} เดือน (%)': f * 100, 'ความผันผวนย้อนหลังต่อปี (%)': m['annual_vol'] * 100, f'ความผันผวนคาดการณ์ {h} เดือน (%)': np.sqrt(w @ E @ w * h) * 100, 'Sharpe': (er - A.RF) / v, 'ขาดทุนสูงสุดจากจุดสูงสุด (%)': m['max_drawdown'] * 100, f'VaR 95% {h} เดือน (%)': var * 100, f'Expected Shortfall 95% {h} เดือน (%)': -hr[hr <= -var].mean() * 100}, pd.Series(w * (S @ w) / v ** 2 * 100, R.columns), r

def evidence_table(sel):
    rows = [dict(m, model=MODEL[m['model']]) for m in sel['table']] + ([dict(sel['benchmark'], model=MODEL['equal_weight'], score=np.nan)] if sel['benchmark'] else [])
    d = pd.DataFrame(rows).set_index('model'); d.index.name = 'โมเดล'; h = sel['horizon']
    for c in ['annual_return', 'annual_vol', 'max_drawdown', 'es_h']: d[c] = d[c] * 100
    return d[['annual_return', 'annual_vol', 'sharpe', 'max_drawdown', 'es_h', 'turnover', 'sharpe_worst_half', 'score']].rename(columns={'annual_return': 'ผลตอบแทน/ปี (%)', 'annual_vol': 'ความผันผวน/ปี (%)', 'sharpe': 'Sharpe', 'max_drawdown': 'Max Drawdown (%)', 'es_h': f'ES95 ราย {h} เดือน (%)', 'turnover': 'Turnover/รอบ', 'sharpe_worst_half': 'Sharpe ครึ่งที่แย่กว่า', 'score': 'คะแนนรวม'})

ADMIN = os.environ.get('PORT_ADMIN') == '1'
def admin_evidence(S_):
    """เบื้องหลังเท่านั้น: โมเดลที่เลือก ตารางคะแนน และโมเดลที่คำนวณไม่สำเร็จ"""
    if not ADMIN: return
    with st.expander('Admin: หลักฐานการเลือกโมเดล'):
        st.write(f"selected: {S_['selected']} · {S_['reason']}")
        if S_['errors']: st.write(S_['errors'])
        if S_['table']: table('ผลประเมิน walk-forward', evidence_table(S_))

def build():
    ui.page_head('Portfolio Builder', 'ดูระดับความเสี่ยงย้อนหลังของสินทรัพย์แต่ละตัวก่อนเลือก แล้วให้ระบบแนะนำสัดส่วนการลงทุน', TAG)
    T = stats(lo, hi)
    info = {s: f'{A.risk_level(T.loc[s, "annual_vol"])} · σ {T.loc[s, "annual_vol"]:.1%}/ปี · ผลตอบแทน {T.loc[s, "annual_return"]:.1%}/ปี'
            for s in T.index if pd.notna(T.loc[s, 'annual_vol'])}
    with ui.card():
        ui.head('1) เลือกสินทรัพย์ 5–8 ตัว', 'คลิกการ์ดเพื่อเลือก/ยกเลิก · การ์ดแสดงระดับความเสี่ยงและความผันผวนย้อนหลังต่อปีของแต่ละสินทรัพย์')
        sel, ok = ui.asset_picker('pb', syms, multi=True, lo=P.MIN_ASSETS, hi=P.MAX_ASSETS, info=info)
        ui.note('<b>ระดับความเสี่ยงรายสินทรัพย์ (ความผันผวนย้อนหลังต่อปี)</b> · ต่ำ &lt;5% · ปานกลาง 5–&lt;15% · สูง 15–&lt;30% · สูงมาก ≥30%<br>เป็นเกณฑ์ช่วยอธิบาย ไม่ใช่มาตรฐานสากลหรือการรับประกันอนาคต; ใช้ข้อมูลย้อนหลังที่มีของแต่ละสินทรัพย์ ช่วงข้อมูลอาจไม่เท่ากัน')
        selected_risk = []
        for s in sel:
            if s in T.index and pd.notna(T.loc[s, 'annual_vol']):
                selected_risk.append({
                    'สินทรัพย์': s,
                    'ระดับความเสี่ยง': A.risk_level(T.loc[s, 'annual_vol']),
                    'ความผันผวนย้อนหลังต่อปี (%)': T.loc[s, 'annual_vol'] * 100,
                    'ข้อมูลตั้งแต่': Q.loc[s, 'start'],
                    'ถึง': Q.loc[s, 'end'],
                })
        if selected_risk:
            table('ความเสี่ยงรายสินทรัพย์ก่อนจัดพอร์ต', pd.DataFrame(selected_risk).set_index('สินทรัพย์'),
                  'ความผันผวนสูงหมายถึงผลตอบแทนแกว่งมากในอดีต ไม่ใช่สัดส่วนความเสี่ยงของพอร์ต')
    c1, c2 = st.columns([2, 3])
    with c1:
        with ui.card():
            ui.head('2) ตั้งค่าการลงทุน', 'ระบุระยะเวลา และจำนวนเงินลงทุน (ถ้าต้องการ)')
            h = st.selectbox('ระยะเวลาลงทุน (เดือน)', list(P.HORIZONS), 1); amt = st.number_input('จำนวนเงินลงทุน (บาท, ไม่บังคับ — ถ้าเว้นว่างจะแสดงเป็น % เท่านั้น)', min_value=1.0, value=None)
            go_ = st.button('Analyze / วิเคราะห์พอร์ต', type='primary', disabled=not ok, width='stretch')
    with c2:
        if ok:
            R0 = data.monthly(sel).dropna()
            if len(R0) >= 2: chart(hm(R0.corr(), True), 'Correlation ของกลุ่มที่เลือก', 'สินทรัพย์', 'สินทรัพย์', 'ใช้พิจารณาการเคลื่อนไหวร่วมกันของสินทรัพย์ ไม่ใช่เหตุและผล', height=420)
            else: ui.empty('ข้อมูลร่วมไม่เพียงพอ', 'สินทรัพย์ที่เลือกมีช่วงข้อมูลร่วมกันสั้นเกินไป', 'triangle-alert')
        else: ui.empty('ยังเลือกสินทรัพย์ไม่ครบเงื่อนไข', f'เลือก {P.MIN_ASSETS}–{P.MAX_ASSETS} ตัวด้านบน เพื่อดู Correlation และกดวิเคราะห์พอร์ต', 'briefcase-business')
    if go_:
        try:
            with st.spinner('กำลังคำนวณพอร์ต (ครั้งแรกอาจใช้เวลาสักครู่)'): x = P.analyze(sel, h, amt)   # ตรวจ 5-8 ซ้ำฝั่ง backend
            res = dict(sel=list(sel), h=h, amt=amt, selection=x['selection'], model=x['model'], w=None)
            if x['optimization']: res['w'] = pd.Series(x['optimization']['results'][x['model']]['weights'])
            st.session_state.res = res
        except (ValueError, RuntimeError) as e: ui.msg('err', f'วิเคราะห์ไม่ได้: {e}'); st.session_state.pop('res', None)
    if 'res' not in st.session_state: return
    res = st.session_state.res; sel0, h, amt, S_ = res['sel'], res['h'], res['amt'], res['selection']
    if sel0 != sel or h != st.session_state.res['h']: ui.note('ผลด้านล่างเป็นของการวิเคราะห์ครั้งล่าสุด หากเปลี่ยนสินทรัพย์หรือระยะเวลาแล้วให้กด Analyze ใหม่')
    ui.section('Result'); ui.chips(sel0)
    if res['w'] is None:
        ui.msg('warn', '<b>ยังแนะนำสัดส่วนไม่ได้</b> — ข้อมูลย้อนหลังของสินทรัพย์ชุดนี้ยังไม่พอสนับสนุนคำแนะนำ ลองเปลี่ยนสินทรัพย์ (เช่น เลือกตัวที่มีประวัติยาวกว่า) หรือระยะเวลาลงทุน')
        admin_evidence(S_); return
    w = res['w']; R = P.common(sel0); w = w.reindex(R.columns).fillna(0)
    expected_return = float(w.values @ R.mean().values * 12) * 100
    historical_return = P.metrics(R @ w.values, 12)['annual_return'] * 100
    f = sum(a * A.forecast(s, h)['forecast_return'] for a, s in zip(w.values, R.columns))
    cards([dict(name='ผลตอบแทนคาดหวังต่อปี', icon='trending-up', value=f'{expected_return:.2f}%', tone='pos' if expected_return > 0 else 'neg', accent='blue'),
           dict(name='ผลตอบแทนย้อนหลังต่อปี', icon='trending-up', value=f'{historical_return:.2f}%', tone='pos' if historical_return > 0 else 'neg', accent='green'),
           dict(name=f'ผลตอบแทนคาดการณ์ {h} เดือน', icon='target', value=f'{f:.2%}', tone='pos' if f > 0 else 'neg', accent='amber')])
    ui.note(f'ข้อมูลร่วม {R.index[0].date()} ถึง {R.index[-1].date()} · ค่าเป็นประมาณการจากข้อมูลในอดีต ไม่รับประกันผลในอนาคต')
    t = pd.DataFrame({'สัดส่วนการลงทุน (%)': w * 100}); t.index.name = 'สินทรัพย์'
    if amt:
        t['เงินลงทุน (บาท)'] = w * amt; cards([dict(name='เงินลงทุนรวม', icon='banknote', value=f'{amt:,.0f}', unit='บาท'), dict(name='กำไรคาดการณ์', icon='trending-up', value=f'{amt*f:,.0f}', unit='บาท', tone='pos' if f > 0 else 'neg'), dict(name='มูลค่าคาดการณ์', icon='target', value=f'{amt*(1+f):,.0f}', unit='บาท')])
    if (w < 5e-5).any(): ui.note('สินทรัพย์ที่ได้ 0% (' + ', '.join(w[w < 5e-5].index) + ') หมายถึงเมื่อเทียบกับตัวอื่นที่เลือก การเพิ่มสินทรัพย์นี้ไม่ช่วยให้พอร์ตที่แนะนำดีขึ้น')
    c1, c2 = st.columns([3, 2])
    with c1: table('ตารางสัดส่วนการลงทุน', t)
    with c2: chart(ui.pie(w), 'Portfolio Allocation', '', '', 'สัดส่วนการลงทุนแต่ละสินทรัพย์ (สีประจำสินทรัพย์เหมือนหน้า Portfolio Comparison)', height=420)
    admin_evidence(S_)
    ui.expl([f'<b>การจัดสรร:</b> ระบบแนะนำสัดส่วนลงทุนตามสินทรัพย์ที่เลือก',
             f'<b>ผลตอบแทนคาดการณ์:</b> {f:.2%} ใน {h} เดือน (เป็นประมาณการ ไม่ใช่คำสัญญา)', '<b>ไม่รวม</b>ค่าธรรมเนียมซื้อขาย ค่าธรรมเนียมกองทุน และภาษี · ผลตอบแทนเป็นบาทโดยแปลงสินทรัพย์ USD ด้วยอัตราแลกเปลี่ยนย้อนหลังวันเดียวกัน'])

def versus():
    ui.page_head('Portfolio Comparison', 'เปรียบเทียบพอร์ตเดิมของคุณกับพอร์ตที่ระบบแนะนำ', TAG)
    res = st.session_state.get('res'); ss = st.session_state
    if not res or res.get('w') is None:
        ui.empty('ยังไม่มีพอร์ตใหม่ให้เปรียบเทียบ', 'กรุณาวิเคราะห์พอร์ตในหน้า Portfolio Builder ก่อน ', 'briefcase-business'); return
    sel0, w, h, amt, model = res['sel'], res['w'], res['h'], res['amt'], res['model']
    with ui.card():
        ui.head('พอร์ตใหม่ (Optimized) — โหลดอัตโนมัติจาก Portfolio Builder', f'ระยะเวลาลงทุน {h} เดือน'); ui.chips([s for s in AS.ORDER if w.get(s, 0) > 1e-6], w)
    with ui.card():
        ui.head('พอร์ตเดิมของคุณ (Existing)', 'เลือกสินทรัพย์ แล้วกรอกสัดส่วน (%) รวมต้องเท่ากับ 100% (คลาดเคลื่อนได้ไม่เกิน ±0.01) และไม่ติดลบ (long-only)')
        cur, _ = ui.asset_picker('old', syms, multi=True, lo=1)
        ss.setdefault('old_w', {})
        def eq():
            n = len(cur)
            for i, s in enumerate(cur): ss[f'w_{s}'] = round(100 / n, 2) if i < n - 1 else round(100 - round(100 / n, 2) * (n - 1), 2)
        if cur: st.button('กระจายน้ำหนักเท่ากัน', on_click=eq, key='eqw')
        cols = st.columns(min(4, max(1, len(cur)))) if cur else []
        for i, s in enumerate(cur):
            with cols[i % len(cols)]:
                st.markdown(f'<div class=hd style="display:flex;align-items:center;gap:8px">{AS.badge(s,24)}{s}</div>', unsafe_allow_html=True)
                kw = {} if f'w_{s}' in ss else {'value': float(ss.old_w.get(s, 0.0))}
                ss.old_w[s] = st.number_input(f'สัดส่วน {s} (%)', min_value=0.0, max_value=100.0, step=1.0, format='%.2f', key=f'w_{s}', label_visibility='collapsed', **kw)
        d = pd.Series({s: ss.old_w[s] for s in cur}, dtype=float); tot = float(d.sum()) if len(d) else 0.0
        okw = len(d) > 0 and abs(tot - 100) <= .01
        (ui.msg('ok', f'น้ำหนักรวม {tot:.2f}% ถูกต้อง') if okw else ui.msg('err' if len(d) else 'warn', f'น้ำหนักรวม {tot:.2f}% — ต้องเท่ากับ 100% (ขาดอีก {100-tot:+.2f}%)' if len(d) else 'กรุณาเลือกสินทรัพย์ของพอร์ตเดิมอย่างน้อย 1 ตัว'))
    if not okw: return
    old = d[d > 0] / 100
    if old.empty: ui.msg('err', 'พอร์ตเดิมไม่มีสินทรัพย์ที่มีน้ำหนักมากกว่า 0'); return
    R = data.monthly(list(dict.fromkeys([*old.index, *sel0]))).dropna()
    if len(R) < 36: ui.msg('err', f'ข้อมูลร่วมของสินทรัพย์ในสองพอร์ตมีเพียง {len(R)} เดือน (ต้องการ 36 เดือน) จึงเปรียบเทียบด้วยช่วงเวลาเดียวกันไม่ได้'); return
    ui.section('Portfolio Allocation')
    c1, c2 = st.columns(2)
    with c1:
        with ui.card(): ui.head('Existing Portfolio Allocation', 'สัดส่วนพอร์ตเดิมของคุณ'); st.plotly_chart(ui.pie(old), width='stretch', theme=None, config=ui.CFG, key='pie_old')
    with c2:
        with ui.card(): ui.head('Optimized Portfolio Allocation', 'สัดส่วนพอร์ตใหม่'); st.plotly_chart(ui.pie(w), width='stretch', theme=None, config=ui.CFG, key='pie_new')
    ui.note('สินทรัพย์เดียวกันใช้สีเดียวกันในทั้งสองกราฟ · สินทรัพย์ที่อยู่ในพอร์ตเดียวจะปรากฏเฉพาะกราฟนั้น · น้ำหนักถูกปรับให้รวม 100% เพื่อการแสดงผลเท่านั้น ไม่กระทบค่าที่คำนวณ')
    try: a, ra, _ = evaluate(old, R, h); b, rb, _ = evaluate(w, R, h)
    except (ValueError, RuntimeError) as e: ui.msg('err', f'คำนวณเปรียบเทียบไม่ได้: {e}'); return
    t = pd.DataFrame({'พอร์ตเดิม': a, 'พอร์ตใหม่': b}); t['ผลต่าง'] = t['พอร์ตใหม่'] - t['พอร์ตเดิม']
    low = [i for i in t.index if i.startswith(('ความผันผวน', 'VaR', 'Expected'))]
    t['การเปลี่ยนแปลง'] = ['เท่าเดิม' if abs(v) < .005 else 'ดีขึ้น' if (v < 0) == (i in low) else 'แย่ลง' for i, v in t['ผลต่าง'].items()]
    T_ = t.copy(); T_.index.name = 'ตัวชี้วัด'
    table(f'ตารางเปรียบเทียบพอร์ต (ช่วง {R.index[0].date()} ถึง {R.index[-1].date()} · สกุลเงินบาท · นิยามเดียวกันทั้งสองพอร์ต)', T_)
    better = [i for i, v in t['การเปลี่ยนแปลง'].items() if v == 'ดีขึ้น']; worse = [i for i, v in t['การเปลี่ยนแปลง'].items() if v == 'แย่ลง']
    vk = 'ความผันผวนย้อนหลังต่อปี (%)'; dv = t.loc[vk, 'ผลต่าง']; dw = (w.reindex(old.index.union(w.index)).fillna(0) - old.reindex(old.index.union(w.index)).fillna(0) * 1).abs()
    chg = (w.reindex(dw.index).fillna(0) * 100 - old.reindex(dw.index).fillna(0) * 100).sort_values(key=abs, ascending=False).head(3)
    ui.expl([f'<b>ดีขึ้น:</b> ' + (', '.join(better) if better else 'ไม่มีตัวชี้วัดที่ดีขึ้น'), f'<b>แย่ลง:</b> ' + (', '.join(worse) if worse else 'ไม่มีตัวชี้วัดที่แย่ลง'),
             f'<b>ความเสี่ยง:</b> ความผันผวนย้อนหลัง{"ลดลง" if dv < -.005 else "เพิ่มขึ้น" if dv > .005 else "ใกล้เคียงเดิม"} ({dv:+.2f} จุดเปอร์เซ็นต์ต่อปี)',
             '<b>การเปลี่ยนแปลงน้ำหนัก (มากสุด 3 อันดับ):</b> ' + ', '.join(f'{s} {v:+.1f} จุด' for s, v in chg.items()),
             '<b>Trade-off:</b> พอร์ตใหม่ไม่จำเป็นต้องดีกว่าในทุกด้าน — ตัวชี้วัดที่ "แย่ลง" ข้างต้นคือสิ่งที่ต้องแลกเพื่อได้ตัวชี้วัดที่ดีขึ้น · ผลเป็นการประเมินย้อนหลัง/ประมาณการ ไม่รับประกันอนาคต'])
    if amt: cards([dict(name='ผลต่างกำไรคาดการณ์ (พอร์ตใหม่ − เดิม)', icon='banknote', value=f'{amt*t.loc[f"ผลตอบแทนคาดการณ์ {h} เดือน (%)","ผลต่าง"]/100:,.0f}', unit='บาท')])
    p = ui.pal(); cm = [p['GRAY'], p['EMERALD']]
    for title, keys in [('Return Comparison', [i for i in t.index if i.startswith('ผลตอบแทน')]), ('Risk Comparison', low + ['ขาดทุนสูงสุดจากจุดสูงสุด (%)'])]:
        chart(px.bar(t.loc[keys, ['พอร์ตเดิม', 'พอร์ตใหม่']], barmode='group', color_discrete_sequence=cm), title, 'ตัวชี้วัด', 'ค่า (%)', 'เปรียบเทียบสองพอร์ตด้วยตัวชี้วัดเดียวกัน', height=420)
    q = pd.DataFrame({'x': t.loc[vk, ['พอร์ตเดิม', 'พอร์ตใหม่']], 'y': t.loc['ผลตอบแทนคาดหวังต่อปี (%)', ['พอร์ตเดิม', 'พอร์ตใหม่']]}).astype(float)
    c1, c2 = st.columns(2)
    with c1: chart(go.Figure(go.Scatter(x=q.x, y=q.y, mode='markers+text', text=q.index, textposition='top center', cliponaxis=False, marker=dict(size=14, color=cm), hovertemplate='<b>%{text}</b><br>Volatility: %{x:.2f}%<br>Expected return: %{y:.2f}%<extra></extra>')), 'Risk-Return', 'ความผันผวน (%)', 'ผลตอบแทนคาดหวัง (%)', 'ใช้พิจารณา trade-off ระหว่างผลตอบแทนกับความเสี่ยง', height=400)
    z0 = pd.DataFrame({'พอร์ตเดิม': old * 100, 'พอร์ตใหม่': w * 100}).fillna(0)
    with c2: chart(px.bar(z0[z0.abs().sum(axis=1) > 0], barmode='group', color_discrete_sequence=cm), 'การจัดสรร (น้ำหนัก %)', 'สินทรัพย์', 'สัดส่วน (%)', 'เปรียบเทียบการกระจายการลงทุน', height=400)
    z = pd.DataFrame({'พอร์ตเดิม': ra, 'พอร์ตใหม่': rb}).fillna(0); chart(px.bar(z[z.abs().sum(axis=1) > 0], barmode='group', color_discrete_sequence=cm), 'Risk Contribution (%)', 'สินทรัพย์', 'สัดส่วน (%)', 'เปรียบเทียบการกระจายความเสี่ยงของสองพอร์ต')

pages = {'Overview': overview, 'Stock Analysis': single, 'Stock Comparison': compare, 'Portfolio Builder': build, 'Portfolio Comparison': versus}
page = ui.top_nav()
try: pages[page]()
except ValueError as e: st.error(f'คำนวณไม่ได้: {e} กรุณาเปลี่ยนสินทรัพย์หรือช่วงเวลา')
except Exception: logging.exception('page error'); st.error('ไม่สามารถคำนวณได้ กรุณาลองใหม่หรือเปลี่ยนตัวเลือก')
ui.note('ผลการคำนวณยังไม่รวมค่าธรรมเนียมการซื้อขาย ค่าธรรมเนียมกองทุน ภาษี และค่าใช้จ่ายอื่น ๆ ที่เกี่ยวข้อง · Rf 2% ต่อปี · FX: USD/THB จาก Federal Reserve H.10 ผ่าน github.com/datasets/exchange-rates (ถึง ' + str(data.fx().index[-1].date()) + ') · กองทุนไทยถือเป็น THB · ใช้คอลัมน์ราคาปิด/NAV ในไฟล์ข้อมูล ไม่สามารถยืนยันได้ว่าปรับเงินปันผลแล้วหรือไม่ · ผลคาดการณ์เป็นประมาณการ ไม่ใช่การรับประกัน')
