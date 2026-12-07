"""Interactive CLI and HTML/chart viewer for the 14-asset portfolio dataset."""

from __future__ import annotations

import argparse
import json
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from report_figures import generate_all_figures
except ImportError:
    from src.report_figures import generate_all_figures


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DAILY_DIR = PROJECT_ROOT / "data" / "processed" / "daily"
QUARTERLY_DIR = PROJECT_ROOT / "data" / "processed" / "quarterly"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

ASSET_ORDER = [
    "MSFT", "AAPL", "NVDA", "GOOGL", "AMZN", "META", "TSM", "AVGO",
    "JNJ", "SHV", "TLT", "SCB_SP500", "SCB_SET50", "KT_GOLD",
]

ASSET_GROUPS = {
    "MSFT": "US Tech",
    "AAPL": "US Tech",
    "NVDA": "US Tech",
    "GOOGL": "US Tech",
    "AMZN": "US Tech",
    "META": "US Tech",
    "TSM": "Semis/Tech",
    "AVGO": "Semis/Tech",
    "JNJ": "US Healthcare",
    "SHV": "US Short Bond",
    "TLT": "US Long Bond",
    "SCB_SP500": "Thai Fund (US Eq)",
    "SCB_SET50": "Thai Fund (TH Eq)",
    "KT_GOLD": "Thai Fund (Gold)",
}


def load_datasets() -> dict:
    """Load processed daily/quarterly CSV files into a dictionary."""
    if not QUARTERLY_DIR.exists():
        raise FileNotFoundError(
            f"Processed data not found in {QUARTERLY_DIR}. Run src/prepare_data.py first."
        )

    def read_ts(path: Path) -> pd.DataFrame:
        return pd.read_csv(path, parse_dates=["Date"]).set_index("Date").sort_index()

    return {
        "metadata": pd.read_csv(DAILY_DIR / "asset_metadata.csv"),
        "summary": pd.read_csv(QUARTERLY_DIR / "summary_stats_quarterly.csv"),
        "fx_daily": read_ts(DAILY_DIR / "fx_usdthb_daily.csv")["USDTHB"],
        "fx_quarterly": read_ts(QUARTERLY_DIR / "fx_usdthb_quarterly.csv")["USDTHB"],
        "prices_daily": {
            "thb": read_ts(DAILY_DIR / "prices_daily_thb.csv"),
            "usd": read_ts(DAILY_DIR / "prices_daily_usd.csv"),
            "local": read_ts(DAILY_DIR / "prices_daily_local.csv"),
        },
        "prices_quarterly": {
            "thb": read_ts(QUARTERLY_DIR / "prices_quarterly_thb.csv"),
            "usd": read_ts(QUARTERLY_DIR / "prices_quarterly_usd.csv"),
            "local": read_ts(QUARTERLY_DIR / "prices_quarterly_local.csv"),
        },
        "returns_quarterly": {
            "thb": read_ts(QUARTERLY_DIR / "returns_quarterly_thb.csv"),
            "usd": read_ts(QUARTERLY_DIR / "returns_quarterly_usd.csv"),
            "local": read_ts(QUARTERLY_DIR / "returns_quarterly_local.csv"),
        },
    }


def build_overview_table(data: dict, currency: str) -> pd.DataFrame:
    """Build a combined readable summary table for all 14 assets in a currency."""
    meta = data["metadata"].set_index("asset")
    prices_q = data["prices_quarterly"][currency]
    returns_q = data["returns_quarterly"][currency]

    rows = []
    for asset in ASSET_ORDER:
        p = prices_q[asset].dropna()
        r = returns_q[asset].dropna()
        cum = (1.0 + r).cumprod()
        total_ret = (p.iloc[-1] / p.iloc[0] - 1.0) * 100.0
        cagr = (cum.iloc[-1] ** (4.0 / len(r)) - 1.0) * 100.0
        ann_mean = r.mean() * 4.0 * 100.0
        ann_vol = r.std(ddof=1) * np.sqrt(4.0) * 100.0
        sharpe = ann_mean / ann_vol if ann_vol > 0 else np.nan
        max_dd = ((cum / cum.cummax()) - 1.0).min() * 100.0

        rows.append(
            {
                "Asset": asset,
                "Group": ASSET_GROUPS.get(asset, "-"),
                "Native": meta.loc[asset, "native_currency"],
                "StartPrice": round(float(p.iloc[0]), 2),
                "EndPrice": round(float(p.iloc[-1]), 2),
                "TotalRet%": round(float(total_ret), 1),
                "CAGR%": round(float(cagr), 2),
                "Vol%": round(float(ann_vol), 2),
                "Sharpe": round(float(sharpe), 2),
                "MaxDD%": round(float(max_dd), 2),
                "BestQ%": round(float(r.max() * 100.0), 1),
                "WorstQ%": round(float(r.min() * 100.0), 1),
            }
        )
    return pd.DataFrame(rows)


