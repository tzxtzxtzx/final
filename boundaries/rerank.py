"""Post hoc combination of historical performance and unlabeled agreement."""
from collections import defaultdict
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from sources import HERE, read, save
from selection import IDS, interval, winners, payoff


def predict(x, y, train):
    # One indicator per submission. No separate intercept. Fixed unit L2 penalty.
    a, b = x[train], y[train]

    def objective(w):
        z = a @ w
        return (np.logaddexp(0, z).sum() - b @ z + (w @ w) / 2,
                a.T @ (expit(z) - b) + w)

    opt = minimize(objective, np.zeros(x.shape[1]), jac=True, method='L-BFGS-B',
                   options={'ftol': 1e-13})
    if not opt.success:
        raise ValueError(opt.message)
    return expit(x[~train] @ opt.x)


def main():
    records = read(HERE / 'candidates.csv')
    repo = np.array([r['instance_id'].rsplit('-', 1)[0] for r in records])
    truth = np.array([int(r['resolved']) for r in records])
    identity = np.array([[float(r['submission'] == m) for m in IDS] for r in records])
    features = {k: np.array([float(r[k]) for r in records]) for k in ('file', 'position')}
    configs = {'history': [], 'history_file': ['file'], 'history_pos': ['position']}
    preds = {}
    for model, extra in configs.items():
        x = np.column_stack([identity] + [features[k] for k in extra])
        preds[model] = np.full(len(records), np.nan)
        for holdout in sorted(set(repo)):
            train = repo != holdout
            preds[model][~train] = predict(x, truth, train)
        assert np.isfinite(preds[model]).all()
    groups = defaultdict(list)
    for i, r in enumerate(records):
        groups[r['instance_id']].append(i)
    table = []
    for t, ix in groups.items():
        # Equal theoretical scores can differ by rounding in the optimizer.
        out = dict(instance_id=t)
        for model, values in preds.items():
            rule = {i: round(float(values[i]), 9) for i in ix}
            pick = winners(rule)
            out[model] = float(payoff(pick, {i: int(truth[i]) for i in ix}))
            out[model+'_brier'] = np.mean((values[ix]-truth[ix])**2)
            out[model+'_pick'] = '|'.join(records[i]['submission'] for i in pick)
        table.append(out)
    save('rerank_tasks', table)
    rows = []
    for metric in ('', '_brier'):
        base = np.array([r['history'+metric] for r in table])
        for candidate in configs:
            score = np.array([r[candidate+metric] for r in table])
            diff = score - base
            rows.append(dict(metric=metric[1:] or 'solved', model=candidate, mean=score.mean(),
                             delta=diff.mean(), **interval(diff)))
    save('rerank', rows)


if __name__ == '__main__':
    main()
