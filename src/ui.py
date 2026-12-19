"""UI layer only: ธีม Dark/Light, CSS, ไอคอน Lucide, การ์ดเลือกสินทรัพย์, ตาราง, helper ของ Plotly
ไม่มีการคำนวณทางการเงินในไฟล์นี้ — ตัวเลขทั้งหมดมาจาก src.data / src.analysis / src.portfolio"""
import json, html, pathlib, numpy as np, streamlit as st, plotly.graph_objects as go, plotly.io as pio
from urllib.parse import quote
from . import assets as AS

PAL = {
 'dark': dict(BG='#0A1327', PANEL='#111E3B', PANEL2='#182849', SIDE1='#12358B', SIDE2='#0A1A44', BORDER='#22345A', TEXT='#EAF1FC', MUTED='#93A4C0', EMERALD='#4F8CFF', POS='#4ADE80', NEG='#F5B82E', BLUE='#60A5FA', GRAY='#94A3B8', AMBER='#F5B82E', ONACC='#071326', GRID='rgba(147,164,192,.16)'),
 'light': dict(BG='#E9EFFB', PANEL='#FFFFFF', PANEL2='#F2F5FB', SIDE1='#1D4ED8', SIDE2='#1E3A8A', BORDER='#E0E7F3', TEXT='#14233B', MUTED='#6B7C96', EMERALD='#2563EB', POS='#16A34A', NEG='#D99A16', BLUE='#3B82F6', GRAY='#8A97AB', AMBER='#F5B82E', ONACC='#FFFFFF', GRID='rgba(107,124,150,.18)')}
FONT = "Inter,'IBM Plex Sans Thai',system-ui,sans-serif"
COL = ['#2563EB', '#16A34A', '#F5B82E', '#8A97AB', '#60A5FA', '#4ADE80', '#CA8A04', '#475569', '#1E3A8A', '#86EFAC']
CFG = {
    'displaylogo': False,
    'responsive': True,
    'scrollZoom': True,
    'displayModeBar': True,
    'modeBarButtonsToRemove': ['zoom2d', 'select2d', 'lasso2d', 'pan2d', 'autoScale2d'],
    'modeBarButtonsToAdd': ['zoomIn2d', 'zoomOut2d', 'resetScale2d'],
    'doubleClick': 'reset+autosize',
}
ICONS = json.loads((pathlib.Path(__file__).parent / 'icons.json').read_text())
ICONS.update({'chev-l': '<path d="m13 6-6 6 6 6"/><path d="m19 6-6 6 6 6"/>', 'chev-r': '<path d="m11 6 6 6-6 6"/><path d="m5 6 6 6-6 6"/>'}); ICONS.update({k: v for k, v in {'layout-dashboard': '<rect x="3" y="3" width="8" height="10" rx="2.6" fill="currentColor" fill-opacity=".22"/><rect x="13" y="3" width="8" height="6" rx="2.6"/><rect x="13" y="11" width="8" height="10" rx="2.6" fill="currentColor" fill-opacity=".22"/><rect x="3" y="15" width="8" height="6" rx="2.6"/>', 'chart-no-axes-combined': '<rect x="3.5" y="12" width="4.6" height="8.5" rx="2.2" fill="currentColor" fill-opacity=".22"/><rect x="9.7" y="7" width="4.6" height="13.5" rx="2.2"/><rect x="15.9" y="3.5" width="4.6" height="17" rx="2.2" fill="currentColor" fill-opacity=".22"/>', 'arrow-left-right': '<path d="M4 8h13"/><path d="M14 4.5 17.5 8 14 11.5"/><path d="M20 16H7"/><path d="m10 12.5-3.5 3.5 3.5 3.5"/>', 'briefcase-business': '<rect x="3" y="7.5" width="18" height="13" rx="4.2" fill="currentColor" fill-opacity=".22"/><path d="M8.5 7.5V6A2.5 2.5 0 0 1 11 3.5h2A2.5 2.5 0 0 1 15.5 6v1.5"/><path d="M3.3 13h17.4"/><circle cx="12" cy="13" r="1.4" fill="currentColor"/>', 'scale': '<path d="M12 4v16"/><path d="M7.5 20h9"/><path d="M5 7.5h14"/><path d="M5 7.5 2.8 13.5a3 3 0 0 0 4.4 0z" fill="currentColor" fill-opacity=".22"/><path d="M19 7.5l-2.2 6a3 3 0 0 0 4.4 0z" fill="currentColor" fill-opacity=".22"/>', 'coin': '<circle cx="12" cy="12" r="9" fill="currentColor" fill-opacity=".22"/><path d="m12 7.2 1.5 3 3.3.5-2.4 2.3.6 3.3-3-1.6-3 1.6.6-3.3-2.4-2.3 3.3-.5z" fill="currentColor"/>', 'trending-up': '<path d="M3.5 17 9.5 11l4 4 7-8"/><path d="M15 7h5.5v5.5"/>', 'trending-down': '<path d="M3.5 7 9.5 13l4-4 7 8"/><path d="M15 17h5.5v-5.5"/>', 'activity': '<path d="M3 12h4l2.5-6.5 4 13 2.5-6.5H21"/>', 'waves': '<path d="M3 9c2-2.2 4-2.2 6 0s4 2.2 6 0 4 2.2 6 0"/><path d="M3 15c2-2.2 4-2.2 6 0s4 2.2 6 0 4 2.2 6 0"/>', 'banknote': '<ellipse cx="12" cy="6.5" rx="8" ry="3.5" fill="currentColor" fill-opacity=".22"/><path d="M4 6.5v5c0 1.9 3.6 3.5 8 3.5s8-1.6 8-3.5v-5"/><path d="M4 11.5v5c0 1.9 3.6 3.5 8 3.5s8-1.6 8-3.5v-5"/>', 'percent': '<circle cx="7.5" cy="7.5" r="2.7" fill="currentColor" fill-opacity=".22"/><circle cx="16.5" cy="16.5" r="2.7" fill="currentColor" fill-opacity=".22"/><path d="M19 5 5 19"/>', 'target': '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5" fill="currentColor" fill-opacity=".22"/><circle cx="12" cy="12" r="1.2" fill="currentColor"/>', 'calendar-range': '<rect x="3.5" y="5" width="17" height="15.5" rx="4.2" fill="currentColor" fill-opacity=".22"/><path d="M8 3v4M16 3v4M3.5 10.5h17"/>', 'zoom-in': '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>', 'zoom-out': '<circle cx="12" cy="12" r="9"/><path d="M8 12h8"/>', 'zoom-reset': '<path d="M3.5 11 12 4l8.5 7"/><path d="M5.5 10v8.5a1.5 1.5 0 0 0 1.5 1.5h10a1.5 1.5 0 0 0 1.5-1.5V10"/>', 'image-down': '<rect x="3.5" y="4.5" width="17" height="14" rx="3"/><circle cx="9" cy="9" r="1.5"/><path d="m5 16 4-4 3 3 2-2 2 2"/><path d="M12 9v9m-3-3 3 3 3-3"/>', 'maximize': '<path d="M8 3H5a2 2 0 0 0-2 2v3m13-5h3a2 2 0 0 1 2 2v3M3 16v3a2 2 0 0 0 2 2h3m8 0h3a2 2 0 0 0 2-2v-3"/>', 'minimize': '<path d="M8 3v5H3m13-5v5h5M3 16h5v5m13-5h-5v5"/>'}.items()})
NAV = [('Overview', 'layout-dashboard'), ('Stock Analysis', 'chart-no-axes-combined'), ('Stock Comparison', 'arrow-left-right'),
       ('Portfolio Builder', 'briefcase-business'), ('Portfolio Comparison', 'scale')]

ICONS.update({
    'folder-save': '<path d="M3.5 7.5A2.5 2.5 0 0 1 6 5h4l2 2h6a2.5 2.5 0 0 1 2.5 2.5v8A2.5 2.5 0 0 1 18 20H6a2.5 2.5 0 0 1-2.5-2.5z"/><path d="M12 10.5v6m-2.5-2.5L12 16.5l2.5-2.5"/>',
    'zoom-plus': '<circle cx="10.8" cy="10.8" r="7.3"/><path d="M16.2 16.2 21 21M10.8 7.8v6m-3-3h6"/>',
    'zoom-minus': '<circle cx="10.8" cy="10.8" r="7.3"/><path d="M16.2 16.2 21 21m-13.2-10h6"/>',
    'center-lines': '<path d="M4 6h16M7 12h10M4 18h16"/>',
    'status-info': '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/>',
    'status-success': '<circle cx="12" cy="12" r="9"/><path d="m8 12 2.5 2.5L16.5 9"/>',
    'status-warning': '<path d="m10.3 4.8-8 13.5A1.8 1.8 0 0 0 3.8 21h16.4a1.8 1.8 0 0 0 1.5-2.7l-8-13.5a2 2 0 0 0-3.4 0Z"/><path d="M12 9v5m0 3h.01"/>',
    'status-error': '<circle cx="12" cy="12" r="9"/><path d="m9 9 6 6m0-6-6 6"/>',
})

def theme(): return st.session_state.get('theme', 'light') if st.session_state.get('theme') in PAL else 'light'
def pal(): return PAL[theme()]
def diverging(): p = pal(); return [[0, p['NEG']], [.5, p['PANEL2']], [1, p['BLUE']]]

