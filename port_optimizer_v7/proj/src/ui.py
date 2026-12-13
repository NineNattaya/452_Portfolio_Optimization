"""UI layer only: ธีม Dark/Light, CSS, ไอคอน Lucide, การ์ดเลือกสินทรัพย์, ตาราง, helper ของ Plotly
ไม่มีการคำนวณทางการเงินในไฟล์นี้ — ตัวเลขทั้งหมดมาจาก src.data / src.analysis / src.portfolio"""
import json, html, pathlib, streamlit as st, plotly.graph_objects as go, plotly.io as pio
from urllib.parse import quote
from . import assets as AS

PAL = {
 'dark': dict(BG='#0B1220', PANEL='#111C30', PANEL2='#18263D', NAVBG='#152642', BORDER='#263752', TEXT='#EAF1FC', MUTED='#91A2BC', EMERALD='#4F8CFF', POS='#34D399', NEG='#F87171', BLUE='#75A7FF', GRAY='#9AAAC0', AMBER='#F4C45E', ONACC='#071326', GRID='rgba(145,162,188,.15)'),
 'light': dict(BG='#EEF3FA', PANEL='#FFFFFF', PANEL2='#F4F7FC', NAVBG='#FFFFFF', BORDER='#DCE5F1', TEXT='#14233B', MUTED='#667791', EMERALD='#2563EB', POS='#059669', NEG='#DC5555', BLUE='#4F83E8', GRAY='#78879C', AMBER='#D99A16', ONACC='#FFFFFF', GRID='rgba(102,119,145,.15)')}
FONT = "Inter,'IBM Plex Sans Thai',system-ui,sans-serif"
COL = ['#2563EB', '#10B981', '#F4B740', '#7C6EE6', '#35B8D5', '#EF8B67', '#7B8CA8', '#56A88A', '#8B9CF5', '#D39B64']
CFG = {
    'displaylogo': False,
    'responsive': True,
    'scrollZoom': True,
    'modeBarButtons': [['zoom2d', 'pan2d', 'zoomIn2d', 'zoomOut2d', 'autoScale2d', 'resetScale2d']],
}
ICONS = json.loads((pathlib.Path(__file__).parent / 'icons.json').read_text())
NAV = [('Overview', 'layout-dashboard'), ('Stock Analysis', 'chart-no-axes-combined'), ('Stock Comparison', 'arrow-left-right'),
       ('Portfolio Builder', 'briefcase-business'), ('Portfolio Comparison', 'scale')]

def theme(): return st.session_state.get('theme', 'dark') if st.session_state.get('theme') in PAL else 'dark'
def pal(): return PAL[theme()]
def diverging(): p = pal(); return [[0, p['NEG']], [.5, p['PANEL2']], [1, p['BLUE']]]

def svg(name, size=18, sw=2):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')
def _mask(name):
    shape = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>'
    return f'url("data:image/svg+xml;utf8,{quote(shape, safe="")}")'
# ---------- plotly: template แยกตามธีม (เปลี่ยนธีมแล้วข้อความ เส้นกริด tooltip เปลี่ยนตามทันที ไม่ต้อง reload) ----------
def _tpl(p):
    ax = dict(gridcolor=p['GRID'], zerolinecolor=p['GRID'], linecolor=p['BORDER'], tickfont=dict(color=p['MUTED'], size=11), title=dict(font=dict(color=p['MUTED'], size=12), standoff=10), automargin=True)
    return go.layout.Template(layout=dict(font=dict(family=FONT, color=p['TEXT'], size=12), paper_bgcolor=p['PANEL'], plot_bgcolor=p['PANEL'], colorway=COL,
        xaxis=ax, yaxis=ax, margin=dict(l=8, r=8, t=12, b=8), hovermode='closest',
        hoverlabel=dict(bgcolor=p['PANEL2'], bordercolor=p['BORDER'], font=dict(family=FONT, color=p['TEXT'], size=12)),
        legend=dict(bgcolor='rgba(0,0,0,0)', font=dict(color=p['TEXT'], size=11), title=dict(text='')),
        coloraxis=dict(colorbar=dict(outlinewidth=0, tickfont=dict(color=p['MUTED']), thickness=12, title=dict(font=dict(color=p['MUTED']))))))
