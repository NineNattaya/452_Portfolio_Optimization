# Hierarchical Risk Parity

The HRP model uses monthly training returns, correlation-distance clustering,
and recursive bisection. It returns long-only weights.

```powershell
python -m models.run_research --dataset A --model hrp
```

See the project [README](../../README.md) for configuration and backtesting
details.