def svg(name, size=18, sw=2):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')
def _mask(name):
    shape = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>'
    return f'url("data:image/svg+xml;utf8,{quote(shape, safe="")}")'

def _icon_image(name, color='#438BC4'):
    shape = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>'
    return f'url("data:image/svg+xml;utf8,{quote(shape, safe="")}")'

# ---------- plotly: template แยกตามธีม (เปลี่ยนธีมแล้วข้อความ เส้นกริด tooltip เปลี่ยนตามทันที ไม่ต้อง reload) ----------
def _tpl(p):
    ax = dict(gridcolor=p['GRID'], griddash='dot', zerolinecolor=p['GRID'], showline=False, tickfont=dict(color=p['MUTED'], size=11), title=dict(font=dict(color=p['MUTED'], size=12), standoff=10), automargin=True)
    return go.layout.Template(layout=dict(font=dict(family=FONT, color=p['TEXT'], size=12), paper_bgcolor=p['PANEL'], plot_bgcolor=p['PANEL'], colorway=COL,
        xaxis=ax, yaxis=ax, margin=dict(l=8, r=8, t=12, b=8), hovermode='closest', bargap=.35,
        hoverlabel=dict(bgcolor=p['PANEL2'], bordercolor=p['BORDER'], font=dict(family=FONT, color=p['TEXT'], size=12)),
        legend=dict(bgcolor='rgba(0,0,0,0)', font=dict(color=p['TEXT'], size=11), title=dict(text='')),
        coloraxis=dict(colorbar=dict(outlinewidth=0, tickfont=dict(color=p['MUTED']), thickness=12, title=dict(font=dict(color=p['MUTED']))))))
for _k, _p in PAL.items(): pio.templates[f'port_{_k}'] = _tpl(_p)
pio.templates.default = 'port_light'