for _k, _p in PAL.items(): pio.templates[f'port_{_k}'] = _tpl(_p)
pio.templates.default = 'port_dark'

# ---------- CSS ----------
def css():
    p = pal()
    nav_icons = ''.join(f'.st-key-navitem-{i} [data-testid=stButton] button::before{{content:"";display:block;flex:0 0 19px;width:19px;height:19px;background-color:currentColor;-webkit-mask:center/contain no-repeat;mask:center/contain no-repeat;-webkit-mask-image:{_mask(icon)};mask-image:{_mask(icon)}}}' for i, (_, icon) in enumerate(NAV))
    # Streamlit renders radio options as labels inside an implementation wrapper
    # whose exact nesting changes between releases. Select the options themselves
    # so the icon masks stay attached to the matching navigation item.
    s = '''
html,body,[class*=st-],.stApp{font-family:@FONT@;color-scheme:@SCHEME@}
.stApp,[data-testid=stAppViewContainer],[data-testid=stMain]{background:@BG@;color:@TEXT@;color-scheme:@SCHEME@}
#MainMenu,footer,[data-testid=stDecoration],[data-testid=stToolbar]{display:none!important}
[data-testid=stHeader]{background:transparent}
.block-container{padding:0 2.2rem 3rem;max-width:1400px}
@keyframes fadein{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
@media(prefers-reduced-motion:reduce){.block-container{animation:none}}
@media(max-width:768px){.block-container{padding:0 .8rem 2rem}}
h1,h2,h3{letter-spacing:-.01em;color:@TEXT@!important}
[data-testid=stMarkdownContainer] p,[data-testid=stMarkdownContainer] li,[data-testid=stWidgetLabel] *,[data-testid=stWidgetLabel] p,label,[data-testid=stText]{color:@TEXT@!important}
[data-testid=stCaptionContainer],[data-testid=stCaptionContainer] *{color:@MUTED@!important}
/* top navigation */
[data-testid=stHeader],[data-testid=stSidebar],[data-testid=stSidebarCollapsedControl]{display:none!important}
[data-testid=stLayoutWrapper]:has(>.st-key-topnav){position:relative;z-index:999}
.st-key-topnav{position:sticky!important;top:0;z-index:1000;width:100vw;max-width:100vw;box-sizing:border-box;margin:0 0 22px calc(50% - 50vw);padding:11px clamp(24px,4vw,72px);background:@NAVBG@;border:0;border-bottom:1px solid @BORDER@;border-radius:0 0 16px 16px;display:flex;flex-wrap:nowrap!important;align-items:center;gap:14px!important;box-shadow:0 10px 28px rgba(20,35,59,.18)}
.st-key-topnav>div{width:auto!important;flex:0 0 auto!important;min-width:0}
.st-key-topnav .st-key-navlinks{flex:1 1 0!important;width:100%!important;min-width:0!important}
.st-key-topnav .st-key-theme_tg{margin-left:auto!important;flex:0 0 auto!important}
.st-key-topnav>div:has(.st-key-navlinks){flex:1 1 0!important;width:100%!important;min-width:0!important}
.st-key-topnav>div:has(.st-key-theme_tg){margin-left:auto!important;flex:0 0 auto!important}
.brand{display:flex;align-items:center;gap:8px;color:@TEXT@;font-weight:700;font-size:16px;white-space:nowrap}.brand svg{color:@EMERALD@}
.st-key-navlinks{display:grid!important;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px!important;align-items:stretch;justify-content:stretch;width:100%;min-width:0}
.st-key-navlinks>div{flex:1 1 0!important;width:100%!important;min-width:0!important}
.st-key-navlinks [data-testid=stButton],.st-key-navlinks [data-testid=stButton] button{width:100%;min-width:0}
.st-key-navlinks [data-testid=stButton] button{display:flex;min-height:48px;border:1px solid transparent;border-radius:12px;background:transparent;color:@TEXT@;justify-content:center;align-items:center;gap:9px;padding:8px 9px;text-align:center;transition:background .16s,border-color .16s,transform .16s}
.st-key-navlinks [data-testid=stButton] button:hover{background:@PANEL2@;border-color:@BORDER@;transform:translateY(-1px)}
.st-key-navlinks [data-testid=stButton] button[kind=primary]{background:rgba(37,99,235,.11);border-color:rgba(37,99,235,.16);color:@EMERALD@;box-shadow:none}
.st-key-navlinks [data-testid=stButton] button p{font-size:12.5px;font-weight:650;color:@TEXT@!important;white-space:nowrap;text-align:center;line-height:1.15;margin:0}
.st-key-navlinks [data-testid=stButton] button[kind=primary] p{color:@EMERALD@!important}
@NAV_ICONS@
@media(max-width:1180px){.st-key-topnav{flex-wrap:wrap!important;justify-content:space-between}.st-key-topnav>div.st-key-navlinks{order:3;flex:1 1 100%!important}}
@media(max-width:680px){.st-key-navlinks{grid-template-columns:repeat(5,minmax(0,1fr));gap:2px!important}.st-key-navlinks [data-testid=stButton] button{flex-direction:column;gap:3px;padding:6px 2px}.st-key-navlinks [data-testid=stButton] button p{font-size:9px;white-space:normal}}
/* Compact Plotly controls; pan and wheel zoom work directly on each chart. */
.js-plotly-plot .modebar{display:flex!important;gap:3px;padding:4px 6px;border:1px solid @BORDER@;border-radius:999px;background:@PANEL2@;box-shadow:0 3px 10px rgba(20,35,59,.12);opacity:.72;transition:opacity .15s}
.js-plotly-plot:hover .modebar,.js-plotly-plot .modebar:focus-within{opacity:1}
.js-plotly-plot .modebar-btn{width:27px!important;height:27px!important;padding:5px!important;border-radius:50%!important;color:@MUTED@!important;transition:background .15s,color .15s,transform .15s}
.js-plotly-plot .modebar-btn:hover{background:@PANEL@!important;color:@EMERALD@!important;transform:scale(1.06)}
.js-plotly-plot .modebar-btn svg{fill:currentColor!important}
/* page */
.pagehead{margin:0 0 1.1rem}.pagehead h1{font-size:1.7rem;font-weight:700;margin:0;padding:0;color:@TEXT@}
.pagehead p{color:@MUTED@!important;margin:.25rem 0 0;font-size:.95rem}
.sect{font-size:.78rem;letter-spacing:.08em;text-transform:uppercase;color:@MUTED@;margin:1.6rem 0 .6rem;font-weight:600}
[class*=st-key-card-]{background:@PANEL@;border:1px solid @BORDER@;border-radius:12px;padding:1.1rem 1.2rem 1rem;margin-bottom:.9rem}
.ch{font-size:1.02rem;font-weight:600;color:@TEXT@;margin:0}.cd{font-size:.86rem;color:@MUTED@;margin:.2rem 0 .5rem;line-height:1.5}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px;margin-bottom:.9rem}
.kpi{background:@PANEL@;border:1px solid @BORDER@;border-radius:12px;padding:14px 16px;min-width:0}
.kpi .top{display:flex;align-items:center;justify-content:space-between;color:@MUTED@;font-size:.82rem;font-weight:500}
.kpi .top svg{color:@MUTED@;flex:none}
.kpi .who{display:flex;align-items:center;gap:10px;margin-top:8px}
.kpi .tk{font-size:1.45rem;font-weight:700;margin-top:8px;color:@TEXT@;overflow-wrap:anywhere}.kpi .who .tk{margin-top:0;line-height:1.1}
.kpi .who small.nm{display:block;color:@MUTED@;font-size:.72rem;font-weight:400;margin:2px 0 0;line-height:1.2}
.kpi .val{font-size:1.05rem;font-weight:600;margin-top:6px;font-variant-numeric:tabular-nums}.kpi small{color:@MUTED@;font-weight:400;font-size:.78rem;margin-left:4px}
.kpi .sub{color:@MUTED@;font-size:.78rem;margin-top:6px}
.kpi.a-green{background:rgba(16,185,129,.12);border-color:rgba(16,185,129,.45);border-left:4px solid #10B981}
.kpi.a-red{background:rgba(239,68,68,.11);border-color:rgba(239,68,68,.45);border-left:4px solid #EF4444}
.kpi.a-amber{background:rgba(245,158,11,.12);border-color:rgba(245,158,11,.45);border-left:4px solid #F59E0B}
.kpi.a-blue{background:rgba(59,130,246,.12);border-color:rgba(59,130,246,.45);border-left:4px solid #3B82F6}
.pos{color:@POS@}.neg{color:@NEG@}.neu{color:@TEXT@}
.note{font-size:.8rem;color:@MUTED@;line-height:1.6;margin:.2rem 0 1rem}.note b{color:@TEXT@}
.expl{font-size:.9rem;color:@TEXT@;line-height:1.7;margin:.2rem 0 1rem}.expl li{margin-bottom:4px}
.empty{margin-bottom:1rem;display:flex;flex-direction:column;align-items:center;text-align:center;gap:6px;padding:2.2rem 1rem;color:@MUTED@;background:@PANEL@;border:1px dashed @BORDER@;border-radius:12px}
.empty b{color:@TEXT@}
.msg{display:flex;gap:8px;align-items:flex-start;padding:10px 12px;border-radius:10px;font-size:.88rem;line-height:1.5;margin:.3rem 0 .6rem;border:1px solid}
.msg.warn{background:rgba(245,158,11,.12);border-color:rgba(245,158,11,.5);color:@TEXT@}
.msg.err{background:rgba(239,68,68,.12);border-color:rgba(239,68,68,.5);color:@TEXT@}
.msg.ok{background:rgba(16,185,129,.12);border-color:rgba(16,185,129,.5);color:@TEXT@}
.msg svg{flex:none;margin-top:2px}
.counter{display:inline-flex;align-items:center;gap:8px;font-weight:600;font-size:.95rem;color:@TEXT@;margin:.2rem 0 .3rem}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:.3rem 0 .8rem}
.chip{display:inline-flex;align-items:center;gap:8px;padding:4px 12px 4px 4px;border-radius:999px;background:@PANEL2@;border:1px solid @BORDER@;font-size:.85rem;font-weight:600;color:@TEXT@}
/* asset cards: ทั้งการ์ดคลิกได้ (ปุ่ม Streamlit โปร่งใสวางทับทั้งการ์ด) */
[class*=st-key-grid_]:is([data-testid=stVerticalBlock]),[class*=st-key-grid_]>[data-testid=stVerticalBlock]{display:grid!important;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px!important}
[class*=st-key-ac_],[class*=st-key-ac_]>[data-testid=stVerticalBlock]{position:relative;gap:0!important}
[class*=st-key-ac_] [data-testid=stElementContainer]:has(button){position:absolute;inset:0;z-index:3;margin:0;width:100%!important;height:100%}
[class*=st-key-ac_] [data-testid=stElementContainer]:has(button) button{width:100%;height:100%;min-height:0;opacity:0;cursor:pointer;padding:0}
[class*=st-key-ac_] [data-testid=stElementContainer]:has(button) [data-testid=stButton]{height:100%;width:100%}
[class*=st-key-ac_] [data-testid=stElementContainer]:has(button) :is(div,span){height:100%!important;width:100%!important}
[class*=st-key-ac_] button:focus-visible{opacity:.18;outline:2px solid @EMERALD@}
.ac{display:flex;align-items:center;gap:12px;padding:11px 12px;border:1px solid @BORDER@;border-radius:10px;background:@PANEL@;transition:border-color .15s,background .15s;min-height:68px}
[class*=st-key-ac_off_]:hover .ac,[class*=st-key-ac_on_]:hover .ac{border-color:@EMERALD@;background:rgba(16,185,129,.07)}
.ac .tx{min-width:0;flex:1}.ac .tx b{display:block;color:@TEXT@;font-size:.95rem;line-height:1.2}
.ac .tx span{display:block;color:@MUTED@;font-size:.74rem;line-height:1.3;margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ac .tx em{display:block;font-style:normal;color:@MUTED@;font-size:.72rem;margin-top:2px}
.ac .ck{flex:none;width:22px;height:22px;border-radius:50%;display:none;align-items:center;justify-content:center;background:@EMERALD@;color:@ONACC@}
[class*=st-key-ac_on_] .ac{border-color:@EMERALD@;background:rgba(16,185,129,.11);box-shadow:inset 0 0 0 1px @EMERALD@}
[class*=st-key-ac_on_] .ac .ck{display:inline-flex}
[class*=st-key-ac_lock_] .ac{opacity:.5}
[class*=st-key-ac_] [data-testid=stMarkdownContainer]{margin:0!important}
.ac{height:106px;box-sizing:border-box;overflow:hidden}
/* widgets */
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

div[data-baseweb=select]>div,div[data-baseweb=input]>div,[data-testid=stDateInput] div[data-baseweb=input],[data-testid=stNumberInput] div[data-baseweb=input]{background:@PANEL2@!important;border-color:@BORDER@!important;border-radius:8px}
div[data-baseweb=select] *,div[data-baseweb=input] input,input,textarea{color:@TEXT@!important;-webkit-text-fill-color:@TEXT@!important}
div[data-baseweb=select] svg,[data-testid=stNumberInput] button svg{fill:@MUTED@;color:@MUTED@}
[data-testid=stNumberInput] button{background:@PANEL2@!important;border-color:@BORDER@!important}
[data-baseweb=popover]>div,[data-baseweb=popover] [data-baseweb=menu],[data-baseweb=popover] ul,[data-baseweb=calendar],[data-baseweb=calendar] *{background:@PANEL@!important;color:@TEXT@!important}
[data-baseweb=popover] li:hover,[data-baseweb=popover] [role=option]:hover{background:@PANEL2@!important}
[data-baseweb=calendar] [aria-selected=true]{background:@EMERALD@!important;color:@ONACC@!important}
span[data-baseweb=tag]{background:@PANEL2@!important;color:@TEXT@!important}
.stButton>button[kind=secondary],.stButton>button[kind=tertiary]{background:@PANEL2@;border:1px solid @BORDER@;color:@TEXT@;border-radius:8px}
.stButton>button[kind=secondary] p{color:@TEXT@!important}
.stButton>button[kind=primary]{background:@EMERALD@;border:0;color:@ONACC@;font-weight:600;border-radius:8px}
.stButton>button[kind=primary] p{color:@ONACC@!important}
.stButton>button:disabled{opacity:.45;cursor:not-allowed}
[data-testid=stButtonGroup] button{background:@PANEL2@;border-color:@BORDER@;color:@TEXT@}
[data-testid=stButtonGroup] button p{color:@TEXT@!important}
[data-testid=stButtonGroup] button[aria-checked=true],[data-testid=stButtonGroup] button[aria-pressed=true],[data-testid=stButtonGroup] button[kind*=Active]{background:rgba(16,185,129,.2);border-color:@EMERALD@}
[data-testid=stAlert]{border-radius:10px}
[data-testid=stPlotlyChart]{min-height:120px}
[data-testid=stSpinner] *{color:@MUTED@!important}
.st-key-persist{display:none}
.hd{margin:.2rem 0 .4rem;font-weight:600;color:@TEXT@;font-size:1rem}
/* dashboard polish */
.block-container{padding-top:1rem;padding-bottom:3.5rem;max-width:1480px}
.stApp{background-image:radial-gradient(ellipse at 18% 0%,rgba(37,99,235,.07),transparent 38%)}
.block-container{padding-top:0!important}
.brand{font-size:17px;letter-spacing:-.02em}.brand svg{background:rgba(37,99,235,.12);box-sizing:content-box;padding:7px;border-radius:11px;color:@EMERALD@}
.pagehead{margin:0 0 1.25rem}.pagehead h1{font-size:2rem;letter-spacing:-.035em}.pagehead p{font-size:.92rem}
.sect{color:@EMERALD@;letter-spacing:.1em;margin:1.8rem 0 .75rem}
[class*=st-key-card-]{border-radius:16px;padding:1.25rem 1.35rem 1.1rem;box-shadow:0 5px 20px rgba(20,35,59,.045);transition:border-color .18s,box-shadow .18s}
[class*=st-key-card-]:hover{border-color:rgba(37,99,235,.35);box-shadow:0 8px 26px rgba(20,35,59,.075)}
.kpis{gap:14px}.kpi{border-radius:15px;padding:16px 18px;box-shadow:0 4px 16px rgba(20,35,59,.04);transition:transform .18s,box-shadow .18s}.kpi:hover{transform:translateY(-2px);box-shadow:0 9px 22px rgba(20,35,59,.09)}
.kpi .top{font-size:.78rem;letter-spacing:.01em}.kpi .tk{font-size:1.55rem;letter-spacing:-.035em}.kpi .val{font-size:1.15rem}
.kpi.a-green{background:linear-gradient(135deg,rgba(16,185,129,.11),@PANEL@ 72%);border-color:rgba(16,185,129,.3);border-left:3px solid #10B981}
.kpi.a-blue{background:linear-gradient(135deg,rgba(37,99,235,.12),@PANEL@ 72%);border-color:rgba(37,99,235,.27);border-left:3px solid @EMERALD@}
.kpi.a-amber{background:linear-gradient(135deg,rgba(244,183,64,.15),@PANEL@ 72%);border-color:rgba(217,154,22,.3);border-left:3px solid @AMBER@}
.kpi.a-red{background:linear-gradient(135deg,rgba(220,85,85,.11),@PANEL@ 72%);border-color:rgba(220,85,85,.28);border-left:3px solid @NEG@}
.chip{border-radius:11px;padding:5px 12px 5px 5px}.empty{border-radius:16px}
[data-testid=stDataFrame],[data-testid=stTable]{border:1px solid @BORDER@;border-radius:13px;overflow:hidden}
.stButton>button{transition:transform .15s,box-shadow .15s}.stButton>button[kind=primary]{background:linear-gradient(135deg,@EMERALD@,#3978E8);box-shadow:0 5px 14px rgba(37,99,235,.2)}
.stButton>button[kind=primary]:hover{box-shadow:0 8px 20px rgba(37,99,235,.28);transform:translateY(-1px)}
[data-testid=stPlotlyChart]{border-radius:12px;background:@PANEL@!important}
/* calendar: use theme-aware text and circular day cells */
[data-testid=stDateInput] [role=group],[data-testid=stDateInput] [role=spinbutton],[data-testid=stDateInput] [data-type=literal],[data-testid=stDateInput] input{color:@TEXT@!important;-webkit-text-fill-color:@TEXT@!important}
[data-testid=stDateInput] [role=group]{background:@PANEL2@!important;border:1px solid @BORDER@!important;border-radius:11px!important;min-height:44px}
.react-aria-Popover,[data-baseweb=calendar]{background:@PANEL@!important;color:@TEXT@!important;border:1px solid @BORDER@;border-radius:14px}
.react-aria-Popover [role=gridcell],.react-aria-Popover [role=gridcell] *,[data-baseweb=calendar] [role=gridcell],[data-baseweb=calendar] [role=gridcell] *,.react-aria-CalendarCell,.react-aria-CalendarGridCell{background:transparent!important;color:@TEXT@!important}
.react-aria-Popover [role=gridcell] button,[data-baseweb=calendar] [role=gridcell] button,[data-baseweb=calendar] button[aria-label],.react-aria-CalendarCell button,.react-aria-CalendarGridCell button{width:36px;height:36px;min-width:36px;padding:0!important;border-radius:50%!important;background:transparent!important;border:0!important;display:inline-flex;align-items:center;justify-content:center}
.react-aria-Popover [role=gridcell] button:hover,[data-baseweb=calendar] [role=gridcell] button:hover{background:@PANEL2@!important;border-radius:50%!important}
.react-aria-Popover [role=gridcell][aria-selected=true],.react-aria-Popover [role=gridcell] button[aria-selected=true],.react-aria-Popover [role=gridcell] button[aria-pressed=true],[data-baseweb=calendar] [aria-selected=true],.react-aria-CalendarCell[data-selected],.react-aria-CalendarCell[data-selection-start],.react-aria-CalendarCell[data-selection-end],.react-aria-CalendarGridCell[data-selected],.react-aria-CalendarGridCell[data-selection-start],.react-aria-CalendarGridCell[data-selection-end]{background:@EMERALD@!important;color:@ONACC@!important;border-radius:50%!important}
.react-aria-Popover [role=gridcell][aria-selected=true] *,[data-baseweb=calendar] [aria-selected=true] *{color:@ONACC@!important;-webkit-text-fill-color:@ONACC@!important}
.react-aria-Popover button,.react-aria-Popover [role=option]{color:@TEXT@!important}
.react-aria-Popover [role=listbox] [role=option],.react-aria-Popover [role=listbox] [role=option] *,.react-aria-Popover [role=listbox] button{color:@TEXT@!important;-webkit-text-fill-color:@TEXT@!important;opacity:1!important}
.react-aria-Popover [role=listbox] [role=option]:hover,.react-aria-Popover [role=listbox] button:hover{background:@PANEL2@!important}
.react-aria-Popover [role=listbox] [role=option][aria-selected=true],.react-aria-Popover [role=listbox] button[aria-pressed=true]{background:@EMERALD@!important;color:@ONACC@!important;-webkit-text-fill-color:@ONACC@!important;border-radius:8px}
.react-aria-Popover [role=listbox] [aria-disabled=true],.react-aria-Popover [role=listbox] button:disabled{color:@MUTED@!important;-webkit-text-fill-color:@MUTED@!important;opacity:1!important}
.react-aria-Popover [aria-disabled=true],.react-aria-Popover button:disabled{color:@MUTED@!important;-webkit-text-fill-color:@MUTED@!important;opacity:1!important}
/* select/date preset menus are portaled outside their widget; force readable theme colors */
[role=listbox],[role=menu],[data-testid=stSelectboxVirtualDropdown],[data-baseweb=menu]{background:@PANEL@!important;color:@TEXT@!important}
[role=listbox] [role=option],[role=listbox] [role=option] *,[role=menu] [role=menuitem],[role=menu] [role=menuitem] *,[data-testid=stSelectboxVirtualDropdown] *,[data-baseweb=menu] li,[data-baseweb=menu] li *{color:@TEXT@!important;-webkit-text-fill-color:@TEXT@!important;opacity:1!important}
[role=listbox] [role=option]:hover,[role=listbox] [role=option][aria-selected=true],[role=menu] [role=menuitem]:hover,[data-testid=stSelectboxVirtualDropdown] [role=option]:hover,[data-testid=stSelectboxVirtualDropdown] [aria-selected=true],[data-baseweb=menu] li:hover{background:@PANEL2@!important}
[role=listbox] [role=option][aria-disabled=true],[role=menu] [aria-disabled=true]{color:@MUTED@!important;-webkit-text-fill-color:@MUTED@!important}
@media(max-width:768px){.block-container{padding:0 .9rem 2rem}.st-key-topnav{padding:8px clamp(12px,4vw,32px)}.pagehead h1{font-size:1.65rem}}
'''
    for k, v in p.items(): s = s.replace(f'@{k}@', v)
    s = s.replace('@FONT@', FONT).replace('@SCHEME@', theme()).replace('@NAV_ICONS@', nav_icons)
    st.markdown('<style>@import url("https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=IBM+Plex+Sans+Thai:wght@400;500;600&display=swap");' + s + '</style>', unsafe_allow_html=True)

