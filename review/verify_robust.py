"""Independent reconstruction of matched gaps and fixed-effects coefficients."""
import csv
from pathlib import Path
from collections import defaultdict
import numpy as np

OUT=Path(__file__).parent


def read(name):
    with (OUT/f'robust_{name}.csv').open(encoding='utf8') as f:
        return list(csv.DictReader(f))


def verify():
    rows=read('sizes')
    tasks=sorted({r['task'] for r in rows})
    agents=sorted({r['agent'] for r in rows})
    assert (len(rows),len(tasks),len(agents))==(2537,184,14)
    blocks=defaultdict(list)
    for r in rows:
        assert 0<=int(r['hits'])<=min(int(r['gold']),int(r['ref_budget']))
        assert sum(map(int,r['budget'].split('|')))==int(r['ref_budget'])
        assert abs(float(r['recall'])-int(r['hits'])/int(r['gold']))<1e-12
        if int(r['ref_budget'])>0:
            blocks[r['task'],r['budget']].append(r)
    # Aggregate cross-products from counts rather than enumerating pairs.
    totals=defaultdict(float)
    counts=defaultdict(int)
    for (task,b),group in blocks.items():
        x,y=[[float(r['recall']) for r in group if r['success']==s] for s in ('1','0')]
        if x and y:
            totals[task]+=sum(x)*len(y)-sum(y)*len(x)
            counts[task]+=len(x)*len(y)
    match={r['task']:r for r in read('tasks') if r['sample']=='same_budget'}
    assert set(counts)==set(match) and len(counts)==122
    for t,n in counts.items():
        assert int(match[t]['pairs'])==n and abs(totals[t]/n-float(match[t]['recall']))<1e-10
    # Full dummy matrix gives the same coefficients as the demeaned model.
    X=[[float(r['success'])]+[float(r['task']==t) for t in tasks]+
       [float(r['agent']==a) for a in agents[1:]]+
       [np.log1p(float(r[k])) for k in ['loc','files','hunks','new_files','ref_budget','ref_loc']]
       for r in rows]
    m=[r for r in read('models') if r['model']=='opportunity']
    Y=[[float(r[v['metric']]) for v in m] for r in rows]
    np.testing.assert_allclose(np.linalg.lstsq(X,Y,rcond=None)[0][0],[float(v['beta']) for v in m],atol=1e-9)
    leave=read('leave')
    assert len(leave)==200
    for r in leave:
        if r['metric']!='recall':
            continue
        g=defaultdict(lambda:[[],[]])
        for v in rows:
            if v[r['kind']]!=r['omit']:
                g[v['task']][int(v['success'])].append(float(v['recall']))
        d=[np.mean(y)-np.mean(x) for x,y in g.values() if x and y and len(x)+len(y)>=8]
        assert len(d)==int(r['tasks']) and abs(np.mean(d)-float(r['mean']))<1e-10
    print('Verified 2537 patches, 122 matched contrasts, 8 slopes and 25 deletions.')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    verify()