# ---------- CSS ----------
def css():
    p = pal()
    nav_icons = ''.join(f'.st-key-navitem-{i} [data-testid=stButton] button::before{{content:"";display:block;flex:0 0 19px;width:19px;height:19px;background-color:currentColor;-webkit-mask:center/contain no-repeat;mask:center/contain no-repeat;-webkit-mask-image:{_mask(icon)};mask-image:{_mask(icon)}}}' for i, (_, icon) in enumerate(NAV))
    s = '''
html,body,[class*=st-],.stApp{font-family:@FONT@;color-scheme:@SCHEME@}
.stApp,[data-testid=stAppViewContainer],[data-testid=stMain]{background:@BG@;color:@TEXT@;color-scheme:@SCHEME@}
#MainMenu,footer,[data-testid=stDecoration],[data-testid=stToolbar]{display:none!important}
[data-testid=stHeader]{background:transparent}
.block-container{padding:1.4rem 2rem 3.5rem!important;max-width:1560px}
@media(max-width:768px){.block-container{padding:1rem .8rem 2.5rem!important}}
h1,h2,h3{letter-spacing:-.01em;color:@TEXT@!important}
[data-testid=stMarkdownContainer] p,[data-testid=stMarkdownContainer] li,[data-testid=stWidgetLabel] *,[data-testid=stWidgetLabel] p,label,[data-testid=stText]{color:@TEXT@!important}
[data-testid=stCaptionContainer],[data-testid=stCaptionContainer] *{color:@MUTED@!important}
/* ===== sidebar (เมนูแนวตั้งสีน้ำเงิน หุบเข้า-ออกได้) ===== */
[data-testid=stIconMaterial],[class*=material-symbols]{font-family:'Material Symbols Rounded','Material Symbols Outlined'!important;letter-spacing:normal!important;text-transform:none!important}
[data-testid=stSidebar]{background:linear-gradient(180deg,@SIDE1@ 0%,@SIDE2@ 100%)!important;border:0!important;border-radius:0 28px 28px 0;box-shadow:8px 0 30px rgba(30,58,138,.18)}
[data-testid=stSidebar]>div,[data-testid=stSidebarContent]{background:transparent!important}
@media(min-width:769px){section[data-testid=stSidebar],section[data-testid=stSidebar][aria-expanded=false],section[data-testid=stSidebar][aria-expanded=true]{min-width:@SBW@px!important;width:@SBW@px!important;transform:none!important;margin-left:0!important;visibility:visible!important;opacity:1!important}[data-testid=stSidebarHeader]{display:none!important}}
[data-testid=stSidebarHeader]{position:absolute;top:.55rem;right:.5rem;width:auto;height:auto;padding:0;z-index:20;background:transparent}
[data-testid=stSidebarUserContent]{padding:.8rem 1rem 1.5rem}
[data-testid=stSidebar] [data-testid=stSidebarCollapseButton] button{background:rgba(255,255,255,.16)!important;border-radius:12px;width:34px;height:34px}
[data-testid=stSidebar] [data-testid=stSidebarCollapseButton] *{color:#fff!important}
[data-testid=stSidebarCollapsedControl] button{background:linear-gradient(135deg,@SIDE1@,@SIDE2@)!important;border-radius:12px;width:38px;height:38px;box-shadow:0 6px 16px rgba(30,58,138,.3)}
[data-testid=stSidebarCollapsedControl] *{color:#fff!important}
[data-testid=stSidebar] [data-testid=stMarkdownContainer] p,[data-testid=stSidebar] label,[data-testid=stSidebar] label *,[data-testid=stSidebar] [data-testid=stWidgetLabel] *{color:#fff!important}
.brand{display:flex;align-items:center;gap:8px;color:#fff;margin:0 0 1.3rem;white-space:nowrap;padding-right:38px}
[data-testid=stSidebarUserContent]{position:relative}
[data-testid=stLayoutWrapper]:has(>.st-key-side_toggle){position:absolute!important;top:.55rem;right:.55rem;left:auto;width:30px!important;height:30px;z-index:6}
.st-key-side_toggle{width:30px!important;height:30px;display:flex;justify-content:center;align-items:center}
.st-key-side_toggle [data-testid=stButton]{width:auto}
.st-key-side_toggle button{box-sizing:border-box;width:30px!important;min-width:30px;height:30px;min-height:30px;padding:0!important;border:0!important;border-radius:10px;background:rgba(255,255,255,.16)!important;color:#fff!important;display:flex;align-items:center;justify-content:center;outline:0!important;box-shadow:none!important}
.st-key-side_toggle button:focus,.st-key-side_toggle button:focus-visible{outline:0!important;box-shadow:none!important}
.st-key-side_toggle button:hover{background:rgba(255,255,255,.28)!important}
.st-key-side_toggle button p,.st-key-side_toggle button [data-testid=stMarkdownContainer]{display:none!important}
.st-key-side_toggle button::before{content:"";display:block;flex:none;width:19px;height:19px;margin:0;background-color:currentColor;-webkit-mask:center/contain no-repeat;mask:center/contain no-repeat;-webkit-mask-image:@TGICON@;mask-image:@TGICON@}
.brand .logo{display:inline-flex;flex:none;align-items:center;justify-content:center;width:38px;height:38px;border-radius:12px;background:linear-gradient(135deg,#F5B82E,#FDE68A);color:#1E3A8A;box-shadow:0 6px 16px rgba(0,0,0,.22)}
.brand b{display:block;font-size:14px;letter-spacing:-.02em;color:#fff;line-height:1.15}.brand small{display:block;font-size:10.5px;color:rgba(255,255,255,.7);margin-top:2px}
.navlbl{font-size:.68rem;letter-spacing:.14em;color:rgba(255,255,255,.6)!important;margin:.9rem 0 .5rem .5rem;font-weight:700}
.st-key-navlinks{gap:6px!important}
.st-key-navlinks [data-testid=stButton],.st-key-navlinks [data-testid=stButton] button{width:100%}
.st-key-navlinks [data-testid=stButton] button,.st-key-navlinks .stButton>button[kind=tertiary],.st-key-navlinks .stButton>button[kind=primary]{display:flex!important;justify-content:flex-start!important;align-items:center;gap:11px;min-height:44px;padding:8px 12px;border:0!important;border-radius:14px;background:transparent!important;box-shadow:none;color:rgba(255,255,255,.86)!important;transition:background .16s,transform .16s}
.st-key-navlinks [data-testid=stButton] button>div,.st-key-navlinks [data-testid=stButton] button [data-testid=stMarkdownContainer]{flex:1 1 auto;min-width:0;text-align:left}
.st-key-navlinks [data-testid=stButton] button:hover{background:rgba(255,255,255,.12)!important;transform:translateX(2px)}
.st-key-navlinks [data-testid=stButton] button[kind=primary]{background:rgba(255,255,255,.2)!important;color:#fff!important;box-shadow:inset 4px 0 0 #F5B82E,0 6px 16px rgba(0,0,0,.14)}
.st-key-navlinks [data-testid=stButton] button p{font-size:13px;font-weight:600;color:inherit!important;margin:0;white-space:nowrap;text-align:left!important}
.st-key-navlinks [data-testid=stButton] button *{justify-content:flex-start!important;text-align:left!important}
@NAV_ICONS@
.st-key-theme_tg{margin:.2rem 0 0 .4rem}
.st-key-theme_tg [data-baseweb=checkbox]>div:first-child{background:rgba(255,255,255,.3)!important}
/* Use Plotly's native toolbar so each control directly invokes its chart action. */
.js-plotly-plot .modebar{display:flex!important;align-items:center!important;gap:3px;padding:3px 4px;border:1px solid #D9EAF7;border-radius:12px;background:#F3F9FE;box-shadow:0 3px 10px rgba(89,151,204,.1);opacity:1!important;top:2px!important;right:8px!important;transform:none!important;z-index:20!important}
.js-plotly-plot .modebar-group{display:flex!important;align-items:center!important;gap:2px;padding:0!important}
.js-plotly-plot .modebar-btn{box-sizing:border-box!important;display:inline-flex!important;align-items:center!important;justify-content:center!important;vertical-align:middle!important;width:27px!important;height:27px!important;min-height:27px!important;margin:0!important;padding:5px!important;border-radius:8px!important;color:#438BC4!important;line-height:1!important}
.js-plotly-plot .modebar-btn:hover{background:#D7ECFC!important;color:#2778B8!important}
.js-plotly-plot .modebar-btn svg{display:block!important;flex:none!important;width:17px!important;height:17px!important;margin:auto!important}
.js-plotly-plot .modebar-btn[data-title="Download plot as a PNG"] svg,
.js-plotly-plot .modebar-btn[data-attr="zoom"][data-val="in"] svg,
.js-plotly-plot .modebar-btn[data-attr="zoom"][data-val="out"] svg,
.js-plotly-plot .modebar-btn[data-attr="zoom"][data-val="reset"] svg{opacity:0!important}
.js-plotly-plot .modebar-btn[data-title="Download plot as a PNG"]{background:@TOOL_SAVE@ center/18px 18px no-repeat!important}
.js-plotly-plot .modebar-btn[data-attr="zoom"][data-val="in"]{background:@TOOL_ZOOM_IN@ center/19px 19px no-repeat!important}
.js-plotly-plot .modebar-btn[data-attr="zoom"][data-val="out"]{background:@TOOL_ZOOM_OUT@ center/19px 19px no-repeat!important}
.js-plotly-plot .modebar-btn[data-attr="zoom"][data-val="reset"]{background:@TOOL_CENTER@ center/19px 19px no-repeat!important}
/* Download notices follow the reference's wide, airy status-card layout. */
.plotly-notifier{top:18px!important;right:18px!important;width:468px!important;max-width:calc(100vw - 36px)!important;font-family:@FONT@!important}
.plotly-notifier .notifier-note{box-sizing:border-box!important;display:grid!important;grid-template-columns:48px minmax(0,1fr) 22px!important;align-items:center!important;column-gap:14px!important;width:468px!important;min-width:0!important;max-width:calc(100vw - 36px)!important;min-height:98px!important;padding:15px 16px!important;margin:0 0 14px!important;border:1px solid #E6EDF4!important;border-radius:18px!important;background:linear-gradient(100deg,#EAF8FF 0%,#FFFFFF 32%)!important;color:#171B22!important;box-shadow:0 9px 22px rgba(33,48,66,.12)!important;overflow-wrap:break-word!important;word-break:normal!important;hyphens:none!important;line-height:1.45!important}
.plotly-notifier .notifier-note::before{content:"";grid-column:1;grid-row:1;width:48px;height:48px;border:1px solid #E8F0F6;border-radius:14px;background:#FFFFFF @TOAST_INFO@ center/22px 22px no-repeat;box-shadow:0 2px 6px rgba(35,58,79,.05)}
.plotly-notifier .notifier-note.po-toast-success::before{background-image:@TOAST_SUCCESS@}
.plotly-notifier .notifier-note.po-toast-error::before{background-image:@TOAST_ERROR@}
.plotly-notifier .notifier-note.po-toast-warning::before{background-image:@TOAST_WARNING@}
.plotly-notifier .notifier-note p{grid-column:2;grid-row:1;min-width:0;display:grid;gap:5px;margin:0!important;padding:0!important;color:#171B22!important}
.plotly-notifier .po-toast-title{color:#171B22;font-size:16px;font-weight:650;line-height:1.3}
.plotly-notifier .po-toast-detail{color:#687586;font-size:14px;line-height:1.4;overflow-wrap:anywhere}
.plotly-notifier .notifier-close{grid-column:3;grid-row:1;align-self:start;justify-self:end;color:#9AA5B1!important;opacity:.85!important;padding:0!important;background:transparent!important;border:0!important;font-size:23px!important;line-height:22px!important}
.plotly-notifier .notifier-close:hover{color:#465365!important}
[data-testid=stPlotlyChart]:fullscreen{width:100vw!important;height:100vh!important;padding:24px!important;box-sizing:border-box;background:@PANEL@}
[data-testid=stPlotlyChart]:fullscreen .js-plotly-plot,[data-testid=stPlotlyChart]:fullscreen .plot-container,[data-testid=stPlotlyChart]:fullscreen .svg-container{width:100%!important;height:100%!important}
.js-plotly-plot .nsewdrag,.js-plotly-plot .draglayer,.js-plotly-plot .zoomlayer{cursor:grab!important}
.js-plotly-plot .nsewdrag:active,.js-plotly-plot .draglayer:active,.js-plotly-plot .zoomlayer:active{cursor:grabbing!important}
/* ===== การ์ดในแถวเดียวกันสูงเท่ากัน ===== */
[data-testid=stHorizontalBlock]{align-items:stretch!important}
[data-testid=stColumn]>[data-testid=stVerticalBlock]{height:100%}
[data-testid=stColumn]>[data-testid=stVerticalBlock]>[data-testid=stLayoutWrapper]{flex:1 1 auto;display:flex;flex-direction:column}
[data-testid=stColumn]>[data-testid=stVerticalBlock]>[data-testid=stLayoutWrapper]>[class*=st-key-card-]{flex:1 1 auto}
/* ===== page header (แถบด้านบนแบบแดชบอร์ด) ===== */
.pagehead{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;background:@PANEL@;border:1px solid @BORDER@;border-radius:20px;padding:16px 22px;margin:0 0 1.2rem;box-shadow:0 8px 24px rgba(30,58,138,.06)}
.pagehead h1{font-size:1.65rem;font-weight:700;letter-spacing:-.03em;margin:0;padding:0;color:@TEXT@}
.pagehead p{color:@MUTED@!important;margin:.25rem 0 0;font-size:.9rem}
.pill{display:inline-flex;align-items:center;gap:8px;padding:8px 14px;border-radius:999px;background:rgba(245,184,46,.16);color:@TEXT@;font-size:.8rem;font-weight:600;border:1px solid rgba(245,184,46,.5);white-space:nowrap}.pill svg{color:#D99A16}
.sect{display:flex;align-items:center;gap:10px;font-size:.78rem;letter-spacing:.12em;text-transform:uppercase;color:@MUTED@;margin:1.5rem 0 .7rem;font-weight:700}
.sect::before{content:"";width:5px;height:16px;border-radius:4px;background:linear-gradient(180deg,@EMERALD@,#F5B82E)}
/* ===== cards ===== */
[class*=st-key-card-]{background:@PANEL@;border:1px solid @BORDER@;border-radius:20px;padding:1.15rem 1.3rem 1rem;margin-bottom:1rem;box-shadow:0 8px 24px rgba(30,58,138,.06);transition:box-shadow .18s,border-color .18s}
[class*=st-key-card-]:hover{box-shadow:0 12px 30px rgba(30,58,138,.1)}
[class*=st-key-card-] [class*=st-key-card-]{border:0;box-shadow:none;padding:0;background:transparent;margin-bottom:.6rem;border-radius:0}
.ch{display:flex;align-items:center;gap:9px;font-size:1.02rem;font-weight:700;color:@TEXT@;margin:0}
.ch::before{content:"";flex:none;width:5px;height:18px;border-radius:4px;background:@EMERALD@}
.cd{font-size:.84rem;color:@MUTED@;margin:.25rem 0 .6rem;line-height:1.5}
/* ===== KPI cards (สีไล่เฉด น้ำเงิน/เขียว/เหลือง/เทา) ===== */
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:16px;margin-bottom:1rem}
.kpis.stock-analysis{grid-template-columns:repeat(7,minmax(0,1fr));gap:12px}
@media(max-width:1250px){.kpis.stock-analysis{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media(max-width:620px){.kpis.stock-analysis{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}}
.kpi{position:relative;background:@PANEL@;border:1px solid @BORDER@;border-radius:20px;padding:16px 18px;min-width:0;box-shadow:0 8px 24px rgba(30,58,138,.06);transition:transform .18s,box-shadow .18s}
.kpi:hover{transform:translateY(-2px);box-shadow:0 14px 30px rgba(30,58,138,.12)}
.kpi .top{display:flex;align-items:center;justify-content:space-between;color:@MUTED@;font-size:.8rem;font-weight:600}
.kpi .top svg{flex:none;box-sizing:content-box;padding:7px;border-radius:11px;background:rgba(37,99,235,.1);color:@EMERALD@}
.kpi .who{display:flex;align-items:center;gap:10px;margin-top:8px}
.kpi .tk{font-size:1.55rem;font-weight:700;margin-top:8px;color:@TEXT@;overflow-wrap:anywhere;letter-spacing:-.03em}.kpi .who .tk{margin-top:0;line-height:1.1}
.kpi .who small.nm{display:block;font-size:.72rem;font-weight:400;margin:2px 0 0;line-height:1.2}
.kpi .val{font-size:1.15rem;font-weight:700;margin-top:6px;font-variant-numeric:tabular-nums}.kpi small{color:@MUTED@;font-weight:400;font-size:.78rem;margin-left:4px}
.kpi .sub{color:@MUTED@;font-size:.76rem;margin-top:6px}
.kpi[class*=" a-"]{border:0;color:#fff}
.kpi[class*=" a-"] .top,.kpi[class*=" a-"] .tk,.kpi[class*=" a-"] .val,.kpi[class*=" a-"] small,.kpi[class*=" a-"] .sub,.kpi[class*=" a-"] .pos,.kpi[class*=" a-"] .neg{color:#fff!important}
.kpi[class*=" a-"] .top svg{background:rgba(255,255,255,.26);color:#fff}
.kpi.a-blue{background:linear-gradient(135deg,#1D4ED8,#60A5FA);box-shadow:0 12px 26px rgba(37,99,235,.28)}
.kpi.a-green{background:linear-gradient(135deg,#15803D,#4ADE80);box-shadow:0 12px 26px rgba(22,163,74,.26)}
.kpi.a-amber{background:linear-gradient(135deg,#F5B82E,#FDE68A);box-shadow:0 12px 26px rgba(245,184,46,.34)}
.kpi.a-amber .top,.kpi.a-amber .tk,.kpi.a-amber .val,.kpi.a-amber small,.kpi.a-amber .sub{color:#3B2A00!important}.kpi.a-amber .top svg{background:rgba(59,42,0,.12);color:#3B2A00}
.kpi.a-gray,.kpi.a-red{background:linear-gradient(135deg,#475569,#A8B4C6);box-shadow:0 12px 26px rgba(71,85,105,.26)}
.pos{color:@POS@}.neg{color:@NEG@}.neu{color:@TEXT@}
/* ===== วงแหวนสรุป + แถบความคืบหน้า (เหมือนแดชบอร์ดตัวอย่าง) ===== */
.rings{display:grid;grid-template-columns:repeat(auto-fit,minmax(116px,1fr));gap:14px;margin:.7rem 0 .2rem}
.rw{text-align:center}.rw .ring{position:relative;width:106px;height:106px;border-radius:50%;margin:0 auto;display:grid;place-items:center;background:conic-gradient(var(--c) calc(var(--p)*1%),@PANEL2@ 0)}
.rw .ring::after{content:"";position:absolute;inset:11px;border-radius:50%;background:@PANEL@}
.rw .ring b{position:relative;z-index:1;font-size:1.4rem;font-weight:700;letter-spacing:-.03em;color:@TEXT@}
.rw .lb{margin-top:10px;font-size:.84rem;font-weight:700;color:@TEXT@}.rw .sb{font-size:.72rem;color:@MUTED@;margin-top:2px;line-height:1.35}
.hbs{max-height:470px;overflow:auto;padding-right:6px;margin-top:.4rem}.hbs.two{max-height:none;display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));column-gap:44px}
.hb{display:grid;grid-template-columns:108px 1fr 62px;align-items:center;gap:10px;margin:8px 0;font-size:.8rem;color:@TEXT@}
.hb .nm{display:flex;align-items:center;gap:7px;font-weight:600;min-width:0}.hb .tr{height:9px;border-radius:99px;background:@PANEL2@;overflow:hidden}
.hb .tr i{display:block;height:100%;border-radius:99px;background:var(--c)}.hb .vl{text-align:right;font-variant-numeric:tabular-nums;color:@MUTED@;font-weight:600}
.note{font-size:.8rem;color:@MUTED@;line-height:1.6;margin:.2rem 0 1rem}.note b{color:@TEXT@}
.expl{font-size:.9rem;color:@TEXT@;line-height:1.7;margin:.2rem 0 1rem}.expl li{margin-bottom:4px}
.empty{margin-bottom:1rem;display:flex;flex-direction:column;align-items:center;text-align:center;gap:6px;padding:2.2rem 1rem;color:@MUTED@;background:@PANEL@;border:1px dashed @BORDER@;border-radius:20px}
.empty b{color:@TEXT@}
.msg{display:flex;gap:8px;align-items:flex-start;padding:10px 12px;border-radius:12px;font-size:.88rem;line-height:1.5;margin:.3rem 0 .6rem;border:1px solid}
.msg.warn{background:rgba(245,184,46,.15);border-color:rgba(245,184,46,.6);color:@TEXT@}
.msg.err{background:rgba(100,116,139,.15);border-color:rgba(100,116,139,.6);border-left:4px solid #64748B;color:@TEXT@}
.msg.ok{background:rgba(22,163,74,.12);border-color:rgba(22,163,74,.5);color:@TEXT@}
.msg svg{flex:none;margin-top:2px}
.counter{display:inline-flex;align-items:center;gap:8px;font-weight:600;font-size:.95rem;color:@TEXT@;margin:.2rem 0 .3rem}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:.3rem 0 .8rem}
.chip{display:inline-flex;align-items:center;gap:8px;padding:5px 13px 5px 5px;border-radius:999px;background:@PANEL@;border:1px solid @BORDER@;box-shadow:0 3px 10px rgba(30,58,138,.06);font-size:.85rem;font-weight:600;color:@TEXT@}
.chip.stock-focus{gap:9px;padding:6px 13px 6px 6px;border-radius:13px;font-size:.96rem;border-color:var(--stock-color)}
.chip.stock-focus .ab{width:36px!important;height:36px!important;border-radius:10px!important}
.chip.stock-focus .ab img{width:27px!important;height:27px!important;object-fit:contain}
.chip.stock-focus small{font-size:.72rem;color:@MUTED@}
/* asset cards: ทั้งการ์ดคลิกได้ (ปุ่ม Streamlit โปร่งใสวางทับทั้งการ์ด) */
[class*=st-key-grid_]:is([data-testid=stVerticalBlock]),[class*=st-key-grid_]>[data-testid=stVerticalBlock]{display:grid!important;grid-template-columns:repeat(7,minmax(0,1fr));gap:10px!important}
[class*=st-key-grid_] [class*=st-key-ac_]{min-width:0!important}
@media(max-width:1250px){[class*=st-key-grid_]:is([data-testid=stVerticalBlock]),[class*=st-key-grid_]>[data-testid=stVerticalBlock]{grid-template-columns:repeat(5,minmax(0,1fr))}}
@media(max-width:850px){[class*=st-key-grid_]:is([data-testid=stVerticalBlock]),[class*=st-key-grid_]>[data-testid=stVerticalBlock]{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:540px){[class*=st-key-grid_]:is([data-testid=stVerticalBlock]),[class*=st-key-grid_]>[data-testid=stVerticalBlock]{grid-template-columns:repeat(2,minmax(0,1fr));gap:7px!important}}
[class*=st-key-ac_],[class*=st-key-ac_]>[data-testid=stVerticalBlock]{position:relative;gap:0!important}
[class*=st-key-ac_] [data-testid=stElementContainer]:has(button){position:absolute;inset:0;z-index:3;margin:0;width:100%!important;height:100%}
[class*=st-key-ac_] [data-testid=stElementContainer]:has(button) button{width:100%;height:100%;min-height:0;opacity:0;cursor:pointer;padding:0}
[class*=st-key-ac_] [data-testid=stElementContainer]:has(button) [data-testid=stButton]{height:100%;width:100%}
[class*=st-key-ac_] [data-testid=stElementContainer]:has(button) :is(div,span){height:100%!important;width:100%!important}
[class*=st-key-ac_] button:focus-visible{opacity:.18;outline:2px solid @EMERALD@}
.ac{display:flex;align-items:center;gap:8px;padding:7px 9px;border:1px solid @BORDER@;border-radius:13px;background:@PANEL2@;transition:border-color .15s,background .15s,transform .15s;height:62px;box-sizing:border-box;overflow:hidden}
[class*=st-key-ac_off_]:hover .ac,[class*=st-key-ac_on_]:hover .ac{border-color:@EMERALD@;background:rgba(37,99,235,.07);transform:translateY(-1px)}
.ac .ab{box-sizing:border-box;flex:none;width:28px!important;height:28px!important;border-radius:8px!important}
.ac .ab img{width:21px!important;height:21px!important;object-fit:contain}
.ac .tx{min-width:0;flex:1}.ac .tx b{display:block;color:@TEXT@;font-size:.84rem;line-height:1.2;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ac .ck{flex:none;width:22px;height:22px;border-radius:50%;display:none;align-items:center;justify-content:center;background:@EMERALD@;color:@ONACC@}
[class*=st-key-ac_on_] .ac{border-color:@EMERALD@;background:rgba(37,99,235,.1);box-shadow:inset 0 0 0 1px @EMERALD@}
[class*=st-key-ac_on_] .ac .ck{display:inline-flex}
[class*=st-key-ac_lock_] .ac{opacity:.5}
[class*=st-key-ac_] [data-testid=stMarkdownContainer]{margin:0!important}
/* ===== widgets ===== */
body,[data-testid=stSelectboxVirtualDropdown]{background:@PANEL@!important}
[data-testid=stSelectboxVirtualDropdown] *{color:@TEXT@!important}
[data-testid=stSelectboxVirtualDropdown] [role=option]:hover,[data-testid=stSelectboxVirtualDropdown] [role=option][aria-selected=true]{background:@PANEL2@!important}
[data-testid=stTextInputRootElement],[data-testid=stNumberInputContainer],.react-aria-ComboBox>div,[data-testid=stDateInputField],[data-testid=stDateInput] [role=group],[data-testid=stDateInput] .react-aria-Group{background:@PANEL2@!important;border-color:@BORDER@!important;color:@TEXT@!important}
[data-testid=stDateInput] [role=group] [role=spinbutton],[data-testid=stDateInput] [role=group] [data-type=literal]{color:@TEXT@!important;-webkit-text-fill-color:@TEXT@!important}
input::placeholder{color:@MUTED@!important;-webkit-text-fill-color:@MUTED@!important}
[data-testid=stNumberInputContainer] button{color:@TEXT@!important}
.react-aria-Popover,.react-aria-Popover [role=listbox],.react-aria-Popover [role=dialog]{background:@PANEL@!important;color:@TEXT@!important}
.react-aria-Popover [role=option] *,.react-aria-Popover [role=gridcell],.react-aria-Popover button,.react-aria-Popover h2{color:@TEXT@!important}
.react-aria-Popover [role=option]:hover{background:@PANEL2@!important}
/* Streamlit help bubbles follow the active light/dark palette. */
[data-testid=stTooltipContent],[data-baseweb=tooltip],[role=tooltip]{background:@PANEL@!important;color:@TEXT@!important;border:1px solid @BORDER@!important;border-radius:9px!important;box-shadow:0 8px 24px rgba(15,23,42,.18)!important}
[data-testid=stTooltipContent] *,[data-baseweb=tooltip] *,[role=tooltip] *{color:@TEXT@!important;-webkit-text-fill-color:@TEXT@!important}
div[data-baseweb=select]>div,div[data-baseweb=input]>div,[data-testid=stDateInput] div[data-baseweb=input],[data-testid=stNumberInput] div[data-baseweb=input]{background:@PANEL2@!important;border-color:@BORDER@!important;border-radius:12px}
div[data-baseweb=select] *,div[data-baseweb=input] input,input,textarea{color:@TEXT@!important;-webkit-text-fill-color:@TEXT@!important}
[data-testid=stSidebar] input{color:#fff!important;-webkit-text-fill-color:#fff!important}
div[data-baseweb=select] svg,[data-testid=stNumberInput] button svg{fill:@MUTED@;color:@MUTED@}
[data-testid=stNumberInput] button{background:@PANEL2@!important;border-color:@BORDER@!important}
[data-baseweb=popover]>div,[data-baseweb=popover] [data-baseweb=menu],[data-baseweb=popover] ul,[data-baseweb=calendar],[data-baseweb=calendar] *{background:@PANEL@!important;color:@TEXT@!important}
[data-baseweb=popover] li:hover,[data-baseweb=popover] [role=option]:hover{background:@PANEL2@!important}
[data-baseweb=calendar] [aria-selected=true]{background:@EMERALD@!important;color:@ONACC@!important}
span[data-baseweb=tag]{background:@PANEL2@!important;color:@TEXT@!important}
.stButton>button[kind=secondary],.stButton>button[kind=tertiary]{background:@PANEL2@;border:1px solid @BORDER@;color:@TEXT@;border-radius:12px}
.stButton>button[kind=secondary] p{color:@TEXT@!important}
.stButton>button[kind=primary]{background:linear-gradient(135deg,#1D4ED8,#3B82F6);border:0;color:#fff;font-weight:600;border-radius:12px;box-shadow:0 8px 18px rgba(37,99,235,.26)}
.stButton>button[kind=primary] p{color:#fff!important}
.stButton>button[kind=primary]:hover{transform:translateY(-1px);box-shadow:0 12px 24px rgba(37,99,235,.34)}
.stButton>button{transition:transform .15s,box-shadow .15s}
.stButton>button:disabled{opacity:.45;cursor:not-allowed}
[data-testid=stButtonGroup] button{background:@PANEL2@;border-color:@BORDER@;color:@TEXT@}
[data-testid=stButtonGroup] button p{color:@TEXT@!important}
[data-testid=stButtonGroup] button[aria-checked=true],[data-testid=stButtonGroup] button[aria-pressed=true],[data-testid=stButtonGroup] button[kind*=Active]{background:rgba(37,99,235,.18);border-color:@EMERALD@}
[data-testid=stAlert]{border-radius:12px}
[data-testid=stPlotlyChart]{min-height:120px;border-radius:14px;background:@PANEL@!important}
[data-testid=stSpinner] *{color:@MUTED@!important}
[data-testid=stDataFrame],[data-testid=stTable]{border:1px solid @BORDER@;border-radius:14px;overflow:hidden}
.st-key-persist{display:none}
.hd{margin:.2rem 0 .4rem;font-weight:600;color:@TEXT@;font-size:1rem}
/* calendar / date popovers */
[data-testid=stDateInput] [role=group],[data-testid=stDateInput] [role=spinbutton],[data-testid=stDateInput] [data-type=literal],[data-testid=stDateInput] input{color:@TEXT@!important;-webkit-text-fill-color:@TEXT@!important}
[data-testid=stDateInput] [role=group]{background:@PANEL2@!important;border:1px solid @BORDER@!important;border-radius:12px!important;min-height:44px}
.react-aria-Popover,[data-baseweb=calendar]{background:@PANEL@!important;color:@TEXT@!important;border:1px solid @BORDER@;border-radius:16px}
.react-aria-Popover [role=gridcell],.react-aria-Popover [role=gridcell] *,[data-baseweb=calendar] [role=gridcell],[data-baseweb=calendar] [role=gridcell] *,.react-aria-CalendarCell,.react-aria-CalendarGridCell{background:transparent!important;color:@TEXT@!important}
.react-aria-Popover [role=gridcell] button,[data-baseweb=calendar] [role=gridcell] button,[data-baseweb=calendar] button[aria-label],.react-aria-CalendarCell button,.react-aria-CalendarGridCell button{width:36px;height:36px;min-width:36px;padding:0!important;border-radius:50%!important;background:transparent!important;border:0!important;display:inline-flex;align-items:center;justify-content:center}
.react-aria-Popover [role=gridcell] button:hover,[data-baseweb=calendar] [role=gridcell] button:hover{background:@PANEL2@!important;border-radius:50%!important}
.react-aria-Popover [role=gridcell][aria-selected=true],.react-aria-Popover [role=gridcell] button[aria-selected=true],.react-aria-Popover [role=gridcell] button[aria-pressed=true],[data-baseweb=calendar] [aria-selected=true],.react-aria-CalendarCell[data-selected],.react-aria-CalendarCell[data-selection-start],.react-aria-CalendarCell[data-selection-end],.react-aria-CalendarGridCell[data-selected],.react-aria-CalendarGridCell[data-selection-start],.react-aria-CalendarGridCell[data-selection-end]{background:@EMERALD@!important;color:@ONACC@!important;border-radius:50%!important}
.react-aria-Popover [role=gridcell][aria-selected=true] *,[data-baseweb=calendar] [aria-selected=true] *{color:@ONACC@!important;-webkit-text-fill-color:@ONACC@!important}
.react-aria-Popover button,.react-aria-Popover [role=option]{color:@TEXT@!important}
.react-aria-Popover [role=listbox] [role=option],.react-aria-Popover [role=listbox] [role=option] *,.react-aria-Popover [role=listbox] button{color:@TEXT@!important;-webkit-text-fill-color:@TEXT@!important;opacity:1!important}
.react-aria-Popover [role=listbox] [role=option]:hover,.react-aria-Popover [role=listbox] button:hover{background:@PANEL2@!important}
.react-aria-Popover [role=listbox] [role=option][aria-selected=true],.react-aria-Popover [role=listbox] button[aria-pressed=true]{background:@EMERALD@!important;color:@ONACC@!important;-webkit-text-fill-color:@ONACC@!important;border-radius:8px}
.react-aria-Popover [aria-disabled=true],.react-aria-Popover button:disabled{color:@MUTED@!important;-webkit-text-fill-color:@MUTED@!important;opacity:1!important}
[role=listbox],[role=menu],[data-testid=stSelectboxVirtualDropdown],[data-baseweb=menu]{background:@PANEL@!important;color:@TEXT@!important}
[role=listbox] [role=option],[role=listbox] [role=option] *,[role=menu] [role=menuitem],[role=menu] [role=menuitem] *,[data-testid=stSelectboxVirtualDropdown] *,[data-baseweb=menu] li,[data-baseweb=menu] li *{color:@TEXT@!important;-webkit-text-fill-color:@TEXT@!important;opacity:1!important}
[role=listbox] [role=option]:hover,[role=listbox] [role=option][aria-selected=true],[role=menu] [role=menuitem]:hover,[data-testid=stSelectboxVirtualDropdown] [role=option]:hover,[data-testid=stSelectboxVirtualDropdown] [aria-selected=true],[data-baseweb=menu] li:hover{background:@PANEL2@!important}
[role=listbox] [role=option][aria-disabled=true],[role=menu] [aria-disabled=true]{color:@MUTED@!important;-webkit-text-fill-color:@MUTED@!important}
@MINI@
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
'''
    for k, v in p.items(): s = s.replace(f'@{k}@', v)
    mini = bool(st.session_state.get('mini', False))
    mini_css = '''
section[data-testid=stSidebar]{box-sizing:border-box!important;width:84px!important;min-width:84px!important;max-width:84px!important;flex:0 0 84px!important}
[data-testid=stSidebarUserContent]{box-sizing:border-box;width:100%;padding:.8rem 0 1.5rem}
[data-testid=stLayoutWrapper]:has(>.st-key-side_toggle){position:relative!important;top:auto;right:auto;width:100%!important}
.st-key-side_toggle{box-sizing:border-box;width:100%!important;justify-content:center}
.brand{box-sizing:border-box;width:100%;justify-content:center;margin:.9rem 0 .8rem;padding:0}.brand .logo{box-sizing:border-box;flex:0 0 48px;width:48px;height:48px}.brand .logo svg{width:26px;height:26px}.brand>div:last-child{display:none}.navlbl{display:none}
.st-key-navlinks{box-sizing:border-box;align-items:center!important;justify-content:center!important;width:100%!important;margin:0!important;padding:0!important}
.st-key-navlinks>div,.st-key-navlinks [data-testid=stButton]{box-sizing:border-box;width:48px!important;min-width:48px!important;max-width:48px!important;flex:0 0 48px!important;margin-inline:auto!important}
.st-key-navlinks [data-testid=stButton] button{position:relative;box-sizing:border-box;width:48px!important;min-width:48px;height:48px;min-height:48px;margin:0 auto!important;padding:0!important;gap:0;justify-content:center!important;border-radius:15px}
.st-key-navlinks [data-testid=stButton] button::before{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);margin:0!important}
.st-key-navlinks [data-testid=stButton] button[kind=primary]{box-shadow:none!important;background:rgba(255,255,255,.26)!important}
.st-key-navlinks [data-testid=stButton] button>div{display:none!important}
.st-key-navlinks [data-testid=stButton] button:hover{transform:none}
.st-key-theme_tg{box-sizing:border-box;width:100%;margin:1rem 0 0;display:flex;justify-content:center}.st-key-theme_tg [data-testid=stMarkdownContainer]{display:none}
''' if mini else ''
    s = s.replace('@MINI@', mini_css).replace('@SBW@', '84' if mini else '272').replace('@TGICON@', _mask('chev-r' if mini else 'chev-l'))
    for token, name, color in (
        ('@TOOL_SAVE@', 'folder-save', '#438BC4'),
        ('@TOOL_ZOOM_IN@', 'zoom-plus', '#438BC4'),
        ('@TOOL_ZOOM_OUT@', 'zoom-minus', '#438BC4'),
        ('@TOOL_CENTER@', 'center-lines', '#438BC4'),
        ('@TOAST_INFO@', 'status-info', '#35A8D1'),
        ('@TOAST_SUCCESS@', 'status-success', '#42B982'),
        ('@TOAST_WARNING@', 'status-warning', '#E3AD46'),
        ('@TOAST_ERROR@', 'status-error', '#E07171'),
    ):
        s = s.replace(token, _icon_image(name, color))
    s = s.replace('@FONT@', FONT).replace('@SCHEME@', theme()).replace('@NAV_ICONS@', nav_icons)
    st.markdown('<style>@import url("https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=IBM+Plex+Sans+Thai:wght@400;500;600;700&display=swap");' + s + '</style>', unsafe_allow_html=True)

