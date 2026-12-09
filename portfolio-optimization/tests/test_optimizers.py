from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from models.black_litterman.optimizer import fit_black_litterman
from models.common.metrics import validate_weights
from models.hrp.optimizer import allocate_hrp
from models.markowitz.optimizer import allocate_markowitz
from models.risk_parity.optimizer import allocate_risk_parity


def _sample_returns() -> pd.DataFrame:
    generator = np.random.default_rng(2026)
    common = generator.normal(0.004, 0.018, size=(72, 1))
    specific = generator.normal(
        0.001,
        [0.035, 0.028, 0.022, 0.018],
        size=(72, 4),
    )
    return pd.DataFrame(
        common + specific,
        index=pd.date_range("2020-01-31", periods=72, freq="ME"),
        columns=["asset_a", "asset_b", "asset_c", "asset_d"],
    )


class OptimizerTests(unittest.TestCase):
    def test_markowitz_returns_two_valid_long_only_portfolios(self) -> None:
        returns = _sample_returns()

        allocations = allocate_markowitz(returns, risk_free_rate_annual=0.0)

        self.assertEqual(len(allocations), 2)
        for weights in allocations.values():
            validate_weights(weights, returns.columns)

    def test_black_litterman_neutral_views_preserve_prior(self) -> None:
        returns = _sample_returns()

        fit = fit_black_litterman(returns, views={}, view_confidences={})

        np.testing.assert_allclose(
            fit.posterior_returns.to_numpy(),
            fit.prior_returns.to_numpy(),
            atol=1e-10,
        )
        self.assertIn("no additional views", fit.view_status)
        validate_weights(fit.weights, returns.columns)

    def test_black_litterman_accepts_configured_view_and_confidence(self) -> None:
        returns = _sample_returns()

        fit = fit_black_litterman(
            returns,
            views={"asset_a": 0.12},
            view_confidences={"asset_a": 0.8},
        )

        self.assertIn("1 configured absolute views", fit.view_status)
        self.assertTrue(np.isfinite(fit.posterior_returns.to_numpy()).all())
        validate_weights(fit.weights, returns.columns)

    def test_risk_parity_and_hrp_return_valid_long_only_weights(self) -> None:
        returns = _sample_returns()

        for weights in (allocate_risk_parity(returns), allocate_hrp(returns)):
            validate_weights(weights, returns.columns)


if __name__ == "__main__":
    unittest.main()
