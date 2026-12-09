"""Load configured asset universes and prepare monthly returns without look-ahead."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from models.common.config import DatasetConfig


LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class DatasetData:
    config: DatasetConfig
    monthly_prices: pd.DataFrame
    monthly_returns: pd.DataFrame
    quality_report: pd.DataFrame


def _read_price_file(
    path: Path,
    assets: tuple[str, ...],
    start_date: str,
    end_date: str,
) -> tuple[pd.DataFrame, dict[str, int]]:
    if not path.is_file():
        raise FileNotFoundError(f"Price file not found: {path}")
    raw = pd.read_csv(path)
    if "Date" not in raw.columns:
        raise ValueError(f"Price file is missing the Date column: {path}")

    missing_assets = sorted(set(assets) - set(raw.columns))
    if missing_assets:
        raise ValueError(f"{path} is missing configured assets: {missing_assets}")

    raw["Date"] = pd.to_datetime(raw["Date"], errors="raise")
    if raw["Date"].isna().any():
        raise ValueError(f"{path} has rows with missing dates.")
    if raw["Date"].duplicated().any():
        duplicate_count = int(raw["Date"].duplicated(keep=False).sum())
        raise ValueError(f"{path} has {duplicate_count} rows with duplicate dates.")
    raw = raw.sort_values("Date").set_index("Date").loc[start_date:end_date, list(assets)]

    parse_errors: dict[str, int] = {}
    prices = pd.DataFrame(index=raw.index)
    for asset in assets:
        numeric = pd.to_numeric(raw[asset], errors="coerce")
        parse_errors[asset] = int((raw[asset].notna() & numeric.isna()).sum())
        prices[asset] = numeric
    prices.index.name = "Date"
    return prices, parse_errors


def load_monthly_dataset(
    config: DatasetConfig,
    outlier_abs_return_threshold: float = 0.5,
) -> DatasetData:
    """Create month-end prices and simple returns for exactly one configured dataset."""
    processed_prices, processed_parse_errors = _read_price_file(
        config.prices_file, config.assets, config.start_date, config.end_date
    )
    source_prices, source_parse_errors = _read_price_file(
        config.source_prices_file, config.assets, config.start_date, config.end_date
    )

    processed_nonfinite = (
        processed_prices.notna() & ~np.isfinite(processed_prices)
    ).sum()
    source_nonfinite = (source_prices.notna() & ~np.isfinite(source_prices)).sum()
    processed_nonpositive = processed_prices.le(0).sum()
    source_nonpositive = source_prices.le(0).sum()
    processed_prices = processed_prices.where(
        processed_prices.gt(0) & np.isfinite(processed_prices)
    )
    source_prices = source_prices.where(source_prices.gt(0) & np.isfinite(source_prices))

    monthly_prices = processed_prices.resample("ME").last()
    monthly_returns = monthly_prices.pct_change(fill_method=None)

    complete_returns = monthly_returns.dropna(axis=0, how="any")
    source_monthly = source_prices.resample("ME").last()
    report_rows: list[dict[str, object]] = []
    for asset in config.assets:
        source_series = source_prices[asset].dropna()
        monthly_source = source_monthly[asset].dropna()
        asset_returns = monthly_returns[asset].dropna()
        missing_months = 0
        if not monthly_source.empty:
            expected_months = pd.date_range(
                monthly_source.index.min(), monthly_source.index.max(), freq="ME"
            )
            missing_months = len(expected_months.difference(monthly_source.index))

        outlier_count = int(asset_returns.abs().gt(outlier_abs_return_threshold).sum())
        parse_error_count = (
            source_parse_errors[asset] + processed_parse_errors[asset]
        )
        nonpositive_count = int(
            source_nonpositive[asset] + processed_nonpositive[asset]
        )
        nonfinite_count = int(
            source_nonfinite[asset] + processed_nonfinite[asset]
        )
        status = (
            "REVIEW"
            if (
                source_series.empty
                or missing_months
                or outlier_count
                or parse_error_count
                or nonpositive_count
                or nonfinite_count
            )
            else "PASS"
        )
        if status == "REVIEW":
            LOGGER.warning(
                "Dataset %s asset %s has source quality flags: missing_months=%d, "
                "outliers=%d, parse_errors=%d, nonpositive_prices=%d, "
                "nonfinite_prices=%d",
                config.key,
                asset,
                missing_months,
                outlier_count,
                parse_error_count,
                nonpositive_count,
                nonfinite_count,
            )

        complete_start = (
            complete_returns.index.min().strftime("%Y-%m-%d")
            if not complete_returns.empty
            else None
        )
        complete_end = (
            complete_returns.index.max().strftime("%Y-%m-%d")
            if not complete_returns.empty
            else None
        )
        report_rows.append(
            {
                "dataset": config.key,
                "asset": asset,
                "processed_duplicate_dates": 0,
                "source_duplicate_dates": 0,
                "source_first_date": (
                    source_series.index.min().strftime("%Y-%m-%d")
                    if not source_series.empty
                    else None
                ),
                "source_last_date": (
                    source_series.index.max().strftime("%Y-%m-%d")
                    if not source_series.empty
                    else None
                ),
                "source_daily_observations": len(source_series),
                "source_missing_values_on_union_calendar": int(
                    source_prices[asset].isna().sum()
                ),
                "source_monthly_observations": len(monthly_source),
                "missing_source_months_within_coverage": missing_months,
                "monthly_price_observations": int(monthly_prices[asset].count()),
                "monthly_return_observations": len(asset_returns),
                "missing_monthly_returns": int(
                    len(monthly_returns) - len(asset_returns)
                ),
                "complete_dataset_return_observations": len(complete_returns),
                "complete_dataset_return_start": complete_start,
                "complete_dataset_return_end": complete_end,
                "nonpositive_price_values": nonpositive_count,
                "nonfinite_price_values": nonfinite_count,
                "numeric_parse_errors": parse_error_count,
                "monthly_return_outliers": outlier_count,
                "monthly_return_outlier_dates": ",".join(
                    asset_returns.index[
                        asset_returns.abs().gt(outlier_abs_return_threshold)
                    ].strftime("%Y-%m-%d")
                ),
                "max_abs_monthly_return": (
                    float(asset_returns.abs().max()) if not asset_returns.empty else np.nan
                ),
                "quality_status": status,
            }
        )

    return DatasetData(
        config=config,
        monthly_prices=monthly_prices,
        monthly_returns=complete_returns,
        quality_report=pd.DataFrame(report_rows),
    )
