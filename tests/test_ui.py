"""ทดสอบ UI workflow ด้วย Streamlit AppTest (คลิกการ์ดสินทรัพย์จริง ไม่ใช่เรียกฟังก์ชันตรง)"""
from pathlib import Path
import numpy as np, pytest
from streamlit.testing.v1 import AppTest
from src import ui, assets as AS, portfolio as P
APP = str(Path(__file__).resolve().parents[1] / 'app.py')
def navigate(at, page):
    index = next(i for i, (name, _) in enumerate(ui.NAV) if name == page)
    at.button(key=f'nav_btn_{index}').click().run()
    return at

def boot(page, theme='dark'):
    at = AppTest.from_file(APP, default_timeout=300); at.session_state['theme'] = theme; at.run()
    return navigate(at, page)
def click(at, key, sym): at.button(key=f'b_{key}_{sym}').click().run()
def analyze(at): return next(b for b in at.button if 'Analyze' in b.label)
def test_asset_cards_all_19_on_every_asset_page():
    for pg, k in [('Stock Analysis', 'sa'), ('Stock Comparison', 'sc'), ('Portfolio Builder', 'pb')]:
        at = boot(pg); assert not at.exception; assert len([b for b in at.button if b.key and b.key.startswith(f'b_{k}_')]) == 19
def test_builder_5_to_8_rule_ui():
    at = boot('Portfolio Builder'); assert analyze(at).disabled
    for i, s in enumerate(['MSFT', 'JNJ', 'TLT', 'SCB_SET50', 'KT_GOLD', 'AAPL', 'NVDA', 'SHV'], 1):
        click(at, 'pb', s); assert analyze(at).disabled == (i < 5), i
    assert at.session_state['sel_pb'] and len(at.session_state['sel_pb']) == 8
    click(at, 'pb', 'AMZN'); assert len(at.session_state['sel_pb']) == 8 and 'AMZN' not in at.session_state['sel_pb'] and 'สูงสุด 8' in at.session_state['msg_pb']
    click(at, 'pb', 'SHV'); assert len(at.session_state['sel_pb']) == 7 and not analyze(at).disabled
def test_full_workflow_and_pies():
    at = boot('Portfolio Builder')
    for s in ['MSFT', 'JNJ', 'TLT', 'SCB_SET50', 'KT_GOLD']: click(at, 'pb', s)
    before = '\n'.join(x.value for x in at.markdown)
    assert 'ความเสี่ยงรายสินทรัพย์ก่อนจัดพอร์ต' in before
    assert 'ต่ำ &lt;5%' in before and 'สูงมาก' in before
    analyze(at).click().run(); assert not at.exception and not at.error
    res = at.session_state['res']; w = res['w']; assert res['model'] in P.CANDIDATES; assert np.isclose(w.sum(), 1) and (w >= 0).all()
    after = '\n'.join(x.value for x in at.markdown)
    assert 'Risk Contribution' not in after
    assert 'ความผันผวนคาดการณ์' not in after and 'VaR 95%' not in after
    assert 'ความเสี่ยงรายสินทรัพย์ก่อนจัดพอร์ต' in after
    assert len(at.get('plotly_chart')) == 2
    navigate(at, 'Portfolio Comparison'); assert not at.exception
    for s in ['MSFT', 'AAPL', 'TLT']: click(at, 'old', s)
    at.button(key='eqw').click().run(); tot = sum(at.number_input(key=f'w_{s}').value for s in ['MSFT', 'AAPL', 'TLT']); assert abs(tot - 100) <= .01
    assert not at.exception and not at.error
    import json
    pies = [d for c in at.get('plotly_chart') for d in json.loads(c.proto.spec)['data'] if d.get('type') == 'pie']; assert len(pies) == 2
    for p_ in pies: assert abs(sum(p_['values']) - 100) < 1e-6 and len(p_['labels']) == len(p_['marker']['colors'])
    c0, c1 = (dict(zip(p_['labels'], p_['marker']['colors'])) for p_ in pies)
    assert set(c0) == {'MSFT', 'AAPL', 'TLT'} and set(c1) == set(w[w > 1e-6].index)
    for s in set(c0) & set(c1): assert c0[s] == c1[s] == AS.color(s)
    # ใส่น้ำหนักผิด → ต้องไม่แสดงผลเปรียบเทียบ
    at.number_input(key='w_MSFT').set_value(50.0).run(); assert any('ต้องเท่ากับ 100%' in m.value for m in at.markdown)
def test_pie_colors_consistent():
    import pandas as pd
    a = ui.pie(pd.Series({'NVDA': .5, 'TLT': .3, 'AAPL': .2})); b = ui.pie(pd.Series({'AAPL': .1, 'NVDA': .2, 'KT_GOLD': .7}))
    ca = dict(zip(a.data[0].labels, a.data[0].marker.colors)); cb = dict(zip(b.data[0].labels, b.data[0].marker.colors))
    assert ca['NVDA'] == cb['NVDA'] == AS.color('NVDA') and ca['AAPL'] == cb['AAPL']
    assert len(set(AS.PALETTE)) == 19 == len(AS.ORDER)
def test_theme_toggle_and_templates():
    at = boot('Overview', 'dark'); assert at.session_state['theme'] == 'dark'
    at.toggle(key='theme_tg').set_value(True).run(); assert at.session_state['theme'] == 'light' and not at.exception
    assert ui.pio.templates['port_light'].layout.font.color != ui.pio.templates['port_dark'].layout.font.color
def _heatmaps(at):
    import json
    out = []
    for c in at.get('plotly_chart'):
        spec = json.loads(c.proto.spec); out += [d for d in spec['data'] if d.get('type') == 'heatmap']
    return out
def test_overview_single_correlation_chart():
    at = boot('Overview'); h = _heatmaps(at); assert len(h) == 1 and h[0]['texttemplate'] and h[0]['zmin'] == -1 and h[0]['zmax'] == 1
    z0, x0, cs0 = h[0]['z'], h[0]['x'], h[0]['colorscale']
    at.radio(key='corr_vals').set_value('Hide Values').run(); assert not at.exception
    h = _heatmaps(at); assert len(h) == 1 and not h[0].get('texttemplate') and h[0]['z'] == z0 and h[0]['x'] == x0 and h[0]['colorscale'] == cs0
    at.radio(key='corr_vals').set_value('Show Values').run(); assert len(_heatmaps(at)) == 1 and _heatmaps(at)[0]['texttemplate']
def test_logo_fallback_never_breaks():
    for s in AS.ORDER:
        h = AS.badge(s); assert s[:3] in h or '<img' in h
    assert AS.has_logo('NVDA') and AS.has_logo('MSFT') and AS.has_logo('AMZN') and not AS.has_logo('TLT') and '<img' not in AS.badge('TLT')
