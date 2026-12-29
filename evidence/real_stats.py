"""Compare official test methods within task on identical mutants and patches."""
from collections import defaultdict,Counter
from itertools import combinations
from statistics import mean
import numpy as np
from benchmark import load
from contrast import write


def compare():
    patches={(r['task'],r['patch']):r for r in load('real_patches')}
    observed=defaultdict(dict)
    for r in load('real_matched'):
        key=r['task'],r['patch']
        if patches[key]['status']=='failure':
            observed[r['task'],r['method']][r['patch']]=(r['kind'],int(r['failed']))
    by=defaultdict(list)
    for r in load('real_mutations'):
        by[r['task']].append(r)
    pairs=[]
    for t,methods in by.items():
        for x,y in combinations(methods,2):
            common=set(x['modes'].split('|'))&set(y['modes'].split('|'))
            if not common:
                continue
            def hits(r):
                return len(set(r['killed'].split('|'))&common)
            a,b=sorted([x,y],key=hits)
            low,high=observed[t,a['method']],observed[t,b['method']]
            for key in sorted(set(low)&set(high)):
                p=patches[t,key]
                rate=int(p['passed'])/(int(p['passed'])+int(p['target'])+int(p['regression']))
                pairs.append(dict(task=t,source=x['source'],patch=key,low=a['method'],high=b['method'],
                                  low_kind=low[key][0],high_kind=high[key][0],mutants=len(common),
                                  low_hits=hits(a),high_hits=hits(b),low_failed=low[key][1],
                                  high_failed=high[key][1],pass_fraction=rate))
    return pairs


def estimate(rows,scope):
    by=defaultdict(lambda:defaultdict(list))
    for r in rows:
        if r['low_hits']!=r['high_hits']:
            by[r['task']][r['low'],r['high']].append(r['high_failed']-r['low_failed'])
    details=[]
    for task,groups in sorted(by.items()):
        d=[mean(q) for q in groups.values()]
        details.append(dict(scope=scope,task=task,pairs=len(groups),observations=sum(map(len,groups.values())),
                            better=sum(x>0 for x in d),tie=d.count(0),worse=sum(x<0 for x in d),gap=mean(d)))
    z=[r['gap'] for r in details]
    lo=hi=mn=mx=''
    if len(z)>1:
        lo,hi=np.percentile(np.random.default_rng(2026).choice(z,(10000,len(z))).mean(axis=1),[2.5,97.5])
        omit=[mean(z[:i]+z[i+1:]) for i in range(len(z))]
        mn,mx=min(omit),max(omit)
    result=dict(scope=scope,tasks=len(z),pairs=sum(r['pairs'] for r in details),
                observations=sum(r['observations'] for r in details),better=sum(x>0 for x in z),
                tie=z.count(0),worse=sum(x<0 for x in z),gap=mean(z) if z else '',
                low=lo,high=hi,omit_min=mn,omit_max=mx)
    return result,details


def main():
    rows=compare()
    same=[r for r in rows if r['low_kind']==r['high_kind']]
    agents={(p['task'],p['patch']):p['agents'].split('|') for p in load('real_patches')}
    omissions=[]
    for config in load('real_configs'):
        name=config['agent']
        subset=[r for r in same if name not in agents[r['task'],r['patch']]]
        omissions.append(estimate(subset,name)[0])
    write('real_omit_agent.csv',omissions)
    equality=[]
    for t in sorted({r['task'] for r in same}):
        ties=[r for r in same if r['task']==t and r['low_hits']==r['high_hits']]
        equality.append(dict(task=t,ties=len(ties),discordant=sum(
            r['low_failed']!=r['high_failed'] for r in ties)))
    write('real_equal.csv',equality)
    bins=defaultdict(list)
    for r in rows:
        if r['low_hits']!=r['high_hits']:
            key=tuple(r[c] for c in ('task','low','high','low_kind','high_kind','mutants','low_hits','high_hits'))
            bins[key].append(r)
    write('real_comparisons.csv',[dict(task=t,low=l,high=h,low_kind=lk,high_kind=hk,mutants=m,
            low_hits=a,high_hits=b,versions=len(group),low_failed=sum(r['low_failed'] for r in group),
            high_failed=sum(r['high_failed'] for r in group)) for (t,l,h,lk,hk,m,a,b),group in bins.items()])
    unique={}
    for p in sorted(load('real_patches'),key=lambda x:x['patch']):
        if p['status']=='failure' and p['fingerprint']:
            unique.setdefault((p['task'],p['fingerprint']),p['patch'])
    dedup=set(unique.values())
    groups={'all':lambda r:True,'same_role':lambda r:r['low_kind']==r['high_kind'],
            'regression':lambda r:r['low_kind']==r['high_kind']=='regression',
            'target':lambda r:r['low_kind']==r['high_kind']=='target',
            'cross_role':lambda r:r['low_kind']!=r['high_kind'],
            'pass_above_10pct':lambda r:r['pass_fraction']>.1,
            'same_above_10pct':lambda r:r['pass_fraction']>.1 and r['low_kind']==r['high_kind'],
            'ast':lambda r:r['source']=='ast','manual':lambda r:r['source']=='manual',
            'no_django':lambda r:not r['task'].startswith('django')}
    groups['same_dedup']=lambda r:r['patch'] in dedup and r['low_kind']==r['high_kind']
    for name in ('ast','manual'):
        groups['same_'+name]=lambda r,name=name:r['source']==name and r['low_kind']==r['high_kind']
    out,details=[],[]
    for scope,filter_ in groups.items():
        result,part=estimate([r for r in rows if filter_(r)],scope)
        out.append(result)
        details.extend(part)
    write('real_summary.csv',out)
    write('real_tasks.csv',details)
    print(len(rows),len({r['patch'] for r in rows if r['low_hits']!=r['high_hits']}))


if __name__=='__main__':
    main()
