"""Post-review analyses on the original task identities."""
from benchmark import load,write,OUT
from csv import DictReader
import numpy as np


def terminal():
    with (OUT.parent/'review/final_runs.csv').open(encoding='utf-8-sig') as f:
        runs=list(DictReader(f))
    lookup={(s['task'],s['step']):s for s in load('snapshots')}
    for r in runs:
        if r['sample']!='original' or r['agent']!='sweagent' or r['terminal_pass']!='1':
            continue
        t,k=r['task'],r['terminal_step']
        s=lookup.get((t,k),{})
        yield dict(task=t,step=k,status=r['status'],summary=s.get('summary','missing'),
                   stable=s.get('stable',''),source=s.get('source_equal',''),
                   tests=s.get('test_equal',''),both=s.get('same_both',''))


def budget():
    rows=load('task_differences')
    def column(key):
        return {r['task']:float(r['gap'])*100 for r in rows if r['joint']=='1' and r['condition']==key}
    first,last=column('same_budget'),column('same_budget_loc')
    assert first.keys()==last.keys() and len(first)==24
    d=np.array([last[k]-first[k] for k in sorted(first)])
    low,high=np.percentile(np.random.default_rng(2026).choice(d,(10000,len(d))).mean(axis=1),[2.5,97.5])
    return dict(n=len(d),change=d.mean(),low=low,high=high)


if __name__=='__main__':
    write('paired_terminal.csv',list(terminal()))
    write('paired_budget.csv',[budget()])