def _persist():
    """จำธีมที่เลือกไว้ใน localStorage ของเบราว์เซอร์; เข้าครั้งแรกที่ยังไม่ได้ระบุธีมจะอ่านค่าที่จำไว้แล้วรีโหลด 1 ครั้งผ่าน ?theme="""
    ex = 'true' if st.session_state.get('theme_explicit') else 'false'
    with st.container(key='persist'): st.iframe(f'''<script>(function(){{var t="{theme()}",ex={ex};try{{var P=window.parent;setTimeout(function(){{try{{if(P.innerWidth>768){{var sb=P.document.querySelector('section[data-testid=stSidebar]'),cb=P.document.querySelector('[data-testid=stSidebarCollapsedControl] button');if(sb&&cb&&sb.getAttribute('aria-expanded')==='false')cb.click()}}}}catch(e){{}}}},700);
if(ex){{P.localStorage.setItem("po_theme",t)}}else{{var s=P.localStorage.getItem("po_theme");
if(s&&s!==t&&(s==="dark"||s==="light")){{var u=new URL(P.location.href);u.searchParams.set("theme",s);P.location.replace(u.toString())}}}}}}catch(e){{}}}})()</script>''', height=1)

def begin():
    ss = st.session_state; ss['_n'] = 0
    if 'theme' not in ss:
        q = st.query_params.get('theme'); ss['theme'] = q if q in PAL else 'light'; ss['theme_explicit'] = q in PAL
    css(); _persist()

