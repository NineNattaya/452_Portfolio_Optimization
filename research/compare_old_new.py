"""Generate an exploratory model comparison on the previously inspected final 24 months."""
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import portfolio as P

ASSETS = ['MSFT', 'JNJ', 'TLT', 'SCB_SET50', 'KT_GOLD']
HORIZON = 3
OUTPUT = Path('reports/models/old_vs_new')
PAIRS = [
    ('markowitz', 'markowitz_robust', 'Markowitz'),
    ('black_litterman', 'black_litterman_robust', 'Black–Litterman'),
    ('risk_parity', 'risk_parity_ewma', 'Risk Parity'),
    ('hrp', 'hrp_average', 'HRP'),
]
NEW_MODELS = [
    ('markowitz_minvol', 'Markowitz MinVol'),
    ('markowitz_robust', 'Markowitz Robust'),
    ('black_litterman_robust', 'Black–Litterman Robust'),
    ('black_litterman_shrink', 'Black–Litterman Shrinkage + Adaptive Omega'),
    ('risk_parity_ewma', 'Risk Parity EWMA'),
    ('hrp_average', 'HRP Average Linkage'),
]


def main():
    result = P.evaluate_holdout(ASSETS, HORIZON)
    if result['status'] != 'ok':
        raise SystemExit(result.get('reason', 'Insufficient holdout data'))
    curves = result['equity_curves']
    metrics = result['metrics']
    OUTPUT.mkdir(parents=True, exist_ok=True)

    rows = []
    for model, values in metrics.items():
        rows.append({'model': model, **values, 'turnover_per_rebalance': result['turnover'].get(model)})
    metrics_frame = pd.DataFrame(rows).set_index('model')
    metrics_frame.to_csv(OUTPUT / 'holdout_metrics.csv', float_format='%.8f')

    dates = pd.to_datetime(next(iter(curves.values()))['dates'])
    fig, axes = plt.subplots(1, 2, figsize=(16, 6), constrained_layout=True)
    colors = ['#2563EB', '#F97316', '#16A34A', '#9333EA']
    for color, (old, new, label) in zip(colors, PAIRS):
        for model, style, suffix in ((old, '--', 'legacy'), (new, '-', 'robust')):
            if model not in curves:
                continue
            axes[0].plot(dates, [v * 100 for v in curves[model]['cumulative']],
                         linestyle=style, linewidth=2.2, color=color,
                         label=f'{label} · {suffix}')
            axes[1].plot(dates, [v * 100 for v in curves[model]['drawdown']],
                         linestyle=style, linewidth=1.8, color=color,
                         label=f'{label} · {suffix}')
    for model, label in NEW_MODELS:
        if model in curves and model not in {new for _, new, _ in PAIRS}:
            axes[0].plot(dates, [v * 100 for v in curves[model]['cumulative']],
                         linewidth=2.2, color='#0891B2', label=label)
            axes[1].plot(dates, [v * 100 for v in curves[model]['drawdown']],
                         linewidth=1.8, color='#0891B2', label=label)
    if P.BENCH in curves:
        axes[0].plot(dates, [v * 100 for v in curves[P.BENCH]['cumulative']],
                     color='#334155', linewidth=2.6, label='Equal Weight benchmark')
        axes[1].plot(dates, [v * 100 for v in curves[P.BENCH]['drawdown']],
                     color='#334155', linewidth=2.2, label='Equal Weight benchmark')
    axes[0].set_title('Reused holdout · cumulative return')
    axes[0].set_ylabel('Cumulative return (%)')
    axes[1].set_title('Reused holdout · drawdown')
    axes[1].set_ylabel('Drawdown (%)')
    for ax in axes:
        ax.grid(True, alpha=.25)
        ax.axhline(0, color='#64748B', linewidth=.8)
        ax.legend(fontsize=8, loc='best')
    fig.suptitle(
        f"Legacy (dashed) vs robust (solid) · {', '.join(ASSETS)} · {result['holdout_period'][0]} to {result['holdout_period'][1]}\n"
        f"{HORIZON}-month horizon · {result['cost_bps']} bps per rebalance · exploratory holdout comparison",
        fontsize=12,
    )
    fig.savefig(OUTPUT / 'legacy_vs_robust_holdout.png', dpi=180)

    fig_new, axes_new = plt.subplots(1, 2, figsize=(16, 6), constrained_layout=True)
    new_colors = ['#0891B2', '#0F766E', '#C026D3', '#DB2777', '#65A30D', '#EA580C']
    for color, (model, label) in zip(new_colors, NEW_MODELS):
        if model not in curves:
            continue
        axes_new[0].plot(dates, [v * 100 for v in curves[model]['cumulative']],
                         linewidth=2.2, color=color, label=label)
        axes_new[1].plot(dates, [v * 100 for v in curves[model]['drawdown']],
                         linewidth=1.8, color=color, label=label)
    if P.BENCH in curves:
        axes_new[0].plot(dates, [v * 100 for v in curves[P.BENCH]['cumulative']],
                         color='#334155', linewidth=2.6, label='Equal Weight benchmark')
        axes_new[1].plot(dates, [v * 100 for v in curves[P.BENCH]['drawdown']],
                         color='#334155', linewidth=2.2, label='Equal Weight benchmark')
    axes_new[0].set_title('Cumulative return')
    axes_new[0].set_ylabel('Cumulative return (%)')
    axes_new[1].set_title('Drawdown')
    axes_new[1].set_ylabel('Drawdown (%)')
    for ax in axes_new:
        ax.grid(True, alpha=.25)
        ax.axhline(0, color='#64748B', linewidth=.8)
        ax.legend(fontsize=9, loc='best')
    fig_new.suptitle(
        f"Portfolio performance · {', '.join(ASSETS)} · {result['holdout_period'][0]} to {result['holdout_period'][1]}\n"
        f"{HORIZON}-month horizon · {result['cost_bps']} bps per rebalance · exploratory holdout",
        fontsize=12,
    )
    fig_new.savefig(OUTPUT / 'new_models_holdout.png', dpi=180)

    fig_small, small_axes = plt.subplots(2, 3, figsize=(16, 8), sharex=True, constrained_layout=True)
    for ax, (model, label) in zip(small_axes.flat, NEW_MODELS):
        if model not in curves:
            ax.set_visible(False)
            continue
        ax.plot(dates, [v * 100 for v in curves[model]['cumulative']],
                linewidth=2.0, color=next(c for c, pair in zip(new_colors, NEW_MODELS) if pair[0] == model))
        if P.BENCH in curves:
            ax.plot(dates, [v * 100 for v in curves[P.BENCH]['cumulative']],
                    color='#334155', linewidth=1.5, linestyle='--', label='Equal Weight')
        ax.axhline(0, color='#64748B', linewidth=.7)
        ax.grid(True, alpha=.25)
        ax.set_title(label, fontsize=9)
        ax.tick_params(axis='x', labelrotation=25, labelsize=7)
    fig_small.suptitle(
        f"Reused/exploratory holdout · each model vs Equal Weight · {result['holdout_period'][0]} to {result['holdout_period'][1]}\n"
        f"{HORIZON}-month horizon · {result['cost_bps']} bps per rebalance",
        fontsize=12,
    )
    fig_small.savefig(OUTPUT / 'new_models_small_multiples.png', dpi=180)
    plt.close(fig_small)
    print('chart:', OUTPUT / 'legacy_vs_robust_holdout.png')
    print('new-model-only chart:', OUTPUT / 'new_models_holdout.png')
    print('small-multiple chart:', OUTPUT / 'new_models_small_multiples.png')
    print('metrics:', OUTPUT / 'holdout_metrics.csv')
    print('period:', result['holdout_period'])
    print('selected on development:', result['selected'])
    print('beats Equal Weight:', result['beats_equal_weight'])
    print(metrics_frame[['annual_return', 'annual_vol', 'max_drawdown', 'sharpe', 'turnover_per_rebalance']].to_string())


if __name__ == '__main__':
    main()