def print_overview(data: dict, currency: str) -> None:
    """Print the 14-asset summary table to terminal."""
    currencies = ["thb", "usd"] if currency == "both" else [currency]
    fx_q = data["fx_quarterly"]
    print("=" * 106)
    print(
        f"14-ASSET PORTFOLIO DATA OVERVIEW | "
        f"Range: {fx_q.index[0].date()} -> {fx_q.index[-1].date()} (40 quarters) | "
        f"USD/THB: {fx_q.iloc[0]:.2f} -> {fx_q.iloc[-1]:.2f}"
    )
    print("=" * 106)

    for cur in currencies:
        df = build_overview_table(data, cur).sort_values("CAGR%", ascending=False)
        print(f"\n[{cur.upper()} BASIS] (sorted by CAGR% desc)")
        print(df.to_string(index=False))


def print_asset_detail(data: dict, asset: str, currency: str) -> None:
    """Print detailed stats and full 40-quarter history for a single asset."""
    ticker = asset.upper()
    if ticker not in ASSET_ORDER:
        raise ValueError(f"Unknown asset '{asset}'. Available: {', '.join(ASSET_ORDER)}")

    cur = "thb" if currency == "both" else currency
    meta = data["metadata"].set_index("asset").loc[ticker]
    p_d = data["prices_daily"][cur][ticker]
    p_q = data["prices_quarterly"][cur][ticker]
    r_q = data["returns_quarterly"][cur][ticker]

    overview = build_overview_table(data, cur).set_index("Asset").loc[ticker]
    best_q_date = r_q.idxmax().date()
    worst_q_date = r_q.idxmin().date()

    print("=" * 72)
    print(f"ASSET DETAIL: {ticker} ({ASSET_GROUPS.get(ticker, '-')}) | Currency: {cur.upper()} (Native: {meta['native_currency']})")
    print("=" * 72)
    print(f"Daily rows     : {int(meta['daily_rows'])} ({meta['start_date']} -> {meta['end_date']})")
    print(f"Price range    : Start {p_q.iloc[0]:,.2f} | End {p_q.iloc[-1]:,.2f} | Min {p_d.min():,.2f} | Max {p_d.max():,.2f}")
    print(
        f"Performance    : Total {overview['TotalRet%']:+.1f}% | CAGR {overview['CAGR%']:+.2f}% | "
        f"Vol {overview['Vol%']:.2f}% | Sharpe {overview['Sharpe']:.2f} | MaxDD {overview['MaxDD%']:.2f}%"
    )
    print(f"Best quarter   : {r_q.max() * 100:+.2f}% ({best_q_date})")
    print(f"Worst quarter  : {r_q.min() * 100:+.2f}% ({worst_q_date})")
    print("\nQuarterly Prices & Returns:")

    hist = pd.DataFrame(
        {
            "Date": p_q.index.strftime("%Y-%m-%d"),
            f"Price_{cur.upper()}": p_q.round(2).values,
            "Q_Return_%": (r_q.reindex(p_q.index) * 100.0).round(2).values,
        }
    )
    hist["Q_Return_%"] = hist["Q_Return_%"].map(lambda v: "-" if pd.isna(v) else f"{v:+.2f}%")
    print(hist.to_string(index=False))


def print_correlation(data: dict, currency: str) -> None:
    """Print the 14x14 quarterly return correlation matrix."""
    cur = "thb" if currency == "both" else currency
    corr = data["returns_quarterly"][cur][ASSET_ORDER].corr().round(2)
    print(f"\n[{cur.upper()} QUARTERLY RETURN CORRELATION MATRIX]")
    with pd.option_context("display.width", 160, "display.max_columns", 20):
        print(corr.to_string())


def print_tail_table(data: dict, currency: str, freq: str, tail: int, kind: str) -> None:
    """Print the last N rows of prices or returns."""
    cur = "thb" if currency == "both" else currency
    if freq == "daily":
        df = data["prices_daily"][cur][ASSET_ORDER].tail(tail).round(2)
        title = f"DAILY PRICES ({cur.upper()}) - LAST {tail} ROWS"
    else:
        if kind == "returns":
            df = (data["returns_quarterly"][cur][ASSET_ORDER].tail(tail) * 100.0).round(2)
            title = f"QUARTERLY RETURNS % ({cur.upper()}) - LAST {tail} QUARTERS"
        else:
            df = data["prices_quarterly"][cur][ASSET_ORDER].tail(tail).round(2)
            title = f"QUARTERLY PRICES ({cur.upper()}) - LAST {tail} QUARTERS"

    print(f"\n[{title}]")
    with pd.option_context("display.width", 180, "display.max_columns", 20):
        print(df.to_string())


def generate_figures(data: dict, currency: str, show: bool = False) -> list[Path]:
    """Generate comprehensive formula-annotated PNG charts in reports/figures/."""
    return generate_all_figures(data, FIGURES_DIR, currency=currency, show=show)