def _persist():
    """จำธีมที่เลือกไว้ใน localStorage ของเบราว์เซอร์; เข้าครั้งแรกที่ยังไม่ได้ระบุธีมจะอ่านค่าที่จำไว้แล้วรีโหลด 1 ครั้งผ่าน ?theme="""
    ex = 'true' if st.session_state.get('theme_explicit') else 'false'
    with st.container(key='persist'): st.iframe(f'''<script>(function(){{var t="{theme()}",ex={ex};try{{var P=window.parent;
if(ex){{P.localStorage.setItem("po_theme",t)}}else{{var s=P.localStorage.getItem("po_theme");
if(s&&s!==t&&(s==="dark"||s==="light")){{var u=new URL(P.location.href);u.searchParams.set("theme",s);P.location.replace(u.toString())}}}}}}catch(e){{}}}})()</script>''', height=1)

def begin():
    ss = st.session_state; ss['_n'] = 0
    if 'theme' not in ss:
        q = st.query_params.get('theme'); ss['theme'] = q if q in PAL else 'dark'; ss['theme_explicit'] = q in PAL
    css(); _persist()

def _flip():
    ss = st.session_state; ss['theme'] = 'light' if ss.get('theme_tg') else 'dark'; ss['theme_explicit'] = True; st.query_params['theme'] = ss['theme']