def _mini(): st.session_state['mini'] = not st.session_state.get('mini', False)

def _flip():
    ss = st.session_state; ss['theme'] = 'light' if ss.get('theme_tg') else 'dark'; ss['theme_explicit'] = True; st.query_params['theme'] = ss['theme']

def top_nav():
    """เมนูแนวตั้งใน sidebar (สีน้ำเงิน) — คืนชื่อหน้าที่เลือก"""
    page = st.session_state.get('nav', 'Overview')
    with st.sidebar:
        with st.container(key='side_toggle'):
            st.button('Menu', key='side_tg_btn', on_click=_mini)
        st.markdown(f'<div class=brand><span class=logo>{svg("trending-up",24,2.5)}</span><div><b>Port Optimizer</b><small>Investment dashboard</small></div></div><div class=navlbl>MENU</div>', unsafe_allow_html=True)
        with st.container(key='navlinks'):
            for i, (name, _) in enumerate(NAV):
                with st.container(key=f'navitem-{i}'):
                    if st.button(name, key=f'nav_btn_{i}', type='primary' if page == name else 'tertiary', width='stretch'):
                        st.session_state['nav'] = name
                        st.rerun()
        st.markdown('<div class=navlbl>THEME</div>', unsafe_allow_html=True)
        st.toggle('Light mode', value=theme() == 'light', key='theme_tg', on_change=_flip)
    return st.session_state.get('nav', 'Overview')

