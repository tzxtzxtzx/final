"""Candidate-only features and separate retrospective comparisons to the reference."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import combinations, product
from math import comb
import numpy as np

from corpus import IDS, LEGACY, ROOT, read, save
from structural import load
from selection import labels, interval, winners, cross_repo
from placebo import permutation

KEYS = ('position', 'existing', 'text', 'structure', 'shape')


def jac(a, b):
    if len(a) > len(b):
        a, b = b, a
    common = sum(min(n, b.get(k, 0)) for k, n in a.items())
    total = sum(a.values())+sum(b.values())-common
    return F(common, total) if total else F(0)


def similarity(a, b):
    s = {k: jac(a[k], b[k]) for k in KEYS}
    for key in ('structure','shape'):
        if not a[key] or not b[key]:
            s[key] = s['position']
    s['half'] = (s['position'] + s['structure'])/2
    return s


def rules(candidates):
    """Only candidate features are passed here. No gold, outcome or submission history."""
    sets = tuple(candidates)
    n = len(sets)
    vote = {k: dict.fromkeys(sets, F()) for k in KEYS+('half',)}
    for m, k in combinations(sets, 2):
        for rep, val in similarity(candidates[m], candidates[k]).items():
            vote[rep][m] += val/(n-1)
            vote[rep][k] += val/(n-1)
    for name, a, b in [('tie_ast', 'position', 'structure'), ('tie_text', 'position', 'text')]:
        vote[name] = {m: (vote[a][m], vote[b][m]) for m in sets}
    for weight in (1, 3):
        vote[f'ast_{weight}of4'] = {m: (weight*vote['structure'][m]+(4-weight)*vote['position'][m])/4
                                    for m in sets}
    return vote


def success(rule, truth, k=1):
    """Probability of any passing candidate among top k, uniform ties without replacement."""
    for v in sorted(set(rule.values()), reverse=True):
        g = [truth[i] for i in rule if rule[i] == v]
        if k <= len(g):
            return 1-F(comb(len(g)-sum(g), k), comb(len(g), k))
        if any(g):
            return F(1)
        k -= len(g)
    raise ValueError('invalid k')


def direction(x, y):
    return F(1) if x>y else F(0) if x<y else F(1, 2)


def compare(v, ref):
    d = np.array(v)-np.array(ref)
    return dict(n=len(v), mean=np.mean(v), baseline=np.mean(ref), diff=np.mean(d),
                gain=sum(d>0), loss=sum(d<0), **interval(d))


def choices(data):
    # Explicitly strip the reference and historical submissions before computing votes.
    panels = {t: {m: group[m] for m in IDS} for t, group in data.items() if IDS[0] in group}
    assert len(panels)==359
    scores = {t: rules(g) for t, g in panels.items()}
    truth = {t: {m: int(t in labels(m)) for m in IDS} for t in panels}
    train = cross_repo(panels, truth, IDS)
    prev = {r['instance_id']: r for r in read(ROOT/'boundaries/choices.csv')}
    rows, raw = [], []
    for t, vote in scores.items():
        repo = t.rsplit('-', 1)[0]
        assert set(winners(vote['position'])) == set(prev[t]['selected'].split('|'))
        vote['history'] = train[repo]
        for k in ('position','half','structure'):
            vote[k+'_history'] = {m:(vote[k][m], train[repo][m]) for m in IDS}
        vote['history_half'] = {m:(train[repo][m], vote['half'][m]) for m in IDS}
        for m in IDS:
            raw.append(dict(instance_id=t, submission=m, resolved=truth[t][m],
                            **{k: float(vote[k][m]) for k in KEYS+('half',)}))
        for name, rule in vote.items():
            pick = winners(rule)
            rows.append(dict(instance_id=t, repo=repo, method=name, ties=len(pick),
                             chosen='|'.join(pick), complete=int(all(d['structure'] for d in panels[t].values())),
                             **{'top'+str(k):float(success(rule,truth[t],k)) for k in range(1,4)}))
    save('votes', raw)
    save('choices', rows)
    summaries, perm = [], []
    base = {r['instance_id']:r for r in rows if r['method']=='position'}
    for name in vote:
        part = [r for r in rows if r['method']==name]
        for label, group in [('all',part), ('without_django',[r for r in part if r['repo']!='django__django']),
                             ('tied',[r for r in part if base[r['instance_id']]['ties']>1]),
                             ('all_ast',[r for r in part if r['complete']])]:
            if not group:
                continue
            for k in ('top1','top2','top3') if label=='all' else ('top1',):
                x, b = zip(*[(r[k],base[r['instance_id']][k]) for r in group])
                summaries.append(dict(sample=label, method=name, target=k,
                                      unique=sum(r['ties']==1 for r in group), **compare(x,b)))
        if name in ('position','structure','text','half','tie_ast'):
            a = np.array([[int(m in r['chosen'].split('|'))/r['ties'] for m in IDS] for r in part])
            b = np.array([[truth[r['instance_id']][m] for m in IDS] for r in part])
            perm.append(dict(method=name, **permutation(a,b,np.array([r['repo'] for r in part]))))
    save('selection', summaries)
    save('placebo', perm)
    return truth


def retrospective(data, truth):
    groups = {r['instance_id']:r['sample'] for r in LEGACY}
    groups.update({t:'panel' for t in truth})
    labels_old = {(r['instance_id'],r['agent']):int(r['status']=='success') for r in LEGACY}
    rows, task_scores, collisions = [], [], []
    for t, ps in data.items():
        ref = ps['reference']
        rank, outcome, clean = {}, {}, {}
        for m, f in ps.items():
            if m == 'reference':
                continue
            outcome[m] = truth[t][m] if t in truth else labels_old[t,m]
            rank[m] = similarity(f,ref)
            clean[m] = bool(f['structure'] and ref['structure'])
            exact = int(f['whole']==ref['whole']) if f['whole'] and ref['whole'] else None
            rows.append(dict(sample=groups[t], instance_id=t, submission=m, resolved=outcome[m],
                             ast_usable=int(clean[m]), same_py_ast=exact, omitted=f['omitted']+ref['omitted'],
                             **{k:float(v) for k,v in rank[m].items()}))
        pairs = list(product([m for m in rank if outcome[m]], [m for m in rank if not outcome[m]]))
        for w, l in pairs:
            if ps[w]['position']==ps[l]['position']:
                collisions.append(dict(sample=groups[t], instance_id=t, winner=w, loser=l,
                                       both_ast=int(clean[w] and clean[l]),
                                       same_py_ast=int(ps[w]['whole']==ps[l]['whole']) if clean[w] and clean[l] else None,
                                       **{k:float(direction(rank[w][k],rank[l][k])) for k in ('text','structure')}))
        for setting, subset in [('all',pairs), ('ast',[(w,l) for w,l in pairs if clean[w] and clean[l]]),
                                ('equal_position',[(w,l) for w,l in pairs if rank[w]['position']==rank[l]['position']]),
                                ('same_sites',[(w,l) for w,l in pairs if ps[w]['position']==ps[l]['position']])]:
            if subset:
                task_scores.append(dict(sample=groups[t], instance_id=t, setting=setting, pairs=len(subset),
                                        **{k:float(sum(direction(rank[w][k],rank[l][k]) for w,l in subset)/len(subset))
                                           for k in KEYS+('half',)}))
    save('reference', rows)
    save('same_sites', collisions)
    save('within_task', task_scores)
    result = []
    for s, a in sorted({(r['sample'],r['setting']) for r in task_scores}):
        part = [r for r in task_scores if r['sample']==s and r['setting']==a]
        for k in KEYS+('half',):
            result.append(dict(sample=s, setting=a, method=k, pairs=sum(r['pairs'] for r in part),
                               **compare([r[k] for r in part],[r['position'] for r in part])))
    save('comparison',result)


def main():
    data = load()
    truth = choices(data)
    retrospective(data, truth)


if __name__ == '__main__':
    main()
