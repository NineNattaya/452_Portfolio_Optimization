"""Extract asset data, apply USD/THB FX conversion, and build quarterly datasets."""

from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_EXCEL_PATH = RAW_DIR / "stock_data_10years.xlsx"
DAILY_DIR = PROJECT_ROOT / "data" / "processed" / "daily"
QUARTERLY_DIR = PROJECT_ROOT / "data" / "processed" / "quarterly"

USD_ASSETS = ["MSFT", "AAPL", "NVDA", "GOOGL", "AMZN", "META", "TSM", "AVGO", "JNJ", "SHV", "TLT"]
THB_ASSETS = ["SCB_SP500", "SCB_SET50", "KT_GOLD"]
EXTENDED_HISTORY_ASSETS = [
    "KT_PIF_A",
    "KT_GEQ_A",
    "KT_BOND",
    "PVDKTFIX_1Y3Y",
    "PVDKTSS",
]
CORE_START_DATE = pd.Timestamp("2016-12-01")
EXTENDED_START_DATE = pd.Timestamp("2019-12-01")
DATA_END_DATE = pd.Timestamp("2026-12-01")
QUARTERLY_END_DATE = pd.Timestamp("2026-11-30")


def parse_sheet(excel_path: Path, sheet_name: str) -> tuple[pd.Series, dict]:
    """Read one Excel sheet into a clean Date-indexed price Series and metadata."""
    raw = pd.read_excel(excel_path, sheet_name=sheet_name, header=None)
    if raw.empty:
        raise ValueError(f"Sheet '{sheet_name}' is empty.")

    cell_0_0 = str(raw.iloc[0, 0]).strip()
    cell_2_0 = str(raw.iloc[2, 0]).strip() if len(raw) > 2 else ""

    if cell_0_0 == "Price" and cell_2_0 == "Date":
        df = raw.iloc[3:, [0, 1]].copy()
        df.columns = ["Date", sheet_name]
        source_format = "yfinance_multiheader"
    elif cell_0_0 == "Date":
        header_df = pd.read_excel(excel_path, sheet_name=sheet_name)
        price_col = "Close" if "Close" in header_df.columns else "Price"
        if price_col not in header_df.columns:
            raise ValueError(
                f"Sheet '{sheet_name}' missing Close/Price column: {list(header_df.columns)}"
            )
        df = header_df[["Date", price_col]].copy()
        df.columns = ["Date", sheet_name]
        source_format = "single_header"
    else:
        raise ValueError(f"Unrecognized header layout in sheet '{sheet_name}'")

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df[sheet_name] = pd.to_numeric(df[sheet_name], errors="coerce")
    df = df.dropna(subset=["Date", sheet_name]).drop_duplicates(subset=["Date"], keep="last")
    df = df.sort_values("Date").reset_index(drop=True)

    series = df.set_index("Date")[sheet_name].astype("float64")
    native_currency = "USD" if sheet_name in USD_ASSETS else "THB"
    meta = {
        "asset": sheet_name,
        "native_currency": native_currency,
        "format": source_format,
        "daily_rows": len(series),
        "start_date": series.index.min().strftime("%Y-%m-%d"),
        "end_date": series.index.max().strftime("%Y-%m-%d"),
    }
    return series, meta


def fetch_usdthb_daily(cache_path: Path, refresh: bool = False) -> pd.Series:
    """Fetch daily USD/THB exchange rate from Yahoo Finance (or load cached CSV)."""
    if cache_path.exists() and not refresh:
        cached = pd.read_csv(cache_path, parse_dates=["Date"]).set_index("Date")["USDTHB"]
        return cached.sort_index().astype("float64")

    # Cover 2016-11-25 through 2026-12-05
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/USDTHB=X"
        "?period1=1480032000&period2=1796515200&interval=1d"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    result = payload["chart"]["result"][0]
    dates = (
        pd.to_datetime(result["timestamp"], unit="s", utc=True)
        .tz_convert("Asia/Bangkok")
        .normalize()
        .tz_localize(None)
    )
    closes = result["indicators"]["quote"][0]["close"]
    fx = pd.Series(closes, index=dates, name="USDTHB").dropna()
    fx = fx[~fx.index.duplicated(keep="last")].sort_index().astype("float64")
    fx.index.name = "Date"

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    fx.to_csv(cache_path, date_format="%Y-%m-%d")
    return fx