# ---------- layout helpers ----------
def page_head(title, sub='', tag=''):
    t = f'<span class=pill>{svg("calendar-range",15)}{tag}</span>' if tag else ''
    st.markdown(f'<div class=pagehead><div><h1>{title}</h1><p>{sub}</p></div>{t}</div>', unsafe_allow_html=True)
def section(t): st.markdown(f'<div class=sect>{t}</div>', unsafe_allow_html=True)
def card():
    st.session_state['_n'] = st.session_state.get('_n', 0) + 1
    return st.container(key=f"card-{st.session_state['_n']}")
def head(title, desc=''): st.markdown(f'<div class=ch>{title}</div>' + (f'<div class=cd>{desc}</div>' if desc else ''), unsafe_allow_html=True)

def chips(syms, w=None):
    """ชิปโลโก้+ticker; ถ้าส่ง w จะแสดงสัดส่วนพร้อมสีเดียวกับกราฟวงกลม"""
    st.markdown('<div class=chips>' + ''.join(f'<span class=chip' + (f' style="border-left:4px solid {AS.color(s)}"' if w is not None else '') + f'>{AS.badge(s,26)}{html.escape(s)}' + (f' · {w.get(s, 0) / w.sum() * 100:.1f}%' if w is not None else '') + '</span>' for s in syms) + '</div>', unsafe_allow_html=True)
def note(t): st.markdown(f'<div class=note>{t}</div>', unsafe_allow_html=True)
def expl(items): st.markdown('<ul class=expl>' + ''.join(f'<li>{i}</li>' for i in items) + '</ul>', unsafe_allow_html=True)
def msg(kind, text):
    ic = {'warn': 'triangle-alert', 'err': 'triangle-alert', 'ok': 'check'}[kind]
    st.markdown(f'<div class="msg {kind}">{svg(ic,16)}<div>{text}</div></div>', unsafe_allow_html=True)
def empty(title, m, icon='inbox'): st.markdown(f'<div class=empty>{svg(icon,28,1.6)}<b>{title}</b><span>{m}</span></div>', unsafe_allow_html=True)

def rings(items):
    """วงแหวนสรุป: items = [(ชื่อ, เปอร์เซ็นต์ 0-100, คำอธิบาย, สี)] — แสดงผลอย่างเดียว ตัวเลขคำนวณมาจากภายนอก"""
    h = ''.join(f'<div class=rw><div class=ring style="--p:{max(0, min(100, v)):.0f};--c:{c}"><b>{v:.0f}%</b></div><div class=lb>{html.escape(n)}</div><div class=sb>{html.escape(sub)}</div></div>' for n, v, sub, c in items)
    st.markdown(f'<div class=rings>{h}</div>', unsafe_allow_html=True)

