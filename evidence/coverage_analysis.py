"""Offline test removal and substitution analysis. Retain all target tests."""
from collections import defaultdict, Counter
from benchmark import load, write

COMMON={'sweagent','openhands','live_gemini','agentless'}


def minimum(sets):
    """Exact minimum number of labels hitting every failed patch, <=13 patches."""
    masks=defaultdict(int)
    for i,s in enumerate(sets):
        if not s:
            raise ValueError('No failing label')
        for label in s:
            masks[label]|=1<<i
    costs={0:0}
    for m in set(masks.values()):
        for k,v in list(costs.items()):
            costs[k|m]=min(costs.get(k|m,999),v+1)
    return costs[(1<<len(sets))-1]


def aggregate(rows,common=False):
    groups=defaultdict(list)
    for r in rows:
        if r['status']=='ok':
            groups[r['task']].append(r)
    for t,items in sorted(groups.items()):
        if len({r['labels'] for r in items})!=1:
            continue
        keyed=defaultdict(list)
        for r in items:
            keyed[r['patch']].append(r)
        # Drop even if a conflicting configuration is outside the common panel.
        valid=[v for v in keyed.values() if len({(r['target_fail'],r['reg_fail']) for r in v})==1]
        if common:
            valid=[[r for r in v if r['agent'] in COMMON] for v in valid]
            valid=[v for v in valid if v]
            if {r['agent'] for v in valid for r in v}!=COMMON:
                continue
        if valid:
            yield t,[v[0] for v in valid]


def profile(rows,family):
    counts=Counter()
    failures=[]
    for r in rows:
        s=set(r['reg_fail'].split('|')) if r['reg_fail'] else set()
        if r['target_fail']:
            counts['both' if s else 'target_only']+=1
        elif s:
            failures.append(s)
            counts['sole' if len(s)==1 else 'same_family' if len({family[k] for k in s})==1
                   else 'cross_family']+=1
        else:
            counts['passed']+=1
    result={k:counts[k] for k in ('passed','target_only','both','sole','same_family','cross_family')}
    result.update(patches=len(rows),failed=len(rows)-counts['passed'],reg_only=len(failures),
                  minimum=minimum(failures))
    return result,failures


def substitutes(sets):
    for k in sorted(set().union(*sets)):
        hits=[s-{k} for s in sets if k in s]
        loss=hits.count(set())
        common=set.intersection(*hits)
        yield dict(label=k,hits=len(hits),lost=loss,alternatives=len(common),
                   kind='unique' if loss else 'single' if common else 'joint')


def main():
    data=load('coverage_records')
    labels=defaultdict(dict)
    for r in load('coverage_labels'):
        labels[r['task']][r['label']]=r['family']
    detail=[]
    subs=[]
    for mode in ('all','common'):
        for t,rows in aggregate(data,mode=='common'):
            stats,failures=profile(rows,labels[t])
            detail.append(dict(mode=mode,task=t,group=rows[0]['group'],**stats))
            if mode=='all':
                subs.extend(dict(task=t,**r) for r in substitutes(failures))
    write('coverage_tasks.csv',detail)
    write('coverage_substitutes.csv',subs)
    print(Counter(r['status'] for r in data),Counter(r['kind'] for r in subs))
    for mode in ('all','common'):
        for group in ('prior','extension','all'):
            g=[r for r in detail if r['mode']==mode and group in (r['group'],'all')]
            print(mode,group,len(g),*[sum(r[k] for r in g) for k in stats],
                  sum(bool(r['sole']) for r in g),sum(bool(r['reg_only']) for r in g))


if __name__=='__main__':
    main()