def build_quarterly_prices(
    daily_prices: pd.DataFrame,
    anchor_prices: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Resample prices on QE-NOV, preserving each asset's configured start date.

    Uses the last trading observation in each 3-month bucket (Feb, May, Aug, Nov)
    so period-over-period percentage changes equal 3-month holding returns. Assets
    with a later start receive their own anchor row rather than shortening all history.
    """
    if anchor_prices is None:
        anchor_prices = daily_prices

    clipped = daily_prices.loc[:QUARTERLY_END_DATE]
    q_ends = clipped.resample("QE-NOV").last()
    anchors = pd.DataFrame(index=pd.DatetimeIndex([], name="Date"), columns=daily_prices.columns)

    for asset in daily_prices.columns:
        requested_start = (
            EXTENDED_START_DATE if asset in EXTENDED_HISTORY_ASSETS else CORE_START_DATE
        )
        available = anchor_prices.loc[:requested_start, asset].dropna()

        if not available.empty:
            start_price = available.iloc[-1]
            if requested_start == CORE_START_DATE:
                start_date = requested_start
            else:
                prior_quarter_ends = q_ends.index[q_ends.index < requested_start]
                if prior_quarter_ends.empty:
                    raise ValueError(
                        f"No quarterly anchor available before {requested_start:%Y-%m-%d}."
                    )
                start_date = prior_quarter_ends[-1]
        else:
            first_available = daily_prices[asset].first_valid_index()
            if first_available is None:
                raise ValueError(f"No price data available for asset '{asset}'.")
            full_quarter_starts = q_ends.index[
                (q_ends.index >= first_available) & q_ends[asset].notna()
            ]
            if full_quarter_starts.empty:
                raise ValueError(
                    f"No complete quarterly price available for asset '{asset}' "
                    f"after {first_available:%Y-%m-%d}."
                )
            start_date = full_quarter_starts[0]
            start_price = q_ends.loc[start_date, asset]

        q_ends.loc[q_ends.index < start_date, asset] = np.nan
        if start_date in q_ends.index:
            q_ends.loc[start_date, asset] = start_price
        else:
            if start_date not in anchors.index:
                anchors.loc[start_date] = np.nan
            anchors.loc[start_date, asset] = start_price

    quarterly = pd.concat([anchors, q_ends], axis=0)
    quarterly = quarterly.groupby(level=0, sort=True).first()
    quarterly.index.name = "Date"
    return quarterly


def summarize_quarterly(returns_q: pd.DataFrame, currency_label: str) -> pd.DataFrame:
    """Compute annualized return, volatility, Sharpe (rf=0), and max drawdown per asset."""
    periods_per_year = 4.0
    rows = []
    for col in returns_q.columns:
        r = returns_q[col].dropna()
        cum = (1.0 + r).cumprod()
        cagr = float(cum.iloc[-1] ** (periods_per_year / len(r)) - 1.0)
        mean_ann = float(r.mean() * periods_per_year)
        vol_ann = float(r.std(ddof=1) * np.sqrt(periods_per_year))
        sharpe_rf0 = float(mean_ann / vol_ann) if vol_ann > 0 else np.nan
        wealth = pd.concat([pd.Series([1.0]), cum.reset_index(drop=True)])
        max_dd = float((wealth / wealth.cummax() - 1.0).min())
        rows.append(
            {
                "asset": col,
                "currency": currency_label,
                "quarters": len(r),
                "cagr_%": round(cagr * 100, 2),
                "ann_mean_%": round(mean_ann * 100, 2),
                "ann_vol_%": round(vol_ann * 100, 2),
                "sharpe_rf0": round(sharpe_rf0, 3),
                "max_drawdown_%": round(max_dd * 100, 2),
            }
        )
    return pd.DataFrame(rows)


def run_pipeline(excel_path: Path, refresh_fx: bool = False) -> None:
    if not excel_path.exists():
        raise FileNotFoundError(f"Excel file not found: {excel_path}")

    for folder in (RAW_DIR, DAILY_DIR, QUARTERLY_DIR):
        folder.mkdir(parents=True, exist_ok=True)

    # 1. Extract all workbook sheets
    workbook = pd.ExcelFile(excel_path)
    series_list = []
    meta_rows = []
    for sheet in workbook.sheet_names:
        s, meta = parse_sheet(excel_path, sheet)
        series_list.append(s)
        meta_rows.append(meta)

    prices_local_raw = pd.concat(series_list, axis=1).sort_index()
    prices_local_raw.index.name = "Date"

    # 2. Limit the analysis window but retain source prices for pre-start anchors.
    source_window = prices_local_raw.loc[CORE_START_DATE:DATA_END_DATE]
    prices_daily_unmasked = source_window.ffill()
    prices_daily_local = prices_daily_unmasked.copy()
    extended_columns = [
        asset for asset in EXTENDED_HISTORY_ASSETS if asset in prices_daily_local.columns
    ]
    prices_daily_local.loc[
        prices_daily_local.index < EXTENDED_START_DATE, extended_columns
    ] = np.nan

    # 3. Fetch USD/THB FX and align to union calendar (forward-fill holidays)
    fx_raw = fetch_usdthb_daily(RAW_DIR / "usdthb_daily.csv", refresh=refresh_fx)
    union_index = prices_daily_unmasked.index
    fx_aligned = fx_raw.reindex(union_index).ffill().bfill()
    fx_aligned.name = "USDTHB"

    # 4. Convert to both THB and USD, keeping the original prices for anchor rows.
    prices_daily_thb = prices_daily_local.copy()
    for col in USD_ASSETS:
        prices_daily_thb[col] = prices_daily_thb[col] * fx_aligned.loc[prices_daily_thb.index]

    prices_daily_usd = prices_daily_local.copy()
    for col in THB_ASSETS:
        prices_daily_usd[col] = prices_daily_usd[col] / fx_aligned.loc[prices_daily_usd.index]

    anchor_prices_thb = prices_daily_unmasked.copy()
    for col in USD_ASSETS:
        anchor_prices_thb[col] = (
            anchor_prices_thb[col] * fx_aligned.loc[anchor_prices_thb.index]
        )

    anchor_prices_usd = prices_daily_unmasked.copy()
    for col in THB_ASSETS:
        anchor_prices_usd[col] = (
            anchor_prices_usd[col] / fx_aligned.loc[anchor_prices_usd.index]
        )

    # Save daily outputs
    prices_local_raw.to_csv(DAILY_DIR / "prices_daily_local_raw.csv", date_format="%Y-%m-%d")
    prices_daily_local.to_csv(DAILY_DIR / "prices_daily_local.csv", date_format="%Y-%m-%d")
    prices_daily_thb.to_csv(DAILY_DIR / "prices_daily_thb.csv", date_format="%Y-%m-%d")
    prices_daily_usd.to_csv(DAILY_DIR / "prices_daily_usd.csv", date_format="%Y-%m-%d")
    fx_aligned.loc[prices_daily_local.index].to_csv(DAILY_DIR / "fx_usdthb_daily.csv", date_format="%Y-%m-%d")

    # 5. Resample to quarterly prices and returns; preserve each asset's start.
    q_prices_thb = build_quarterly_prices(prices_daily_thb, anchor_prices_thb)
    q_prices_usd = build_quarterly_prices(prices_daily_usd, anchor_prices_usd)
    q_prices_local = build_quarterly_prices(prices_daily_local, prices_daily_unmasked)
    q_fx = build_quarterly_prices(fx_aligned.to_frame())

    q_returns_thb = q_prices_thb.pct_change(fill_method=None).dropna(how="all")
    q_returns_usd = q_prices_usd.pct_change(fill_method=None).dropna(how="all")
    q_returns_local = q_prices_local.pct_change(fill_method=None).dropna(how="all")

    q_prices_thb.to_csv(QUARTERLY_DIR / "prices_quarterly_thb.csv", date_format="%Y-%m-%d")
    q_prices_usd.to_csv(QUARTERLY_DIR / "prices_quarterly_usd.csv", date_format="%Y-%m-%d")
    q_prices_local.to_csv(QUARTERLY_DIR / "prices_quarterly_local.csv", date_format="%Y-%m-%d")
    q_fx.to_csv(QUARTERLY_DIR / "fx_usdthb_quarterly.csv", date_format="%Y-%m-%d")

    q_returns_thb.to_csv(QUARTERLY_DIR / "returns_quarterly_thb.csv", date_format="%Y-%m-%d")
    q_returns_usd.to_csv(QUARTERLY_DIR / "returns_quarterly_usd.csv", date_format="%Y-%m-%d")
    q_returns_local.to_csv(QUARTERLY_DIR / "returns_quarterly_local.csv", date_format="%Y-%m-%d")

    metadata_df = pd.DataFrame(meta_rows).set_index("asset")
    for asset in metadata_df.index:
        requested_start = (
            EXTENDED_START_DATE
            if asset in EXTENDED_HISTORY_ASSETS
            else CORE_START_DATE
        )
        metadata_df.loc[asset, "requested_start_date"] = requested_start.strftime("%Y-%m-%d")
        metadata_df.loc[asset, "analysis_start_date"] = q_prices_local[asset].first_valid_index().strftime("%Y-%m-%d")
        metadata_df.loc[asset, "analysis_end_date"] = q_prices_local[asset].last_valid_index().strftime("%Y-%m-%d")
    metadata_df.reset_index().to_csv(DAILY_DIR / "asset_metadata.csv", index=False)

    stats_thb = summarize_quarterly(q_returns_thb, "THB")
    stats_usd = summarize_quarterly(q_returns_usd, "USD")
    stats_all = pd.concat([stats_thb, stats_usd], ignore_index=True)
    stats_all.to_csv(QUARTERLY_DIR / "summary_stats_quarterly.csv", index=False)

    print(f"Daily analysis range: {prices_daily_local.index.min().date()} -> {prices_daily_local.index.max().date()} ({len(prices_daily_local)} rows)")
    print(f"Quarterly prices  : {q_prices_thb.shape} ({q_prices_thb.index.min().date()} -> {q_prices_thb.index.max().date()})")
    print(f"Quarterly returns : {q_returns_thb.shape} ({q_returns_thb.index.min().date()} -> {q_returns_thb.index.max().date()})")
    print(f"USD/THB range     : {q_fx['USDTHB'].iloc[0]:.3f} ({q_fx.index[0].date()}) -> {q_fx['USDTHB'].iloc[-1]:.3f} ({q_fx.index[-1].date()})")
    print("\n--- Quarterly Stats (THB) ---")
    print(stats_thb.to_string(index=False))
    print("\n--- Quarterly Stats (USD) ---")
    print(stats_usd.to_string(index=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare dual-currency quarterly dataset.")
    parser.add_argument("--input", type=Path, default=DEFAULT_EXCEL_PATH)
    parser.add_argument("--refresh-fx", action="store_true")
    args = parser.parse_args()
    run_pipeline(args.input, refresh_fx=args.refresh_fx)


if __name__ == "__main__":
    main()