def hbars(rows, color=None, two=False):
    """แถบแนวนอน: rows = [(ticker, ข้อความค่า, สัดส่วน 0-1, สี(ไม่บังคับ))]"""
    c0 = color or pal()['EMERALD']
    h = ''.join(f'<div class=hb><span class=nm>{AS.badge(s,20) if s in AS.INFO else ""}{html.escape(s)}</span><span class=tr><i style="width:{max(2, min(100, f * 100)):.1f}%;--c:{(c[0] if c else c0)}"></i></span><span class=vl>{html.escape(t)}</span></div>' for s, t, f, *c in rows)
    st.markdown(f'<div class="hbs{" two" if two else ""}">{h}</div>', unsafe_allow_html=True)

def cards(items, layout=''):
    """item = (name, value) | dict(name,value,icon,ticker,unit,sub,tone,accent) ; tone: pos|neg ; accent: green|gray|amber|blue ; ถ้า ticker เป็นสินทรัพย์จะแสดงโลโก้/ชื่อ"""
    h = ''
    for it in items:
        d = it if isinstance(it, dict) else dict(name=it[0], value=it[1])
        ic = svg(d['icon'], 18) if d.get('icon') else ''; t = d.get('ticker')
        if t:
            who = f'<div class=who>{AS.badge(t, 38) if t in AS.INFO else ""}<div><div class=tk>{html.escape(t)}</div>' + (f'<small class=nm>{html.escape(AS.name(t))}</small>' if t in AS.INFO else '') + '</div></div>'
        else: who = ''
        vcls = 'val' if who else 'tk'; tone = d.get('tone') or 'neu'
        unit = f'<small>{d["unit"]}</small>' if d.get('unit') else ''; sub = f'<div class=sub>{d["sub"]}</div>' if d.get('sub') else ''
        acc = f' a-{d["accent"]}' if d.get('accent') else ''
        h += f'<div class="kpi{acc}"><div class=top><span>{d["name"]}</span>{ic}</div>{who}<div class="{vcls} {tone}">{d["value"]}{unit}</div>{sub}</div>'
    st.markdown(f'<div class="kpis {html.escape(layout)}">{h}</div>', unsafe_allow_html=True)

def rgba(c, a):
    c = c.lstrip('#'); return f'rgba({int(c[0:2], 16)},{int(c[2:4], 16)},{int(c[4:6], 16)},{a})' if len(c) == 6 else c

def chart(f, title, x, y, desc, height=None, top=None, area=False, **kw):
    """กราฟในการ์ด; area=True เติมสีอ่อนใต้เส้น (เหมือนกราฟพื้นที่ในแดชบอร์ดตัวอย่าง)"""
    p = pal()
    def numeric_bounds(axis_name, padding=0.06):
        values = [np.asarray(getattr(trace, axis_name)) for trace in f.data
                  if getattr(trace, axis_name, None) is not None]
        values = [item.astype(float).ravel() for item in values if item.dtype.kind in 'iuf']
        if not values:
            return None
        data = np.concatenate(values)
        data = data[np.isfinite(data)]
        if not data.size:
            return None
        low, high = float(data.min()), float(data.max())
        margin = max((high - low) * padding, abs(low) * padding, abs(high) * padding, 1e-9)
        if axis_name == 'y' and any(trace.type == 'bar' for trace in f.data):
            low_bound = 0.0 if low >= 0 else low - margin
            high_bound = 0.0 if high <= 0 else high + margin
            return dict(minallowed=low_bound, maxallowed=high_bound)
        return dict(minallowed=low - margin, maxallowed=high + margin)

    def date_bounds():
        values = [np.asarray(trace.x) for trace in f.data
                  if getattr(trace, 'x', None) is not None]
        values = [item for item in values if item.dtype.kind == 'M' and item.size]
        if not values:
            return None
        dates = np.concatenate(values)
        dates = dates[~np.isnat(dates)]
        if not dates.size:
            return None
        return dict(
            minallowed=np.datetime_as_string(dates.min(), unit='D'),
            maxallowed=np.datetime_as_string(dates.max(), unit='D'),
        )

    x_bounds = date_bounds() or numeric_bounds('x')
    y_bounds = numeric_bounds('y')
    f.update_layout(template=f'port_{theme()}', paper_bgcolor=p['PANEL'], plot_bgcolor=p['PANEL'], font=dict(family=FONT, color=p['TEXT']), dragmode='pan',
                    xaxis_title=x, yaxis_title=y, xaxis=dict(tickfont=dict(color=p['MUTED']), title=dict(font=dict(color=p['MUTED']))),
                    yaxis=dict(tickfont=dict(color=p['MUTED']), title=dict(font=dict(color=p['MUTED']))), title=None, legend_title_text='',
                    legend=dict(font=dict(color=p['TEXT']), orientation='h', yanchor='bottom', y=1.02, xanchor='left', x=0),
                    showlegend=(len(f.data) > 1) or any(t.type == 'pie' for t in f.data))
    f.update_traces(textfont_color=p['TEXT'], selector=dict(type='scatter'))
    f.update_traces(marker_cornerradius=6, selector=dict(type='bar'))
    if area:
        for t in f.data:
            if t.type == 'scatter' and getattr(t.line, 'color', None) and str(t.line.color).startswith('#'): t.update(fill='tozeroy', fillcolor=rgba(t.line.color, .1))
    if x_bounds:
        f.update_xaxes(autorangeoptions=x_bounds)
    if y_bounds:
        f.update_yaxes(autorangeoptions=y_bounds)
    has_legend = (len(f.data) > 1) or any(t.type == 'pie' for t in f.data)
    f.update_layout(height=height or 340, margin=dict(t=88 if has_legend else 48, l=8, r=8, b=8), modebar=dict(bgcolor='rgba(0,0,0,0)', color='#5596CC', activecolor='#2778B8'))
    with card():
        head(title, desc)
        if top: top()
        result = st.plotly_chart(f, width='stretch', theme=None, config=CFG, **kw)
        st.html('''<script>
(() => {
    const root = window.parent.document;
    const decorateToast = (note) => {
        if (note.dataset.poStyled === 'true') return;
        const paragraph = note.querySelector('p');
        if (!paragraph) return;
        const message = paragraph.textContent.trim();
        const success = /succeeded|success/i.test(message);
        const failed = /failed|error/i.test(message);
        const warning = /warning/i.test(message);
        const title = success ? 'Success' : failed ? 'Error' : warning ? 'Warning' : 'Information';
        const detail = success
            ? (message.toLowerCase().includes('plot-image.png') ? 'Image download succeeded — plot-image.png' : 'Image download succeeded')
            : failed ? 'Image download failed — please try again' : warning ? message : 'Preparing image — this may take a few seconds';
        note.classList.add('po-toast-' + (success ? 'success' : failed ? 'error' : warning ? 'warning' : 'info'));
        paragraph.className = 'po-toast-copy';
        paragraph.replaceChildren();
        const heading = root.createElement('span');
        heading.className = 'po-toast-title';
        heading.textContent = title;
        const description = root.createElement('span');
        description.className = 'po-toast-detail';
        description.textContent = detail;
        paragraph.append(heading, description);
        const close = note.querySelector('.notifier-close');
        if (close) {
            close.setAttribute('aria-label', 'ปิดการแจ้งเตือน');
            close.setAttribute('title', 'ปิด');
        }
        note.replaceChildren(paragraph, ...(close ? [close] : []));
        note.dataset.poStyled = 'true';
    };
    const decorateExistingToasts = () => root.querySelectorAll('.plotly-notifier .notifier-note').forEach(decorateToast);
    decorateExistingToasts();
    if (!root.__poToastObserver) {
        root.__poToastObserver = new MutationObserver(decorateExistingToasts);
        root.__poToastObserver.observe(root.body, { childList: true, subtree: true });
    }
})();
</script>''', unsafe_allow_javascript=True)
        return result

