"""Post hoc controls for structural coverage, coordinates and candidate diversity."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
import numpy as np

from corpus import HOME, IDS, ROOT, CACHE, gold, panel, positions, read, save
from sources import code
from structural import load, align_reference, sections
from choices import compare, direction, jac, rules, similarity, winners, success
from selection import labels, interval


def alignment(data):
    tasks = {r['instance_id']:r['status'] for r in read(HOME/'offset_tasks.csv')}
    ref, candidates = gold(), panel()
    files = defaultdict(dict)
    for t,f,k,_ in code(ref,tasks):
        files[t][f] = k
    clean, details = defaultdict(list), []
    for t,status in tasks.items():
        original = ref[t]['patch']
        parts = sections(original)
        if status=='shifted':
            for f,k in files[t].items():
                parts[f],_ = align_reference((CACHE/k).read_text(encoding='utf-8-sig'),parts[f])
        fixed = '\n'.join(f'diff --git a/{f} b/{f}\n'+'\n'.join(seq) for f,seq in parts.items())
        pos = positions(fixed)[2]
        gold_files = set(parts)
        group = data[t]
        target = group['reference']
        metrics = {}
        for m in IDS:
            d = group[m]
            paths, added, loc = positions(candidates[t][m])
            py = {(f,i) for f,i in loc if f not in added and f.endswith('.py')}
            if not d['structure'] or not target['structure']:
                continue
            metrics[m] = dict(position=F(len(loc & pos), len(loc | pos)),
                              py_only=F(len(py & pos), len(py | pos)),
                              structure=jac(d['structure'],target['structure']),
                              same_files=paths==gold_files, full_hunk=d['blank_tail']==0)
        solved = {m:int(t in labels(m)) for m in metrics}
        conditions = {'aligned':list(metrics),'no_shift':list(metrics) if status=='exact' else [],
                      'no_django':list(metrics) if not t.startswith('django__') else [],
                      'eight_usable':list(metrics) if len(metrics)==8 else [],
                      'same_files':[m for m in metrics if metrics[m]['same_files']],
                      'full_hunk':[m for m in metrics if metrics[m]['full_hunk']]}
        conditions.update({'omit_'+m:[k for k in metrics if m!=k] for m in IDS})
        for subset,keep in conditions.items():
            ab = list(product([m for m in keep if solved[m]],[m for m in keep if not solved[m]]))
            if not ab:
                continue
            item = dict(instance_id=t,subset=subset,pairs=len(ab))
            for k in ('position','py_only','structure'):
                item[k] = float(sum(direction(metrics[w][k],metrics[l][k]) for w,l in ab)/len(ab))
            details.append(item)
            clean[subset].append(item)
    save('adjusted_tasks',details)
    out=[]
    for subset,group in clean.items():
        for k in ('position','py_only'):
            out.append(dict(subset=subset,base=k,**compare([r['structure'] for r in group],
                                                         [r[k] for r in group])))
    save('adjusted',out)


def top_two(vote, truth, sim, weight):
    # Integrate over all ties at both decisions. No result is consulted in either rank.
    first = winners(vote)
    picked = []
    for m in first:
        peers = {j:v-weight*sim[m,j] for j,v in vote.items() if j!=m}
        second = winners(peers)
        picked.append(F(sum(truth[m] or truth[j] for j in second),len(second)))
    return sum(picked)/len(picked)


def diversity(data):
    scores = defaultdict(list)
    tasks = []
    for t,ps in data.items():
        if IDS[0] not in ps:
            continue
        group = {m:ps[m] for m in IDS}
        tasks.append(t)
        sim = {(m,j):similarity(group[m],group[j])['structure'] for m in IDS for j in IDS if m!=j}
        votes = rules(group)
        outcomes = {m:int(t in labels(m)) for m in IDS}
        for key in ('position','structure','half'):
            ref = success(votes[key],outcomes,2)
            for w in (F(0),F(1,10),F(1,4),F(1,2),F(1)):
                value = top_two(votes[key],outcomes,sim,w)
                if not w:
                    assert value==ref
                scores[key,w].append((float(value),float(ref)))
    rows=[]
    for (key,w),items in scores.items():
        rows.append(dict(first=key,penalty=float(w),**compare(*zip(*items))))
    save('diversity',rows)
    # Select a penalty by mean top-two success on OTHER repositories only.
    reps = [t.rsplit('-',1)[0] for t in tasks]
    baseline = {r['instance_id']:float(r['top2']) for r in read(HOME/'choices.csv') if r['method']=='history'}
    held, comparisons = [], []
    for key in ('position','structure','half'):
        grid = sorted(w for k,w in scores if k==key)
        best = {}
        for repo in sorted(set(reps)):
            train = [i for i,r in enumerate(reps) if r!=repo]
            best[repo] = max(grid,key=lambda w:round(sum(scores[key,w][i][0] for i in train),10))
        vals = []
        for i,t in enumerate(tasks):
            w = best[reps[i]]
            score, same = scores[key,w][i]
            held.append(dict(instance_id=t,first=key,penalty=float(w),top2=score,plain=same,history=baseline[t]))
            vals.append(score)
        for control, series in [('plain',[x[0] for x in scores[key,F(0)]]),('history',[baseline[t] for t in tasks])]:
            comparisons.append(dict(first=key,control=control,**compare(vals,series)))
    save('held_diversity',held)
    save('held_results',comparisons)


def main():
    data = load()
    alignment(data)
    diversity(data)


if __name__=='__main__':
    main()