def top_nav():
    page = st.session_state.get('nav', 'Overview')
    with st.container(key='topnav', horizontal=True, vertical_alignment='center'):
        st.markdown(f'<div class=brand>{svg("trending-up",22,2.2)}Port Optimizer</div>', unsafe_allow_html=True, width='content')
        with st.container(key='navlinks', horizontal=True, vertical_alignment='center'):
            for i, (name, _) in enumerate(NAV):
                with st.container(key=f'navitem-{i}'):
                    if st.button(name, key=f'nav_btn_{i}', type='primary' if page == name else 'tertiary', width='stretch'):
                        st.session_state['nav'] = name
                        st.rerun()
        st.toggle('Light mode', value=theme() == 'light', key='theme_tg', on_change=_flip)
    return st.session_state.get('nav', 'Overview')

# ---------- layout helpers ----------
def page_head(title, sub=''): st.markdown(f'<div class=pagehead><h1>{title}</h1><p>{sub}</p></div>', unsafe_allow_html=True)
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

def cards(items):
    """item = (name, value) | dict(name,value,icon,ticker,unit,sub,tone,accent) ; tone: pos|neg ; accent: green|red|amber|blue ; ถ้า ticker เป็นสินทรัพย์จะแสดงโลโก้/ชื่อ"""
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
    st.markdown(f'<div class=kpis>{h}</div>', unsafe_allow_html=True)