# ---------- asset picker (การ์ดสินทรัพย์พร้อมโลโก้ ใช้ร่วมทุกหน้า) ----------
def asset_picker(key, syms, multi=True, lo=1, hi=None, default=None, info=None, label='เลือกสินทรัพย์'):
    """คืน (รายการที่เลือกเรียงตามลำดับมาตรฐาน, ผ่านเงื่อนไขจำนวนหรือไม่)  — การ์ดทั้งใบคลิกเพื่อเลือก/ยกเลิก"""
    ss = st.session_state; sk, mk = f'sel_{key}', f'msg_{key}'
    if sk not in ss: ss[sk] = [s for s in (default or []) if s in syms]
    if mk not in ss: ss[mk] = ''
    def tog(s):
        c = list(ss[sk])
        if s in c:
            if multi: c.remove(s); ss[mk] = ''
        elif not multi: c = [s]; ss[mk] = ''
        elif hi and len(c) >= hi: ss[mk] = f'เลือกได้สูงสุด {hi} สินทรัพย์ (You can select a maximum of {hi}.) กรุณายกเลิกบางตัวก่อนเลือกเพิ่ม'
        else: c.append(s); ss[mk] = ''
        ss[sk] = c
    def clear(): ss[sk] = []; ss[mk] = ''
    cur = [s for s in AS.ORDER if s in ss[sk] and s in syms]; n = len(cur)
    if multi:
        rng = f'{lo}–{hi}' if hi and hi != lo else (f'{lo}+' if not hi else str(lo))
        st.markdown(f'<div class=counter>{svg("check",16)} Selected Assets: {n} / {rng}</div>', unsafe_allow_html=True)
        if ss[mk]: msg('warn', ss[mk])
        elif n < lo: msg('warn', f'Please select at least {lo-n} more asset{"s" if lo-n > 1 else ""} to continue. (กรุณาเลือกเพิ่มอีก {lo-n} ตัว)')
        elif hi and n > hi: msg('err', f'เลือกเกินจำนวนสูงสุด {hi} ตัว')
        elif hi and n == hi: msg('ok', f'เลือกครบ {hi} ตัวแล้ว การ์ดอื่นถูกปิดไว้ ยกเลิกบางตัวก่อนหากต้องการเปลี่ยน')
        else: msg('ok', f'จำนวนสินทรัพย์ถูกต้อง ({n} ตัว)')
        if cur: st.markdown('<div class=chips>' + ''.join(f'<span class=chip>{AS.badge(s,20)}{html.escape(s)}</span>' for s in cur) + '</div>', unsafe_allow_html=True)
    a, b = st.columns([4, 1], vertical_alignment='bottom')
    q = a.text_input('ค้นหาสินทรัพย์ (ticker หรือชื่อ)', key=f'q_{key}', placeholder='เช่น NVDA, Apple, gold, SET50')
    if multi: b.button('ล้างที่เลือก', key=f'clr_{key}', on_click=clear, width='stretch')
    ql = (q or '').strip().lower(); show = [s for s in AS.ORDER if s in syms and (not ql or ql in s.lower() or ql in AS.name(s).lower() or ql in AS.kind(s).lower())]
    if not show: empty('ไม่พบสินทรัพย์ที่ตรงกับคำค้น', 'ลองค้นด้วย ticker หรือชื่อสินทรัพย์อื่น', 'inbox')
    full = bool(multi and hi and n >= hi)
    with st.container(key=f'grid_{key}'):
        for s in show:
            on = s in cur; state = 'on' if on else ('lock' if full else 'off')
            with st.container(key=f'ac_{state}_{key}_{s}'):
                st.markdown(f'<div class=ac>{AS.badge(s,28)}<div class=tx><b>{html.escape(s)}</b></div><span class=ck>{svg("check",13,3)}</span></div>', unsafe_allow_html=True)
                st.button('ยกเลิกการเลือก' if on else 'เลือก', key=f'b_{key}_{s}', on_click=tog, args=(s,), help=s)
    ok = (lo <= n <= hi) if (multi and hi) else (n >= lo)
    return cur, ok

# ---------- ตาราง HTML (เรียงได้, ธีมเดียวกับทั้งเว็บ; st.dataframe เป็น canvas เปลี่ยนสีตามธีมที่เลือกเองไม่ได้) ----------
def _cell(v):
    if v is None or (isinstance(v, float) and v != v): return '—', ''
    if isinstance(v, bool): return ('✓' if v else '✗'), ''
    if isinstance(v, int) or (hasattr(v, 'dtype') and getattr(v.dtype, 'kind', '') in 'iu'): return f'{int(v):,}', str(int(v))
    if isinstance(v, float) or (hasattr(v, 'dtype') and getattr(v.dtype, 'kind', '') == 'f'): return f'{float(v):,.2f}', repr(float(v))
    return html.escape(str(v)), ''
def table_html(d):
    p = pal(); d = d.copy()
    if d.index.nlevels > 1 or d.index.name is not None or d.index.dtype == object: d = d.reset_index()
    d.columns = [str(c) for c in d.columns]
    th = ''.join(f'<th data-i="{i}">{html.escape(str(c))}<i></i></th>' for i, c in enumerate(d.columns)); body = ''
    for _, r in d.iterrows():
        tds = ''
        for j, (c, v) in enumerate(r.items()):
            if j == 0 and isinstance(v, str) and v in AS.INFO: tds += f'<td data-v="{html.escape(v)}"><span class=tk>{AS.badge(v,22)}<b>{html.escape(v)}</b></span></td>'; continue
            t, sv = _cell(v); num = bool(sv)
            tds += f'<td{" class=n" if num else ""} data-v="{sv or html.escape(str(v))}">{t}</td>'
        body += f'<tr>{tds}</tr>'
    return f'''<style>*{{box-sizing:border-box}}html,body{{height:100%;background-color:{p["PANEL"]}!important;color:{p["TEXT"]}}}body{{margin:0;font-family:{FONT};background-color:{p["PANEL"]}!important;color:{p["TEXT"]};font-size:13px}}
.w{{overflow:auto;max-height:100vh;border:1px solid {p["BORDER"]};border-radius:14px;background-color:{p["PANEL"]}}}table{{border-collapse:collapse;width:100%;background-color:{p["PANEL"]}}}
th{{position:sticky;top:0;background:{p["PANEL2"]};color:{p["MUTED"]};text-align:left;font-weight:600;padding:9px 12px;white-space:nowrap;cursor:pointer;user-select:none;border-bottom:1px solid {p["BORDER"]}}}
th:hover{{color:{p["TEXT"]}}}th i{{font-style:normal;margin-left:4px;font-size:10px}}
td{{padding:7px 12px;border-bottom:1px solid {p["BORDER"]};white-space:nowrap;background-color:{p["PANEL"]};color:{p["TEXT"]}}}td.n{{text-align:right;font-variant-numeric:tabular-nums}}th.n{{text-align:right}}
tr:last-child td{{border-bottom:0}}tr:hover td{{background:{p["PANEL2"]}}}.tk{{display:inline-flex;align-items:center;gap:8px}}
.ab{{display:inline-flex;align-items:center;justify-content:center}}</style><div class=w><table id=t><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>
<script>(function(){{var t=document.getElementById("t"),H=t.tHead.rows[0].cells,dir={{}};
for(var i=0;i<H.length;i++){{var c=t.tBodies[0].rows[0]&&t.tBodies[0].rows[0].cells[i];if(c&&c.className==="n")H[i].className="n"}}
Array.prototype.forEach.call(H,function(h,i){{h.onclick=function(){{var d=dir[i]=!(dir[i]);var rows=Array.prototype.slice.call(t.tBodies[0].rows);
rows.sort(function(a,b){{var x=a.cells[i].dataset.v,y=b.cells[i].dataset.v,nx=parseFloat(x),ny=parseFloat(y);
var r=(!isNaN(nx)&&!isNaN(ny)&&/^-?[0-9.e+-]+$/.test(x)&&/^-?[0-9.e+-]+$/.test(y))?nx-ny:String(x).localeCompare(String(y));return d?r:-r}});
rows.forEach(function(r){{t.tBodies[0].appendChild(r)}});Array.prototype.forEach.call(H,function(k,j){{k.lastChild.textContent=j===i?(d?"▲":"▼"):""}})}}}})}})()</script>'''
def table(title, d, desc='คลิกหัวคอลัมน์เพื่อเรียงลำดับ · เลื่อนแนวนอนได้บนจอเล็ก', filters=None, **kw):
    """filters: ฟังก์ชัน d->d ที่วาง widget กรองภายในการ์ด (กรองการแสดงผลเท่านั้น ไม่แตะค่าที่คำนวณ)"""
    with card():
        head(title, desc)
        if filters: d = filters(d)
        if d.empty: empty('ไม่พบข้อมูลที่ตรงกับตัวกรอง', 'ลองล้างตัวกรองหรือเลือกช่วงข้อมูลใหม่', 'inbox'); return
        st.iframe(table_html(d), height=int(min(520, 48 + 38 * len(d))))

# ---------- pie: สีต่อสินทรัพย์คงที่ทุกกราฟ ----------
def pie_colors(labels): return [AS.color(s) for s in labels]
def pie(w, height=380):
    """w: Series ticker->น้ำหนัก (ปรับให้รวม 1 เฉพาะเพื่อแสดงผล ไม่กระทบค่าที่คำนวณ); ลำดับชิ้น/สีตามสินทรัพย์ ไม่ตามขนาด"""
    p = pal(); w = w[w > 1e-6]; w = w.reindex([s for s in AS.ORDER if s in w.index] + [s for s in w.index if s not in AS.ORDER]); w = w / w.sum()
    pc = (w * 100).values
    f = go.Figure(go.Pie(labels=list(w.index), values=list(pc), sort=False, direction='clockwise', hole=.58, marker=dict(colors=pie_colors(w.index), line=dict(color=p['PANEL'], width=2)),
        customdata=[AS.name(s) for s in w.index], texttemplate='%{label}<br>%{value:.1f}%', textposition=['inside' if v >= 7 else 'outside' for v in pc],
        textfont=dict(color=['#FFFFFF' if v >= 7 else p['TEXT'] for v in pc], size=11), insidetextorientation='horizontal',
        hovertemplate='<b>%{label}</b> · %{customdata}<br>Allocation: %{value:.2f}%<extra></extra>'))
    f.update_layout(template=f'port_{theme()}', paper_bgcolor=p['PANEL'], plot_bgcolor=p['PANEL'], font=dict(family=FONT, color=p['TEXT']),
                    height=height, showlegend=True, margin=dict(l=8, r=8, t=24, b=8),
                    legend=dict(orientation='h', yanchor='top', y=-.02, xanchor='center', x=.5, font=dict(size=11, color=p['TEXT'])))
    return f
