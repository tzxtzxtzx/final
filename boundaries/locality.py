"""Contrast positional evidence, function scopes and patch equivalence classes."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
import numpy as np

from sources import CACHE, code, gold, matrix, positions, save
from selection import interval, load_panels
from validate import functions

RADII = (0, 1, 2, 6, 10, 20)


def distances(candidate, target):
    # Units of one half-line. No match across files.
    by_file = defaultdict(list)
    for f, i in candidate:
        by_file[f].append(i)
    return [min((abs(i-j) for j in by_file[f]), default=float('inf')) for f, i in target]


def bucket(nearest, common):
    if nearest == 0:
        return 'exact'
    if nearest == float('inf'):
        return 'no_shared_position_file'
    if nearest <= 2:
        return 'within_one'
    if nearest <= 10:
        return 'within_five'
    return 'far_same_function' if common else 'far_no_shared_function'


def scope_table(ref, tasks):
    locators = defaultdict(dict)
    for t, f, k, _ in code(ref, tasks):
        locators[t][f] = functions((CACHE / k).read_bytes(), f)
    for t in tasks:
        assert set(locators[t]) == positions(ref[t]['patch'])[0], t
    return locators


def locate(lookup, changes):
    return {(f, n) for f, func in lookup.items() for n in func(changes)}


def build(panels, ref, sample):
    tasks = sorted({r['instance_id'] for r in sample})
    scope = scope_table(ref, tasks)
    labels = {(r['instance_id'], r['submission']): r for r in sample}
    items, feature = [], defaultdict(dict)
    for t in tasks:
        files, _, gold_pos = positions(ref[t]['patch'])
        gold_func = locate(scope[t], gold_pos)
        for m, (paths, pos) in panels[t].items():
            r = labels[t, m]
            assert len(pos & gold_pos) == int(r['hits']) and len(gold_pos) == int(r['gold_positions'])
            assert len(pos) == int(r['positions']) and len(paths & files) == int(r['file_hits'])
            common = locate(scope[t], pos) & gold_func
            dist = distances(pos, gold_pos)
            nearest = min(dist)
            others = [v for k, (_, v) in panels[t].items() if k != m and labels[t, k]['resolved'] == '1']
            peers = [v for v in others if not (v & gold_pos)]
            attr = dict(instance_id=t, submission=m, resolved=int(r['resolved']),
                        file_count=len(paths), shared_files=len(paths & files), positions=len(pos),
                        targets=len(gold_pos), hits=len(pos & gold_pos),
                        target_gaps=sum(i % 2 for _, i in gold_pos),
                        target_functions=len(gold_func), common_functions=len(common),
                        nearest=None if nearest == float('inf') else nearest / 2,
                        group=bucket(nearest, common),
                        other_zero_success=len(peers),
                        share_zero_success=sum(bool(pos & v) for v in peers),
                        other_success=len(others), share_success=sum(bool(pos & v) for v in others))
            metrics = {'r'+str(d): F(sum(i <= d for i in dist), len(dist)) for d in RADII}
            metrics['functions'] = F(len(common), len(gold_func)) if gold_func else None
            metrics['files'] = F(len(paths & files), len(files))
            row = {**attr, **metrics}
            feature[t][m] = (row, paths, pos)
            items.append({**attr, **{k: float(v) if v is not None else None for k, v in metrics.items()}})
    save('locality', items)
    return feature


def pairs(group):
    return list(product([v for v in group.values() if v[0]['resolved']],
                        [v for v in group.values() if not v[0]['resolved']]))


def rank(a, b):
    return F(1) if a > b else F(0) if a < b else F(1, 2)


def mean(x):
    return sum(x, F()) / len(x)


def evaluate(feature):
    records, summaries = [], []
    for metric in ['r'+str(d) for d in RADII] + ['functions', 'files']:
        data = []
        for t, group in feature.items():
            if any(v[0][metric] is None for v in group.values()):
                continue
            ab = pairs(group)
            a = [r[0][metric] for r in group.values() if r[0]['resolved']]
            b = [r[0][metric] for r in group.values() if not r[0]['resolved']]
            scores = [rank(x[0][metric], y[0][metric]) for x, y in ab]
            base = [rank(x[0]['r0'], y[0]['r0']) for x, y in ab]
            data.append(dict(instance_id=t, metric=metric, success=len(a), failure=len(b),
                             zero_success=a.count(0), full_failure=b.count(1),
                             delta=float(mean(a)-mean(b)), concordance=float(mean(scores)),
                             vs_exact=float(mean(scores)-mean(base))))
        records.extend(data)
        dif = np.array([r['vs_exact'] for r in data])
        summaries.append(dict(metric=metric, n=len(data),
                              **{k: sum(r[k] for r in data) for k in ('success', 'failure', 'zero_success', 'full_failure')},
                              **{k: np.mean([r[k] for r in data]) for k in ('delta', 'concordance', 'vs_exact')},
                              **interval(dif)))
    save('radii', summaries)
    save('radius_tasks', records)


def collision_table(feature):
    details, collisions = [], []
    for t, group in feature.items():
        ab = pairs(group)
        for name, key in [('files', lambda v: v[1]),
                          ('position', lambda v: v[2]),
                          ('both', lambda v: (v[1], v[2])),
                          ('recall', lambda v: v[0]['r0'])]:
            tied = [(x, y) for x, y in ab if key(x) == key(y)]
            details.append(dict(instance_id=t, representation=name, pairs=len(ab),
                                ties=len(tied), fraction=len(tied)/len(ab)))
            if name == 'both':
                for x, y in tied:
                    collisions.append(dict(instance_id=t, success=x[0]['submission'],
                                           failure=y[0]['submission'], positions=len(x[2]),
                                           hits=x[0]['hits'], targets=x[0]['targets']))
    save('collisions', collisions)
    save('ties', details)
    table = []
    for name in ('files', 'position', 'both', 'recall'):
        sub = [r for r in details if r['representation'] == name]
        frac = np.mean([r['fraction'] for r in sub])
        table.append(dict(representation=name, tasks_with_ties=sum(r['ties']>0 for r in sub),
                          ties=sum(r['ties'] for r in sub), pairs=sum(r['pairs'] for r in sub),
                          task_mean=frac, optimistic_bound=1-frac/2))
    save('bounds', table)


def main():
    feature = build(load_panels(), gold(), matrix())
    evaluate(feature)
    collision_table(feature)
    print('Scope and tolerance analyses complete')


if __name__ == '__main__':
    main()
