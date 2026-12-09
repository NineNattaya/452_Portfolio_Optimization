# Black-Litterman

The model uses an equal-weight implied prior, configured absolute-return views,
and confidence levels. Views are empty by default; neutral views match the
prior. Configure views in `config/research.json`, using annual decimal returns
(for example, `0.08` means 8%).

```powershell
python -m models.run_research --dataset A --model black_litterman
```

See the project [README](../../README.md) for the full research workflow.
