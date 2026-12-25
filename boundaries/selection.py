"""Retrospective, reference-free patch selection. All ties split uniformly."""
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
import json

import numpy as np

from sources import CACHE, MODELS, OUT, read, save
from validate import parse, predictions

IDS = tuple(r['id'] for r in MODELS)
F = Fraction
SEED = 20261227


def jaccard(a, b):
    return F(len(a & b), len(a | b))


def scores(panel):
    # Inputs here are just (file set, position set) for each candidate.
    rules = dict(uniform={}, file={}, position={}, smallest={}, support={})
    for m, (files, loc) in panel.items():
        peers = [p for k, p in panel.items() if k != m]
        rules['uniform'][m] = F(0)
        rules['file'][m] = sum(jaccard(files, f) for f, _ in peers) / len(peers)
        rules['position'][m] = sum(jaccard(loc, p) for _, p in peers) / len(peers)
        rules['smallest'][m] = -len(loc)
        rules['support'][m] = F(sum(len(loc & p) for _, p in peers), len(peers) * len(loc))
    return rules


def winners(rule):
    high = max(rule.values())
    return tuple(m for m, v in rule.items() if v == high)


def payoff(best, outcome):
    return F(sum(outcome[m] for m in best), len(best))


def cross_repo(tasks, truth, ids):
    repos = {t: t.rsplit('-', 1)[0] for t in tasks}
    return {r: {m: sum(truth[t][m] for t in tasks if repos[t] != r) for m in ids}
            for r in sorted(set(repos.values()))}


def load_panels():
    # Collect available patches, then restrict to complete panels. No gold diff in scoring.
    by_task = defaultdict(dict)
    for model in MODELS:
        m = model['id']
        pred = predictions(CACHE / m / model['artifact'])
        for r in read(OUT / 'eligibility.csv'):
            if r['new'] != '1' or r['submission'] != m or r['status'] != 'ok':
                continue
            t = r['instance_id']
            patch, = pred[t]
            status, value = parse(patch)
            assert status == 'ok'
            by_task[t][m] = value
    panels = {t: by_task[t] for t in sorted(by_task) if len(by_task[t]) == len(IDS)}
    assert len(panels) == 359
    return panels


@lru_cache(None)
def labels(m):
    return set(json.loads((CACHE / m / 'results.json').read_bytes())['resolved'])


def evaluate(panels, ids, name, details=False):
    # Freeze all unsupervised choices before connecting outcomes.
    rank = {t: scores({m: group[m] for m in ids}) for t, group in panels.items()}
    solved = {m: labels(m) for m in ids}
    truth = {t: {m: int(t in solved[m]) for m in ids} for t in panels}
    train = cross_repo(panels, truth, ids)
    rows, raw = [], []
    for t, rules in rank.items():
        repo = t.rsplit('-', 1)[0]
        row = dict(panel=name, instance_id=t, repo=repo, solved=sum(truth[t].values()))
        rules['other_repos'] = train[repo]
        rules['oracle'] = truth[t]
        for method, rule in rules.items():
            best = winners(rule)
            row[method] = float(payoff(best, truth[t]))
            if method == 'position':
                row['selected'] = '|'.join(best)
                row['ties'] = len(best)
        row.update(truth[t])
        if details:
            for m in ids:
                raw.append(dict(instance_id=t, submission=m, resolved=truth[t][m],
                                positions=len(panels[t][m][1]), chosen=int(m in winners(rules['position'])),
                                **{k: float(rules[k][m]) for k in ('file', 'position', 'support')}))
        rows.append(row)
    if details:
        save('candidates', raw)
        save('choices', rows)
    return rows


def interval(diff):
    means = np.random.default_rng(SEED).choice(diff, (10000, len(diff))).mean(axis=1)
    return dict(zip(('lo', 'hi'), np.quantile(means, [.025, .975])))


def compare(rows, methods, label, boot=True):
    def values(k):
        return np.array([r[k] for r in rows], dtype=float)
    pos = values('position')
    for k in methods:
        diff = pos - values(k)
        yield dict(panel=rows[0]['panel'], sample=label, n=len(pos), comparator=k,
                   position=pos.mean(), baseline=values(k).mean(), delta=diff.mean(),
                   gain=sum(diff > 0), loss=sum(diff < 0), tie=sum(diff == 0),
                   **(interval(diff) if boot else dict(lo=None, hi=None)))


def main():
    panels = load_panels()
    rows = evaluate(panels, IDS, 'all', True)
    methods = ['uniform', 'file', 'smallest', 'support', 'other_repos', 'oracle', *IDS]
    summary = list(compare(rows, methods, 'complete'))
    for repo in sorted({r['repo'] for r in rows}):
        group = [r for r in rows if r['repo'] == repo]
        summary.extend(compare(group, methods[:6], repo, False))
    mixed = [r for r in rows if 0 < r['solved'] < len(IDS)]
    assert {r['instance_id'] for r in mixed} == {r['instance_id'] for r in read(OUT / 'task_ranks.csv')}
    summary.extend(compare(mixed, methods, 'mixed'))
    # One submission per family, all 4 x 2 choices of OpenHands and Live.
    for oh in [m for m in IDS if m.startswith('oh_')]:
        for live in [m for m in IDS if m.startswith('live_')]:
            ids = ('agentless', 'frog', oh, live)
            group = evaluate(panels, ids, oh + '+' + live)
            summary.extend(compare(group, methods[:6] + list(ids), 'complete'))
    save('selection', summary)
    # All subsets of size >= 3. Same tasks even for smaller panels.
    subsets = []
    for size in range(3, len(IDS) + 1):
        for ids in combinations(IDS, size):
            group = evaluate(panels, ids, '|'.join(ids))
            sub = dict(k=size, panel=group[0]['panel'])
            for k in ('position', 'uniform', 'file', 'other_repos', 'oracle'):
                sub[k] = np.mean([r[k] for r in group])
            subsets.append(sub)
    save('subsets', subsets)
    print('Selection complete', len(rows), len(subsets))


if __name__ == '__main__':
    main()
