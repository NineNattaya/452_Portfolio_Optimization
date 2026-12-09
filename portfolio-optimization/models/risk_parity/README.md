# Risk Parity

The Risk Parity optimizer solves an equal-risk-budget problem from a
Ledoit-Wolf covariance matrix estimated on monthly training returns. It checks
optimizer convergence, nonnegative normalized weights, and risk-share
deviations.

Run a configured dataset from the project root:

```powershell
python -m models.run_research --dataset A --model risk_parity
```

Or use the standalone wrapper:

```powershell
python models\risk_parity\run_risk_parity.py --dataset B
```

The previous quarterly 14-asset allocation and 19-asset comparison files under
`outputs/` are retained as historical artifacts; the monthly research runner
writes current dataset-specific results under `reports/portfolio_optimization/`.
See the project [README](../../README.md) for the complete workflow.
