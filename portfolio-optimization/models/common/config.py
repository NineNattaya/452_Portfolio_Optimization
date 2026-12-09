"""Load and validate project and research configuration."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from math import isfinite
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET_CONFIG = PROJECT_ROOT / "config" / "datasets.json"
DEFAULT_RESEARCH_CONFIG = PROJECT_ROOT / "config" / "research.json"


@dataclass(frozen=True)
class DatasetConfig:
    key: str
    name: str
    assets: tuple[str, ...]
    prices_file: Path
    source_prices_file: Path
    start_date: str
    end_date: str


@dataclass(frozen=True)
class BacktestConfig:
    train_months: int
    test_months: int
    step_months: int


@dataclass(frozen=True)
class ResearchConfig:
    risk_free_rate_annual: float
    periods_per_year: int
    rebalance_months: int
    outlier_abs_return_threshold: float
    backtests: dict[str, BacktestConfig]
    black_litterman_risk_aversion: float
    black_litterman_tau: float
    black_litterman_views: dict[str, dict[str, float]]
    black_litterman_view_confidences: dict[str, dict[str, float]]


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    with path.open(encoding="utf-8") as file:
        value = json.load(file)
    if not isinstance(value, dict):
        raise ValueError(f"Configuration root must be a JSON object: {path}")
    return value


def load_dataset_config(
    key: str,
    config_path: Path = DEFAULT_DATASET_CONFIG,
) -> DatasetConfig:
    raw = _read_json(config_path)
    datasets = raw.get("datasets")
    if not isinstance(datasets, dict) or key not in datasets:
        raise ValueError(f"Dataset '{key}' is not configured in {config_path}")

    item = datasets[key]
    if not isinstance(item, dict):
        raise ValueError(f"Dataset '{key}' configuration must be a JSON object.")
    assets = item.get("assets")
    if not isinstance(assets, list) or not assets:
        raise ValueError(f"Dataset '{key}' must configure a non-empty assets list.")
    if any(not isinstance(asset, str) or not asset.strip() for asset in assets):
        raise ValueError(f"Dataset '{key}' asset names must be non-empty strings.")
    if len(assets) != len(set(assets)):
        raise ValueError(f"Dataset '{key}' has duplicate asset names.")

    project_root = config_path.resolve().parent.parent
    start_date = str(item["start_date"])
    end_date = str(item["end_date"])
    date.fromisoformat(start_date)
    date.fromisoformat(end_date)
    if start_date > end_date:
        raise ValueError(f"Dataset '{key}' start_date must not follow end_date.")

    return DatasetConfig(
        key=key,
        name=str(item["name"]),
        assets=tuple(str(asset) for asset in assets),
        prices_file=project_root / Path(item["prices_file"]),
        source_prices_file=project_root / Path(item["source_prices_file"]),
        start_date=start_date,
        end_date=end_date,
    )


def load_research_config(
    config_path: Path = DEFAULT_RESEARCH_CONFIG,
) -> ResearchConfig:
    raw = _read_json(config_path)
    backtest_raw = raw.get("backtest")
    if not isinstance(backtest_raw, dict):
        raise ValueError("Research configuration must define per-dataset backtest settings.")

    backtests: dict[str, BacktestConfig] = {}
    for key, item in backtest_raw.items():
        settings = BacktestConfig(
            train_months=int(item["train_months"]),
            test_months=int(item["test_months"]),
            step_months=int(item["step_months"]),
        )
        if min(settings.train_months, settings.test_months, settings.step_months) < 1:
            raise ValueError(f"Backtest durations for Dataset {key} must be positive.")
        if settings.step_months < settings.test_months:
            raise ValueError(
                f"Backtest step for Dataset {key} must be at least its test window "
                "to avoid overlapping test observations."
            )
        backtests[str(key)] = settings

    periods_per_year = int(raw["periods_per_year"])
    rebalance_months = int(raw["rebalance_months"])
    if periods_per_year != 12:
        raise ValueError("This project uses monthly observations; periods_per_year must be 12.")
    if rebalance_months < 1:
        raise ValueError("rebalance_months must be positive.")
    risk_free_rate_annual = float(raw["risk_free_rate_annual"])
    outlier_threshold = float(raw["outlier_abs_return_threshold"])
    if not isfinite(risk_free_rate_annual):
        raise ValueError("risk_free_rate_annual must be finite.")
    if not isfinite(outlier_threshold) or outlier_threshold <= 0:
        raise ValueError("outlier_abs_return_threshold must be finite and positive.")

    bl = raw.get("black_litterman", {})
    if not isinstance(bl, dict):
        raise ValueError("black_litterman configuration must be a JSON object.")
    views = bl.get("views", {})
    confidences = bl.get("view_confidences", {})
    if not isinstance(views, dict) or not isinstance(confidences, dict):
        raise ValueError("Black-Litterman views and confidences must be JSON objects.")
    for dataset_key, dataset_views in views.items():
        if not isinstance(dataset_views, dict):
            raise ValueError(
                f"Black-Litterman views for Dataset {dataset_key} must be a JSON object."
            )
        dataset_confidences = confidences.get(dataset_key, {})
        if not isinstance(dataset_confidences, dict):
            raise ValueError(
                f"Black-Litterman confidences for Dataset {dataset_key} "
                "must be a JSON object."
            )
        missing_confidences = set(dataset_views) - set(dataset_confidences)
        if missing_confidences:
            raise ValueError(
                f"Black-Litterman views for Dataset {dataset_key} require confidence "
                f"values for: {sorted(missing_confidences)}"
            )
        invalid_confidences = [
            asset
            for asset, value in dataset_confidences.items()
            if not 0.0 <= float(value) <= 1.0
        ]
        if invalid_confidences:
            raise ValueError(
                f"Black-Litterman confidences must be between 0 and 1: "
                f"{invalid_confidences}"
            )
        if any(not isfinite(float(value)) for value in dataset_views.values()):
            raise ValueError(
                f"Black-Litterman views for Dataset {dataset_key} must be finite."
            )
    risk_aversion = float(bl.get("risk_aversion", 2.5))
    tau = float(bl.get("tau", 0.05))
    if not isfinite(risk_aversion) or risk_aversion <= 0:
        raise ValueError("Black-Litterman risk_aversion must be finite and positive.")
    if not isfinite(tau) or tau <= 0:
        raise ValueError("Black-Litterman tau must be finite and positive.")

    return ResearchConfig(
        risk_free_rate_annual=risk_free_rate_annual,
        periods_per_year=periods_per_year,
        rebalance_months=rebalance_months,
        outlier_abs_return_threshold=outlier_threshold,
        backtests=backtests,
        black_litterman_risk_aversion=risk_aversion,
        black_litterman_tau=tau,
        black_litterman_views={
            str(dataset): {str(asset): float(value) for asset, value in values.items()}
            for dataset, values in views.items()
        },
        black_litterman_view_confidences={
            str(dataset): {str(asset): float(value) for asset, value in values.items()}
            for dataset, values in confidences.items()
        },
    )
