"""Tests for the Risk Parity risk-budget calculation."""

from __future__ import annotations

import unittest

import numpy as np

from models.risk_parity.optimizer import (
    risk_contribution_percentages,
    solve_risk_parity,
)


class RiskParityTests(unittest.TestCase):
    def test_equalizes_risk_for_uncorrelated_assets(self) -> None:
        covariance = np.diag([0.04, 0.01])
        weights = solve_risk_parity(covariance)
        risk_shares = risk_contribution_percentages(weights, covariance)

        np.testing.assert_allclose(weights, [1.0 / 3.0, 2.0 / 3.0], atol=1e-6)
        np.testing.assert_allclose(risk_shares, [0.5, 0.5], atol=1e-6)

    def test_rejects_non_positive_definite_covariance(self) -> None:
        covariance = np.array([[1.0, 1.0], [1.0, 1.0]])

        with self.assertRaisesRegex(ValueError, "positive-definite"):
            solve_risk_parity(covariance)


if __name__ == "__main__":
    unittest.main()
