"""Recompute fixed-task contrasts and partition same-budget differences without changing weights."""
from collections import defaultdict
from itertools import product
from pathlib import Path
from statistics import mean
import csv
import numpy as np

OUT = Path(__file__).resolve().parent


def read(name):
    with (OUT.parent/'review'/name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def write(name, data):
    with (OUT/name).open('w',encoding='utf8',newline='') as f:
        w = csv.DictWriter(f,fieldnames=data[0],lineterminator='\n')
        w.writeheader()
        w.writerows(data)


def partition(pairs):
    rows = []
    for a,b in pairs:
        x,y = float(a['recall']), float(b['recall'])
        rows.append([x-y,int(x>0)-int(y>0),x if y==0 else 0,-y if x==0 else 0,
                     x-y if x*y>0 else 0])
    gap,hit,only_s,only_f,both = map(mean,zip(*rows))
    return dict(gap=gap,hit_gap=hit,success_alone=only_s,failure_alone=only_f,
                one_side=only_s+only_f,both=both)


def main():
    groups = defaultdict(list)
    for r in read('robust_sizes.csv'):
        groups[r['task']].append(r)
    prev = {(r['task'],r['sample']):r for r in read('robust_tasks.csv')}
    tasks = []
    for t,g in sorted(groups.items()):
        cross = list(product([x for x in g if x['success']=='1'],[x for x in g if x['success']=='0']))
        same = [(a,b) for a,b in cross if a['budget']==b['budget'] and int(a['ref_budget'])>0]
        joint = [(a,b) for a,b in same if a['loc']==b['loc']]
        for key,subset in [('all',cross),('same_budget',same),('same_budget_loc',joint)]:
            if not subset:
                continue
            stats = partition(subset)
            ref = prev[t,key]
            if int(ref['pairs'])!=len(subset) or abs(float(ref['recall'])-stats['gap'])>1e-10:
                raise ValueError((t,key))
            tasks.append(dict(task=t,condition=key,pairs=len(subset),gold=g[0]['gold'],
                              matched=int(bool(same)),joint=int(bool(joint)),**stats))
    write('task_differences.csv',tasks)
    output = []
    for group in ('matched','joint','one_position','multiple_positions'):
        for key in ('all','same_budget','same_budget_loc'):
            if group!='joint' and key=='same_budget_loc':
                continue
            v = [r for r in tasks if r['condition']==key and r['matched'] and
                 (group!='joint' or r['joint']) and (group!='one_position' or int(r['gold'])==1)
                 and (group!='multiple_positions' or int(r['gold'])>1)]
            idx = np.random.default_rng(2026).integers(len(v),size=(10000,len(v)))
            for m in stats:
                values = np.array([r[m] for r in v])*100
                lo,hi = np.percentile(values[idx].mean(axis=1),[2.5,97.5])
                output.append(dict(group=group,condition=key,metric=m,n=len(v),pairs=sum(r['pairs'] for r in v),
                                   mean=values.mean(),lo=lo,hi=hi))
    write('contrasts.csv',output)


if __name__=='__main__':
    main()
