"""Preserve repository and submission choice rates, break task alignment."""
import numpy as np
from sources import HERE, read, save
from selection import IDS, SEED


def permutation(weights, outcomes, repos, seed=SEED, n=10000):
    # Reassign each task's whole weight vector within its own repository.
    rng = np.random.default_rng(seed)
    y = (weights*outcomes).sum(axis=1)
    null = np.zeros(n)
    expected = 0.
    for repo in sorted(set(repos)):
        ix = np.flatnonzero(repos == repo)
        a, b = weights[ix], outcomes[ix]
        expected += a.sum(axis=0) @ b.mean(axis=0)
        for start in range(0, n, 250):
            end = min(n, start+250)
            order = rng.permuted(np.tile(np.arange(len(ix)), (end-start, 1)), axis=1)
            null[start:end] += np.einsum('bik,ik->b', a[order], b)
    null /= len(y)
    expected /= len(y)
    lo, hi = np.quantile(null, [.025, .975])
    return dict(n=len(y), observed=y.mean(), expected=expected, gain=y.mean()-expected,
                null_lo=lo, null_hi=hi, at_least=int(sum(null >= y.mean()-1e-12)))


def main():
    choices = read(HERE / 'choices.csv')
    outcomes = np.array([[int(r[m]) for m in IDS] for r in choices])
    weights = np.array([[int(m in r['selected'].split('|'))/int(r['ties']) for m in IDS]
                        for r in choices])
    repos = np.array([r['repo'] for r in choices])
    rows = []
    for name, ix in [('all', np.ones(len(choices), dtype=bool)), ('no_django', repos!='django__django')]:
        rows.append(dict(sample=name, **permutation(weights[ix], outcomes[ix], repos[ix])))
    save('placebo', rows)
    decomp = []
    for j, m in enumerate(IDS):
        actual = weights[:, j] @ outcomes[:, j]
        expected = sum(weights[repos==r, j].sum()*outcomes[repos==r, j].mean() for r in sorted(set(repos)))
        decomp.append(dict(submission=m, weight=weights[:, j].sum(), observed=actual,
                           expected=expected, extra=actual-expected))
    save('decomposition', decomp)


if __name__ == '__main__':
    main()