def chart(f, title, x, y, desc, height=None, top=None, **kw):
    p = pal()
    f.update_layout(template=f'port_{theme()}', paper_bgcolor=p['PANEL'], plot_bgcolor=p['PANEL'], font=dict(family=FONT, color=p['TEXT']), dragmode='pan',
                    xaxis_title=x, yaxis_title=y, xaxis=dict(tickfont=dict(color=p['TEXT']), title=dict(font=dict(color=p['MUTED']))),
                    yaxis=dict(tickfont=dict(color=p['TEXT']), title=dict(font=dict(color=p['MUTED']))), title=None, legend_title_text='',
                    legend=dict(font=dict(color=p['TEXT'])), showlegend=(len(f.data) > 1) or any(t.type == 'pie' for t in f.data))
    f.update_traces(textfont_color=p['TEXT'], selector=dict(type='scatter'))
    if height: f.update_layout(height=height)
    with card():
        head(title, desc)
        if top: top()
        return st.plotly_chart(f, width='stretch', theme=None, config=CFG, **kw)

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
        if cur: st.markdown('<div class=chips>' + ''.join(f'<span class=chip>{AS.badge(s,26)}{html.escape(s)}</span>' for s in cur) + '</div>', unsafe_allow_html=True)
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
                x = (info or {}).get(s, '')
                st.markdown(f'<div class=ac>{AS.badge(s,42)}<div class=tx><b>{html.escape(s)}</b><span>{html.escape(AS.name(s))}</span><em>{html.escape(AS.kind(s))}{" · "+html.escape(x) if x else ""}</em></div><span class=ck>{svg("check",14,3)}</span></div>', unsafe_allow_html=True)
                st.button('ยกเลิกการเลือก' if on else 'เลือก', key=f'b_{key}_{s}', on_click=tog, args=(s,), help=f'{s} · {AS.name(s)}' + (f' — เลือกครบ {hi} ตัวแล้ว' if state == 'lock' else ''))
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
.w{{overflow:auto;max-height:100vh;border:1px solid {p["BORDER"]};border-radius:8px;background-color:{p["PANEL"]}}}table{{border-collapse:collapse;width:100%;background-color:{p["PANEL"]}}}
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
    f = go.Figure(go.Pie(labels=list(w.index), values=list(pc), sort=False, direction='clockwise', hole=.5, marker=dict(colors=pie_colors(w.index), line=dict(color=p['PANEL'], width=2)),
        customdata=[AS.name(s) for s in w.index], texttemplate='%{label}<br>%{value:.1f}%', textposition=['inside' if v >= 7 else 'outside' for v in pc],
        textfont=dict(color=['#FFFFFF' if v >= 7 else p['TEXT'] for v in pc], size=11), insidetextorientation='horizontal',
        hovertemplate='<b>%{label}</b> · %{customdata}<br>Allocation: %{value:.2f}%<extra></extra>'))
    f.update_layout(template=f'port_{theme()}', paper_bgcolor=p['PANEL'], plot_bgcolor=p['PANEL'], font=dict(family=FONT, color=p['TEXT']),
                    height=height, showlegend=True, margin=dict(l=8, r=8, t=24, b=8),
                    legend=dict(orientation='h', yanchor='top', y=-.02, xanchor='center', x=.5, font=dict(size=11, color=p['TEXT'])))
    return f
