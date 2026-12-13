"""ข้อมูลระบุตัวตนของสินทรัพย์ (ชื่อ ประเภท สี โลโก้) ใช้ร่วมกันทุกหน้า ไม่มีการคำนวณทางการเงิน
- โลโก้: ใช้เฉพาะเครื่องหมายแบรนด์จริงจาก simple-icons (CC0) ที่มีในแพ็กเกจ: Apple, NVIDIA, Alphabet(Google), Meta, Broadcom และไฟล์ PNG ที่ผู้ใช้จัดให้: Microsoft, Amazon, J&J, TSMC
  สินทรัพย์อื่นไม่มีโลโก้ที่ตรงกับผลิตภัณฑ์ในแหล่งที่เข้าถึงได้ จึงใช้ placeholder แสดง ticker (ไม่สุ่มภาพมาแทน)
- สีประจำสินทรัพย์คงที่ตามลำดับใน ORDER จึงเหมือนกันทุกหน้า/ทุกกราฟ (พาเลตต์ใช้เฉพาะโทนน้ำเงิน เขียว เหลือง เทา)"""
import base64, html
from pathlib import Path
LOGO_DIR = Path(__file__).resolve().parent.parent / 'assets' / 'logos'
US, ETF, TH = 'หุ้นสหรัฐ', 'ETF พันธบัตรสหรัฐ', 'กองทุนไทย'
# symbol: (ชื่อเต็ม, ประเภท, ไฟล์โลโก้, สีแบรนด์ของโลโก้)
INFO = {
 'MSFT': ('Microsoft Corporation', US, 'microsoft', None), 'AAPL': ('Apple Inc.', US, 'apple', '#1D1D1F'),
 'NVDA': ('NVIDIA Corporation', US, 'nvidia', '#76B900'), 'GOOGL': ('Alphabet Inc. (Class A)', US, 'google', '#4285F4'),
 'AMZN': ('Amazon.com, Inc.', US, 'amazon', None), 'META': ('Meta Platforms, Inc.', US, 'meta', '#0467DF'),
 'TSM': ('Taiwan Semiconductor Manufacturing (ADR)', US, 'tsm', None), 'AVGO': ('Broadcom Inc.', US, 'broadcom', '#E31837'),
 'JNJ': ('Johnson & Johnson', US, 'jnj', None), 'SHV': ('iShares Short Treasury Bond ETF', ETF, None, None),
 'TLT': ('iShares 20+ Year Treasury Bond ETF', ETF, None, None),
 'SCB_SP500': ('กองทุน SCB_SP500 (ดัชนี S&P 500)', TH, None, None), 'SCB_SET50': ('กองทุน SCB_SET50 (ดัชนี SET50)', TH, None, None),
 'KT_GOLD': ('กองทุน KT_GOLD (ทองคำ)', TH, None, None), 'KT_PIF_A': ('กองทุน KT_PIF_A', TH, None, None),
 'KT_GEQ_A': ('กองทุน KT_GEQ_A', TH, None, None), 'KT_BOND': ('กองทุน KT_BOND (ตราสารหนี้)', TH, None, None),
 'PVDKTFIX_1Y3Y': ('กองทุน PVDKTFIX_1Y3Y', TH, None, None), 'PVDKTSS': ('กองทุน PVDKTSS', TH, None, None)}
ORDER = list(INFO)
PALETTE = ['#2563EB', '#111827', '#16A34A', '#38BDF8', '#F5B82E', '#1E3A8A', '#34D399', '#94A3B8', '#A16207', '#93C5FD',\
           '#166534', '#FACC15', '#0369A1', '#CA8A04', '#86EFAC', '#64748B', '#0D9488', '#6B8DB5', '#FDE047']  # โทนน้ำเงิน เขียว เหลือง เทา เท่านั้น
COLORS = dict(zip(ORDER, PALETTE))
def name(s): return INFO[s][0] if s in INFO else s
def kind(s): return INFO[s][1] if s in INFO else '-'
def color(s):
    """สีประจำสินทรัพย์ — สินทรัพย์เดียวกันได้สีเดียวกันทุกกราฟ; ตัวที่ไม่รู้จักได้สีเทา"""
    return COLORS.get(s, '#94A3B8')
def has_logo(s): return s in INFO and INFO[s][2] is not None and any((LOGO_DIR / f'{INFO[s][2]}.{e}').exists() for e in ('png', 'svg'))
def _uri(s):
    f, c = INFO[s][2], INFO[s][3]
    png = LOGO_DIR / f'{f}.png'  # ไฟล์โลโก้สีจริงมาก่อน SVG สีเดียว
    if png.exists(): return 'data:image/png;base64,' + base64.b64encode(png.read_bytes()).decode()
    svg = (LOGO_DIR / f'{f}.svg').read_text().replace('<svg ', f'<svg fill="{c}" ', 1)
    return 'data:image/svg+xml;base64,' + base64.b64encode(svg.encode()).decode()
def badge(s, size=40):
    """โลโก้บนแผ่นสีขาวขนาดคงที่; ถ้าไม่มีโลโก้ → placeholder ตัวอักษร ticker (ไม่ทำให้ layout พัง)"""
    base = f'width:{size}px;height:{size}px;border-radius:{max(6, size // 5)}px;flex:none;display:inline-flex;align-items:center;justify-content:center;overflow:hidden;'
    if has_logo(s):
        k = .82 if (LOGO_DIR / f'{INFO[s][2]}.png').exists() else .62
        return f'<span class="ab" style="{base}background:#fff;border:1px solid rgba(128,140,160,.35)"><img alt="{html.escape(s)}" src="{_uri(s)}" style="width:{int(size * k)}px;height:{int(size * k)}px;object-fit:contain"></span>'
    t = s.replace('_', ' ')[:4].strip() if len(s) > 5 else s
    return f'<span class="ab ph" style="{base}background:{color(s)}26;border:1px solid {color(s)}80;color:{color(s)};font-weight:700;font-size:{max(9, int(size * (.30 if len(t) > 3 else .36)))}px;letter-spacing:.02em" title="{html.escape(s)}">{html.escape(t)}</span>'