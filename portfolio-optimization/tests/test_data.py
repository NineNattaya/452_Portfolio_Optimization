from __future__ import annotations

import unittest
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from models.common.config import load_dataset_config, load_research_config
from models.common.config import DatasetConfig
from models.common.data import load_monthly_dataset


class DatasetTests(unittest.TestCase):
    def test_datasets_are_separate_and_use_real_monthly_histories(self) -> None:
        research = load_research_config()
        dataset_a = load_monthly_dataset(
            load_dataset_config("A"),
            research.outlier_abs_return_threshold,
        )
        dataset_b = load_monthly_dataset(
            load_dataset_config("B"),
            research.outlier_abs_return_threshold,
        )

        self.assertEqual(len(dataset_a.config.assets), 14)
        self.assertEqual(len(dataset_b.config.assets), 5)
        self.assertFalse(set(dataset_a.config.assets) & set(dataset_b.config.assets))
        self.assertEqual(len(dataset_a.monthly_returns), 119)
        self.assertEqual(dataset_a.monthly_returns.index[0].strftime("%Y-%m-%d"), "2017-01-31")
        self.assertEqual(dataset_a.monthly_returns.index[-1].strftime("%Y-%m-%d"), "2026-11-30")
        self.assertEqual(len(dataset_b.monthly_returns), 65)
        self.assertEqual(dataset_b.monthly_returns.index[0].strftime("%Y-%m-%d"), "2021-07-31")
        self.assertEqual(dataset_b.monthly_returns.index[-1].strftime("%Y-%m-%d"), "2026-11-30")
        self.assertTrue(dataset_a.quality_report["nonpositive_price_values"].eq(0).all())
        self.assertTrue(dataset_b.quality_report["nonpositive_price_values"].eq(0).all())

    def test_missing_month_is_not_filled_using_a_later_price(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            prices = pd.DataFrame(
                {
                    "Date": ["2024-01-31", "2024-02-29", "2024-03-31", "2024-04-30"],
                    "asset_a": [10.0, 11.0, 12.0, 13.0],
                    "asset_b": [20.0, np.nan, 22.0, 23.0],
                }
            )
            processed_path = root / "processed.csv"
            source_path = root / "source.csv"
            prices.to_csv(processed_path, index=False)
            prices.to_csv(source_path, index=False)
            config = DatasetConfig(
                key="test",
                name="Test data",
                assets=("asset_a", "asset_b"),
                prices_file=processed_path,
                source_prices_file=source_path,
                start_date="2024-01-01",
                end_date="2024-04-30",
            )

            dataset = load_monthly_dataset(config)

            self.assertEqual(len(dataset.monthly_returns), 1)
            self.assertEqual(
                dataset.monthly_returns.index[0].strftime("%Y-%m-%d"),
                "2024-04-30",
            )
            self.assertEqual(
                dataset.quality_report.loc[
                    dataset.quality_report["asset"] == "asset_b",
                    "missing_source_months_within_coverage",
                ].iloc[0],
                1,
            )


if __name__ == "__main__":
    unittest.main()
