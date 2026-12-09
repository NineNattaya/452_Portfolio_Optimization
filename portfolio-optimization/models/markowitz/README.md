# Markowitz

The optimizer returns Minimum Volatility and Maximum Sharpe long-only portfolios
using monthly training returns and Ledoit-Wolf covariance shrinkage. Run a
configured dataset from the project root with:

```powershell
python -m models.run_research --dataset A --model markowitz
```

See the project [README](../../README.md) for configuration, backtesting, and
output details.