def generate_html_dashboard(data: dict) -> Path:
    """Generate a self-contained offline interactive HTML viewer in reports/."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPORTS_DIR / "assets_dashboard.html"

    payload = {
        "assets": ASSET_ORDER,
        "groups": ASSET_GROUPS,
        "dates_q": [d.strftime("%Y-%m-%d") for d in data["prices_quarterly"]["thb"].index],
        "dates_ret": [d.strftime("%Y-%m-%d") for d in data["returns_quarterly"]["thb"].index],
        "fx_q": [round(float(v), 3) for v in data["fx_quarterly"].values],
        "currencies": {},
    }

    for cur in ("thb", "usd", "local"):
        overview = build_overview_table(data, cur).to_dict(orient="records")
        p_q = data["prices_quarterly"][cur]
        r_q = data["returns_quarterly"][cur]
        corr = r_q[ASSET_ORDER].corr().round(2)
        payload["currencies"][cur] = {
            "overview": overview,
            "prices_q": {a: [round(float(v), 4) for v in p_q[a].values] for a in ASSET_ORDER},
            "returns_q": {a: [round(float(v) * 100.0, 2) for v in r_q[a].values] for a in ASSET_ORDER},
            "corr": corr.values.tolist(),
        }

    data_json = json.dumps(payload, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>14-Asset Portfolio Data Viewer</title>
<style>
  :root {{
    --bg: #0f172a; --card: #1e293b; --card2: #243247; --text: #f1f5f9;
    --muted: #94a3b8; --border: #334155; --accent: #38bdf8;
    --green: #22c55e; --red: #ef4444; --amber: #f59e0b;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5;
  }}
  header {{
    padding: 18px 28px; border-bottom: 1px solid var(--border);
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
    background: #0b1222; position: sticky; top: 0; z-index: 20;
  }}
  header h1 {{ margin: 0; font-size: 1.25rem; }}
  header .sub {{ color: var(--muted); font-size: 0.85rem; }}
  .controls {{ display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }}
  .btn {{
    background: var(--card); color: var(--text); border: 1px solid var(--border);
    padding: 7px 14px; border-radius: 8px; cursor: pointer; font-size: 0.88rem;
  }}
  .btn.active {{ background: var(--accent); color: #0b1222; border-color: var(--accent); font-weight: 700; }}
  select, input {{
    background: var(--card); color: var(--text); border: 1px solid var(--border);
    padding: 7px 12px; border-radius: 8px; font-size: 0.9rem;
  }}
  main {{ max-width: 1380px; margin: 0 auto; padding: 22px; display: grid; gap: 22px; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; }}
  .card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px;
  }}
  .card .label {{ color: var(--muted); font-size: 0.8rem; }}
  .card .value {{ font-size: 1.45rem; font-weight: 700; margin-top: 4px; }}
  .panel {{
    background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 18px;
    overflow-x: auto;
  }}
  .panel-head {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    gap: 10px; margin-bottom: 14px;
  }}
  .panel-head h2 {{ margin: 0; font-size: 1.05rem; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
  th, td {{ padding: 9px 10px; border-bottom: 1px solid var(--border); text-align: right; white-space: nowrap; }}
  th {{ color: var(--muted); font-weight: 600; cursor: pointer; user-select: none; background: var(--card2); }}
  th:first-child, td:first-child, th:nth-child(2), td:nth-child(2), th:nth-child(3), td:nth-child(3) {{ text-align: left; }}
  tr:hover td {{ background: rgba(56, 189, 248, 0.08); cursor: pointer; }}
  tr.selected td {{ background: rgba(56, 189, 248, 0.16); }}
  .pos {{ color: var(--green); font-weight: 600; }}
  .neg {{ color: var(--red); font-weight: 600; }}
  .badge {{
    display: inline-block; padding: 2px 7px; border-radius: 99px; font-size: 0.74rem; font-weight: 600;
    background: #334155; color: #e2e8f0;
  }}
  .badge.usd {{ background: rgba(56, 189, 248, 0.2); color: #7dd3fc; }}
  .badge.thb {{ background: rgba(245, 158, 11, 0.2); color: #fcd34d; }}
  .grid-2 {{ display: grid; grid-template-columns: 1.3fr 1fr; gap: 18px; }}
  @media (max-width: 980px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
  canvas {{ width: 100%; height: 320px; display: block; background: #0f172a; border-radius: 8px; }}
  .corr-table td, .corr-table th {{ text-align: center; padding: 5px 4px; font-size: 0.75rem; }}
  .scroll-box {{ max-height: 460px; overflow-y: auto; }}
  .pill-bar {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }}
  .pill {{
    display: inline-flex; align-items: center; gap: 6px;
    padding: 4px 10px; border-radius: 99px; font-size: 0.78rem; cursor: pointer;
    border: 1px solid var(--border); background: #0f172a; color: var(--muted);
    user-select: none;
  }}
  .pill.on {{ color: var(--text); border-color: var(--accent); background: rgba(56, 189, 248, 0.14); }}
  .dot {{ width: 9px; height: 9px; border-radius: 50%; display: inline-block; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>14-Asset Portfolio Data Viewer</h1>
    <div class="sub">ช่วงข้อมูล 2016-12-01 → 2026-11-30 (40 ไตรมาส / 2,596 วัน) | คลิกที่แถวหรือเลือกสินทรัพย์เพื่อดูรายละเอียด</div>
  </div>
  <div class="controls">
    <span class="sub">สกุลเงิน:</span>
    <button class="btn active" data-cur="thb" onclick="setCurrency('thb')">THB</button>
    <button class="btn" data-cur="usd" onclick="setCurrency('usd')">USD</button>
    <button class="btn" data-cur="local" onclick="setCurrency('local')">Local</button>
  </div>
</header>

<main>
  <section class="cards" id="kpiCards"></section>

  <section class="panel">
    <div class="panel-head">
      <h2>เปรียบเทียบการเติบโตสะสม 14 สินทรัพย์ (Base = 100)</h2>
      <div class="controls">
        <button class="btn active" id="scaleLogBtn" onclick="setScale('log')">Log Scale</button>
        <button class="btn" id="scaleLinBtn" onclick="setScale('linear')">Linear Scale</button>
        <button class="btn" onclick="toggleAllCompare(true)">เลือกทั้งหมด</button>
        <button class="btn" onclick="toggleAllCompare(false)">ล้าง</button>
      </div>
    </div>
    <div class="pill-bar" id="comparePills"></div>
    <canvas id="compareCanvas" width="1280" height="340" style="height:340px"></canvas>
  </section>

  <section class="panel">
    <div class="panel-head">
      <h2>ตารางสรุปสินทรัพย์ทั้ง 14 ตัว (คลิกหัวคอลัมน์เพื่อเรียงลำดับ / คลิกแถวเพื่อเจาะลึก)</h2>
      <input id="searchBox" type="text" placeholder="ค้นหาชื่อหุ้น หรือ กลุ่ม..." oninput="renderTable()" />
    </div>
    <table>
      <thead>
        <tr>
          <th onclick="sortBy('Asset')">Asset</th>
          <th onclick="sortBy('Group')">Group</th>
          <th onclick="sortBy('Native')">Native</th>
          <th onclick="sortBy('StartPrice')">Start</th>
          <th onclick="sortBy('EndPrice')">End</th>
          <th onclick="sortBy('TotalRet%')">Total Return</th>
          <th onclick="sortBy('CAGR%')">CAGR</th>
          <th onclick="sortBy('Vol%')">Ann. Vol</th>
          <th onclick="sortBy('Sharpe')">Sharpe</th>
          <th onclick="sortBy('MaxDD%')">Max DD</th>
          <th onclick="sortBy('BestQ%')">Best Q</th>
          <th onclick="sortBy('WorstQ%')">Worst Q</th>
        </tr>
      </thead>
      <tbody id="summaryBody"></tbody>
    </table>
  </section>

  <section class="grid-2">
    <div class="panel">
      <div class="panel-head">
        <h2 id="assetChartTitle">กราฟราคา & ผลตอบแทนรายไตรมาส</h2>
        <div class="controls">
          <button class="btn active" id="freqQBtn" onclick="setFreq('quarterly')">รายไตรมาส (40)</button>
          <button class="btn" id="freqDBtn" onclick="setFreq('daily')">รายวัน (2,596)</button>
          <select id="assetSelect" onchange="selectAsset(this.value)"></select>
        </div>
      </div>
      <canvas id="priceCanvas" width="760" height="300" style="height:300px"></canvas>
      <div style="height: 12px"></div>
      <canvas id="retCanvas" width="760" height="200" style="height:200px"></canvas>
    </div>

    <div class="panel">
      <div class="panel-head">
        <h2 id="assetTableTitle">ประวัติรายไตรมาส (40 ไตรมาส)</h2>
      </div>
      <div class="scroll-box">
        <table>
          <thead>
            <tr id="assetTableHead"><th>Date</th><th>Price</th><th>Q Return %</th><th>USD/THB</th></tr>
          </thead>
          <tbody id="assetDetailBody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section class="panel">
    <div class="panel-head">
      <h2>Correlation Matrix (ผลตอบแทนรายไตรมาส)</h2>
    </div>
    <table class="corr-table" id="corrTable"></table>
  </section>
</main>

<script>
const DATA = {data_json};
const PALETTE = [
  '#38bdf8', '#f59e0b', '#fb7185', '#34d399', '#a78bfa', '#f97316', '#22d3ee',
  '#facc15', '#818cf8', '#94a3b8', '#e879f9', '#4ade80', '#f43f5e', '#cbd5e1'
];
let currentCur = 'thb';
let currentAsset = 'NVDA';
let currentFreq = 'quarterly';
let compareScale = 'log';
let compareSelected = new Set(['NVDA', 'AVGO', 'MSFT', 'AAPL', 'SCB_SP500', 'SCB_SET50', 'KT_GOLD', 'SHV']);
let sortKey = 'CAGR%';
let sortAsc = false;
const dailyCache = {{}};

function init() {{
  const sel = document.getElementById('assetSelect');
  DATA.assets.forEach(a => {{
    const opt = document.createElement('option');
    opt.value = a;
    opt.textContent = `${{a}} (${{DATA.groups[a]}})`;
    sel.appendChild(opt);
  }});
  sel.value = currentAsset;
  renderComparePills();
  renderAll();
}}

function renderComparePills() {{
  const bar = document.getElementById('comparePills');
  bar.innerHTML = DATA.assets.map((a, idx) => {{
    const on = compareSelected.has(a);
    return `<span class="pill ${{on ? 'on' : ''}}" onclick="toggleCompareAsset('${{a}}')">
      <span class="dot" style="background:${{PALETTE[idx % PALETTE.length]}}"></span>${{a}}
    </span>`;
  }}).join('');
}}

function toggleCompareAsset(a) {{
  if (compareSelected.has(a)) compareSelected.delete(a);
  else compareSelected.add(a);
  renderComparePills();
  renderCompareChart();
}}

function toggleAllCompare(on) {{
  compareSelected = new Set(on ? DATA.assets : []);
  renderComparePills();
  renderCompareChart();
}}

function setScale(mode) {{
  compareScale = mode;
  document.getElementById('scaleLogBtn').classList.toggle('active', mode === 'log');
  document.getElementById('scaleLinBtn').classList.toggle('active', mode === 'linear');
  renderCompareChart();
}}

function setCurrency(cur) {{
  currentCur = cur;
  document.querySelectorAll('[data-cur]').forEach(b => b.classList.toggle('active', b.dataset.cur === cur));
  renderAll();
}}

function setFreq(freq) {{
  currentFreq = freq;
  document.getElementById('freqQBtn').classList.toggle('active', freq === 'quarterly');
  document.getElementById('freqDBtn').classList.toggle('active', freq === 'daily');
  renderAssetDetail();
}}

function sortBy(key) {{
  if (sortKey === key) sortAsc = !sortAsc;
  else {{ sortKey = key; sortAsc = (key === 'Asset' || key === 'Group' || key === 'Native'); }}
  renderTable();
}}

function selectAsset(asset) {{
  currentAsset = asset;
  document.getElementById('assetSelect').value = asset;
  renderTable();
  renderAssetDetail();
}}

function fmtNum(v, d=2) {{
  return Number(v).toLocaleString('en-US', {{ minimumFractionDigits: d, maximumFractionDigits: d }});
}}

function renderCompareChart() {{
  const c = document.getElementById('compareCanvas');
  const ctx = c.getContext('2d');
  const W = c.width, H = c.height;
  ctx.clearRect(0, 0, W, H);
  const pad = {{ l: 68, r: 120, t: 26, b: 30 }};
  const curObj = DATA.currencies[currentCur];

  const series = [];
  DATA.assets.forEach((a, idx) => {{
    if (!compareSelected.has(a)) return;
    const raw = curObj.prices_q[a];
    const base = raw[0] || 1;
    const vals = raw.map(v => (v / base) * 100.0);
    const plotVals = compareScale === 'log' ? vals.map(v => Math.log10(Math.max(v, 0.1))) : vals;
    series.push({{ asset: a, color: PALETTE[idx % PALETTE.length], vals, plotVals }});
  }});

  if (!series.length) {{
    ctx.fillStyle = '#94a3b8'; ctx.font = '14px sans-serif';
    ctx.fillText('กรุณาเลือกสินทรัพย์อย่างน้อย 1 ตัวด้านบน', W / 2 - 120, H / 2);
    return;
  }}

  const allY = series.flatMap(s => s.plotVals);
  const minY = Math.min(...allY), maxY = Math.max(...allY);
  const span = (maxY - minY) || 1;

  ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 1;
  ctx.fillStyle = '#94a3b8'; ctx.font = '11px sans-serif';
  for (let i = 0; i <= 4; i++) {{
    const y = pad.t + (H - pad.t - pad.b) * (i / 4);
    const pv = maxY - span * (i / 4);
    const realV = compareScale === 'log' ? Math.pow(10, pv) : pv;
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(W - pad.r, y); ctx.stroke();
    ctx.fillText(fmtNum(realV, realV < 100 ? 1 : 0), 8, y + 4);
  }}

  const labels = DATA.dates_q;
  series.forEach(s => {{
    ctx.strokeStyle = s.color; ctx.lineWidth = 2.2;
    ctx.beginPath();
    let lastX = 0, lastY = 0;
    s.plotVals.forEach((v, idx) => {{
      const x = pad.l + (W - pad.l - pad.r) * (idx / (labels.length - 1));
      const y = pad.t + (H - pad.t - pad.b) * (1 - (v - minY) / span);
      if (idx === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      lastX = x; lastY = y;
    }});
    ctx.stroke();
    ctx.fillStyle = s.color; ctx.font = 'bold 11px sans-serif';
    ctx.fillText(`${{s.asset}} (${{fmtNum(s.vals[s.vals.length - 1], 0)}})`, lastX + 6, lastY + 4);
  }});

  ctx.fillStyle = '#94a3b8'; ctx.font = '11px sans-serif';
  ctx.fillText(labels[0], pad.l, H - 8);
  ctx.fillText(labels[Math.floor(labels.length / 2)], (W - pad.r + pad.l) / 2 - 30, H - 8);
  ctx.fillText(labels[labels.length - 1], W - pad.r - 68, H - 8);
}}

function renderCards() {{
  const rows = DATA.currencies[currentCur].overview;
  const bestCagr = [...rows].sort((a,b) => b['CAGR%'] - a['CAGR%'])[0];
  const bestSharpe = [...rows].sort((a,b) => b['Sharpe'] - a['Sharpe'])[0];
  const lowestDd = [...rows].sort((a,b) => b['MaxDD%'] - a['MaxDD%'])[0];
  const fx0 = DATA.fx_q[0], fx1 = DATA.fx_q[DATA.fx_q.length - 1];
  const fxChg = ((fx1 / fx0 - 1) * 100).toFixed(2);
  document.getElementById('kpiCards').innerHTML = `
    <div class="card"><div class="label">Best CAGR (${{currentCur.toUpperCase()}})</div><div class="value pos">${{bestCagr.Asset}} (${{bestCagr['CAGR%']}}%)</div></div>
    <div class="card"><div class="label">Highest Sharpe (rf=0)</div><div class="value">${{bestSharpe.Asset}} (${{bestSharpe.Sharpe}})</div></div>
    <div class="card"><div class="label">Smallest Max Drawdown</div><div class="value">${{lowestDd.Asset}} (${{lowestDd['MaxDD%']}}%)</div></div>
    <div class="card"><div class="label">USD/THB (10Y)</div><div class="value">${{fx0.toFixed(2)}} → ${{fx1.toFixed(2)}} <span class="sub">(${{fxChg}}%)</span></div></div>
  `;
}}

function renderTable() {{
  const q = document.getElementById('searchBox').value.trim().toLowerCase();
  let rows = [...DATA.currencies[currentCur].overview];
  if (q) rows = rows.filter(r => r.Asset.toLowerCase().includes(q) || r.Group.toLowerCase().includes(q));
  rows.sort((a, b) => {{
    const va = a[sortKey], vb = b[sortKey];
    if (typeof va === 'string') return sortAsc ? va.localeCompare(vb) : vb.localeCompare(va);
    return sortAsc ? va - vb : vb - va;
  }});

  const tbody = document.getElementById('summaryBody');
  tbody.innerHTML = rows.map(r => `
    <tr class="${{r.Asset === currentAsset ? 'selected' : ''}}" onclick="selectAsset('${{r.Asset}}')">
      <td><strong>${{r.Asset}}</strong></td>
      <td>${{r.Group}}</td>
      <td><span class="badge ${{r.Native.toLowerCase()}}">${{r.Native}}</span></td>
      <td>${{fmtNum(r.StartPrice)}}</td>
      <td>${{fmtNum(r.EndPrice)}}</td>
      <td class="${{r['TotalRet%'] >= 0 ? 'pos' : 'neg'}}">${{r['TotalRet%'] >= 0 ? '+' : ''}}${{fmtNum(r['TotalRet%'], 1)}}%</td>
      <td class="${{r['CAGR%'] >= 0 ? 'pos' : 'neg'}}">${{r['CAGR%'] >= 0 ? '+' : ''}}${{fmtNum(r['CAGR%'])}}%</td>
      <td>${{fmtNum(r['Vol%'])}}%</td>
      <td>${{fmtNum(r.Sharpe)}}</td>
      <td class="neg">${{fmtNum(r['MaxDD%'])}}%</td>
      <td class="pos">+${{fmtNum(r['BestQ%'], 1)}}%</td>
      <td class="neg">${{fmtNum(r['WorstQ%'], 1)}}%</td>
    </tr>
  `).join('');
}}

function drawLineChart(canvasId, labels, values, title) {{
  const c = document.getElementById(canvasId);
  const ctx = c.getContext('2d');
  const W = c.width, H = c.height;
  ctx.clearRect(0, 0, W, H);
  const pad = {{ l: 64, r: 20, t: 28, b: 30 }};
  const minV = Math.min(...values), maxV = Math.max(...values);
  const span = (maxV - minV) || 1;

  ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 1;
  ctx.fillStyle = '#94a3b8'; ctx.font = '11px sans-serif';
  for (let i = 0; i <= 4; i++) {{
    const y = pad.t + (H - pad.t - pad.b) * (i / 4);
    const val = maxV - span * (i / 4);
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(W - pad.r, y); ctx.stroke();
    ctx.fillText(fmtNum(val, val < 100 ? 2 : 0), 6, y + 4);
  }}

  ctx.strokeStyle = '#38bdf8'; ctx.lineWidth = 2.4;
  ctx.beginPath();
  values.forEach((v, idx) => {{
    const x = pad.l + (W - pad.l - pad.r) * (idx / (values.length - 1));
    const y = pad.t + (H - pad.t - pad.b) * (1 - (v - minV) / span);
    if (idx === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }});
  ctx.stroke();

  ctx.fillStyle = '#cbd5e1'; ctx.font = 'bold 12px sans-serif';
  ctx.fillText(title, pad.l, 18);
  ctx.fillStyle = '#94a3b8'; ctx.font = '11px sans-serif';
  ctx.fillText(labels[0], pad.l, H - 8);
  ctx.fillText(labels[Math.floor(labels.length / 2)], W / 2 - 30, H - 8);
  ctx.fillText(labels[labels.length - 1], W - pad.r - 68, H - 8);
}}

function drawBarChart(canvasId, labels, values, title) {{
  const c = document.getElementById(canvasId);
  const ctx = c.getContext('2d');
  const W = c.width, H = c.height;
  ctx.clearRect(0, 0, W, H);
  const pad = {{ l: 64, r: 20, t: 28, b: 26 }};
  const maxAbs = Math.max(Math.abs(Math.min(...values)), Math.abs(Math.max(...values)), 1);
  const zeroY = pad.t + (H - pad.t - pad.b) * 0.5;

  ctx.strokeStyle = '#475569'; ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(pad.l, zeroY); ctx.lineTo(W - pad.r, zeroY); ctx.stroke();

  const bw = (W - pad.l - pad.r) / values.length;
  values.forEach((v, i) => {{
    const x = pad.l + i * bw + 2;
    const h = (v / maxAbs) * ((H - pad.t - pad.b) * 0.46);
    ctx.fillStyle = v >= 0 ? '#22c55e' : '#ef4444';
    if (h >= 0) ctx.fillRect(x, zeroY - h, Math.max(bw - 4, 2), h);
    else ctx.fillRect(x, zeroY, Math.max(bw - 4, 2), -h);
  }});

  ctx.fillStyle = '#cbd5e1'; ctx.font = 'bold 12px sans-serif';
  ctx.fillText(title, pad.l, 18);
  ctx.fillStyle = '#94a3b8'; ctx.font = '11px sans-serif';
  ctx.fillText(`+${{maxAbs.toFixed(0)}}%`, 10, pad.t + 8);
  ctx.fillText(`0%`, 24, zeroY + 4);
  ctx.fillText(`-${{maxAbs.toFixed(0)}}%`, 10, H - pad.b);
}}

async function renderAssetDetail() {{
  const curObj = DATA.currencies[currentCur];
  const retsQ = curObj.returns_q[currentAsset];
  document.getElementById('assetChartTitle').textContent = `${{currentAsset}} (${{DATA.groups[currentAsset]}}) — ${{currentCur.toUpperCase()}}`;
  drawBarChart('retCanvas', DATA.dates_ret, retsQ, `Quarterly Return % (${{currentCur.toUpperCase()}})`);

  const thead = document.getElementById('assetTableHead');
  const tbody = document.getElementById('assetDetailBody');

  if (currentFreq === 'daily') {{
    document.getElementById('assetTableTitle').textContent = `ประวัติรายวัน: ${{currentAsset}} (${{currentCur.toUpperCase()}})`;
    const cacheKey = `${{currentAsset}}:${{currentCur}}`;
    let daily = dailyCache[cacheKey];
    if (!daily) {{
      if (window.location.protocol === 'file:') {{
        tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;color:#94a3b8">โหมดรายวันต้องรันผ่านเว็บเซิร์ฟเวอร์: python src/inspect_data.py --serve</td></tr>';
        return;
      }}
      tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;color:#94a3b8">กำลังโหลดข้อมูลรายวัน...</td></tr>';
      const resp = await fetch(`/api/daily?asset=${{encodeURIComponent(currentAsset)}}&currency=${{encodeURIComponent(currentCur)}}`);
      daily = await resp.json();
      dailyCache[cacheKey] = daily;
    }}
    drawLineChart('priceCanvas', daily.dates, daily.prices, `Daily Price (${{currentCur.toUpperCase()}}, ${{daily.dates.length}} days)`);
    thead.innerHTML = '<th>Date</th><th>Price</th><th>Daily %</th><th>USD/THB</th>';
    const rowsHtml = daily.dates.map((d, idx) => {{
      const r = daily.returns[idx];
      const rHtml = r === null ? '-' : `<span class="${{r >= 0 ? 'pos' : 'neg'}}">${{r >= 0 ? '+' : ''}}${{fmtNum(r)}}%</span>`;
      return `<tr><td>${{d}}</td><td>${{fmtNum(daily.prices[idx])}}</td><td>${{rHtml}}</td><td>${{fmtNum(daily.fx[idx], 3)}}</td></tr>`;
    }}).reverse().join('');
    tbody.innerHTML = rowsHtml;
    return;
  }}

  const prices = curObj.prices_q[currentAsset];
  document.getElementById('assetTableTitle').textContent = `ประวัติรายไตรมาส: ${{currentAsset}} (${{currentCur.toUpperCase()}})`;
  drawLineChart('priceCanvas', DATA.dates_q, prices, `Quarterly Price (${{currentCur.toUpperCase()}})`);
  thead.innerHTML = '<th>Date</th><th>Price</th><th>Q Return %</th><th>USD/THB</th>';
  const rowsHtml = DATA.dates_q.map((d, idx) => {{
    const r = idx === 0 ? null : retsQ[idx - 1];
    const rHtml = r === null ? '-' : `<span class="${{r >= 0 ? 'pos' : 'neg'}}">${{r >= 0 ? '+' : ''}}${{fmtNum(r)}}%</span>`;
    return `<tr><td>${{d}}</td><td>${{fmtNum(prices[idx])}}</td><td>${{rHtml}}</td><td>${{fmtNum(DATA.fx_q[idx], 3)}}</td></tr>`;
  }}).reverse().join('');
  tbody.innerHTML = rowsHtml;
}}

function renderCorrelation() {{
  const corr = DATA.currencies[currentCur].corr;
  const assets = DATA.assets;
  let html = '<thead><tr><th></th>' + assets.map(a => `<th>${{a}}</th>`).join('') + '</tr></thead><tbody>';
  assets.forEach((rowA, i) => {{
    html += `<tr><th>${{rowA}}</th>`;
    assets.forEach((_, j) => {{
      const v = corr[i][j];
      const bg = v >= 0
        ? `rgba(34, 197, 94, ${{(Math.abs(v) * 0.45).toFixed(2)}})`
        : `rgba(239, 68, 68, ${{(Math.abs(v) * 0.55).toFixed(2)}})`;
      html += `<td style="background:${{bg}}">${{v.toFixed(2)}}</td>`;
    }});
    html += '</tr>';
  }});
  html += '</tbody>';
  document.getElementById('corrTable').innerHTML = html;
}}

function renderAll() {{
  renderCards();
  renderCompareChart();
  renderTable();
  renderAssetDetail();
  renderCorrelation();
}}

init();
</script>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")
    return out_path


def serve_dashboard(data: dict, html_path: Path, port: int = 8050) -> None:
    """Serve the interactive web dashboard and daily JSON API over HTTP."""
    html_bytes = html_path.read_bytes()
    daily_dates = [d.strftime("%Y-%m-%d") for d in data["fx_daily"].index]
    daily_fx = [round(float(v), 4) for v in data["fx_daily"].values]

    class ViewerHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html_bytes)))
                self.end_headers()
                self.wfile.write(html_bytes)
                return

            if parsed.path == "/api/daily":
                params = urllib.parse.parse_qs(parsed.query)
                asset = params.get("asset", ["NVDA"])[0].upper()
                cur = params.get("currency", ["thb"])[0].lower()
                if asset not in ASSET_ORDER or cur not in ("thb", "usd", "local"):
                    self.send_error(400, "Invalid asset or currency")
                    return
                series = data["prices_daily"][cur][asset]
                rets = series.pct_change() * 100.0
                payload = json.dumps(
                    {
                        "asset": asset,
                        "currency": cur,
                        "dates": daily_dates,
                        "prices": [round(float(v), 4) for v in series.values],
                        "returns": [None if pd.isna(v) else round(float(v), 2) for v in rets.values],
                        "fx": daily_fx,
                    }
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            self.send_error(404, "Not found")

        def log_message(self, format: str, *args) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", port), ViewerHandler)
    url = f"http://127.0.0.1:{port}/"
    print(f"\nWeb viewer running at: {url} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping web viewer.")
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="View and visualize the 14-asset portfolio dataset without struggling with raw CSVs."
    )
    parser.add_argument(
        "--currency",
        choices=["thb", "usd", "local", "both"],
        default="thb",
        help="Currency view (default: thb)",
    )
    parser.add_argument("--asset", type=str, help="Inspect one asset in detail (e.g. NVDA, SCB_SET50)")
    parser.add_argument("--corr", action="store_true", help="Print quarterly return correlation matrix")
    parser.add_argument("--freq", choices=["quarterly", "daily"], default="quarterly", help="Frequency for --tail")
    parser.add_argument("--kind", choices=["prices", "returns"], default="returns", help="Data type for --tail (quarterly)")
    parser.add_argument("--tail", type=int, default=0, help="Show last N rows of prices or returns")
    parser.add_argument("--no-report", action="store_true", help="Skip generating PNG charts and HTML dashboard")
    parser.add_argument("--show", action="store_true", help="Pop up matplotlib chart windows")
    parser.add_argument("--open", action="store_true", help="Open HTML dashboard in your default browser")
    parser.add_argument("--serve", action="store_true", help="Run local web app server for interactive viewing")
    parser.add_argument("--port", type=int, default=8050, help="Port for --serve (default: 8050)")
    args = parser.parse_args()

    data = load_datasets()

    if args.asset:
        print_asset_detail(data, args.asset, args.currency)
    elif not args.serve:
        print_overview(data, args.currency)

    if args.corr:
        print_correlation(data, args.currency)

    if args.tail > 0:
        print_tail_table(data, args.currency, args.freq, args.tail, args.kind)

    html_path: Path | None = None
    if not args.no_report or args.serve:
        if not args.no_report and not args.serve:
            saved_figs = generate_figures(data, args.currency, show=args.show)
        else:
            saved_figs = []
        html_path = generate_html_dashboard(data)
        if not args.serve:
            print("\nGenerated visual reports:")
            print(f"  Interactive HTML : {html_path}")
            for fig_path in saved_figs:
                print(f"  Chart PNG        : {fig_path}")
        if args.open and not args.serve:
            webbrowser.open(html_path.as_uri())

    if args.serve and html_path is not None:
        if args.open:
            webbrowser.open(f"http://127.0.0.1:{args.port}/")
        serve_dashboard(data, html_path, port=args.port)


if __name__ == "__main__":
    main()
