"""Post hoc equal-executed-size projection, not additional runs."""
from math import comb
from statistics import mean
from benchmark import load
from contrast import write


def probability(n,k,r):
    assert 0<=k<=n and 0<=r<=n
    return 1-comb(n-r,k)/comb(n,k)


def names(row):
    return set((row['fail']+'|'+row['error']).split('|'))-{''}


def analyze():
    labels={(r['task'],r['version']):r['methods'].split('|') for r in load('ast_labels')}
    count={(r['task'],r['version']):int(r['ran']) for r in load('ast_profiles')}
    runs={(r['task'],r['version'],r['mode']):r for r in load('ast_runs') if r['repeat']=='0'}
    rows=[]
    for p in load('ast_pairs'):
        if p['main']!='1':
            continue
        t,m=p['task'],p['mode']
        failures=names(runs[t,'B',m])
        b=[n for n in labels[t,'B']]
        for name in failures:
            assert b.count(name)==1,(t,name,b)
        old={n for n in labels[t,'A']}
        subset={n for n in labels[t,'D']}
        k,n=count[t,'A'],count[t,'B']
        rows.append(dict(task=t,mode=m,slots=k,pool=n,subsets=comb(n,k),
                         fail_methods=len(failures),old_hits=len(old&failures),
                         A=int(p['A']!='P'),B=int(p['B']!='P'),
                         projected=probability(n,k,len(failures)),predicted_D=int(bool(failures&subset)),
                         actual_D=int(p['budget']!='P')))
    return rows


if __name__=='__main__':
    rows=analyze()
    write('ast_budget.csv',rows)
    print('Expected detections',sum(r['projected'] for r in rows))
    print('Prediction disagreements',sum(r['predicted_D']!=r['actual_D'] for r in rows))
    print('Macro change',mean(mean(r['projected']-r['A'] for r in rows if r['task']==t)
                              for t in sorted({r['task'] for r in rows})))
    print('New-only gains',sum(r['B'] and not r['A'] and not r['old_hits'] for r in rows))
