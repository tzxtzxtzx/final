"""Offline sensitivity and held-out evaluation of minimum covers."""
from collections import Counter, defaultdict
from benchmark import load, write
from coverage_analysis import aggregate, profile, minimum


def holdout(sets,i):
    # Distinguish unavoidable hits from arbitrary choices among optimal sets.
    test=sets[i]
    train=sets[:i]+sets[i+1:]
    size=minimum(train)
    without=[s-test for s in train]
    if not all(without) or minimum(without)>size:
        return 'all'
    if any(1+minimum([s for s in train if k not in s])==size for k in test):
        return 'some'
    return 'none'


def main():
    fam=defaultdict(dict)
    for r in load('coverage_labels'):
        fam[r['task']][r['label']]=r['family']
    logs={(r['task'],r['patch']):r['tier'] for r in load('coverage_logs')}
    raw=load('coverage_records')
    result=[]
    held=[]
    for common in (False,True):
        data=list(aggregate(raw,common))
        for cohort in ('all','extension','prior'):
            rows=[(t,items) for t,items in data if cohort=='all' or items[0]['group']==cohort]
            for clean in (False,True):
                c=Counter()
                repos=set()
                direct_repos=set()
                for t,items in rows:
                    rs=[r for r in items if not clean or logs.get((t,r['patch'])) not in ('network','unconfirmed')]
                    if not rs:
                        continue
                    repos.add(t.split('__')[0])
                    stats,sets=profile(rs,fam[t])
                    c.update(stats)
                    c['tasks']+=1
                    c['affected']+=int(bool(sets))
                    c['sole_tasks']+=int(bool(stats['sole']))
                    direct=sum(logs.get((t,r['patch']))=='direct' for r in rs)
                    c['direct']+=direct
                    c['direct_tasks']+=int(bool(direct))
                    if direct:
                        direct_repos.add(t.split('__')[0])
                    if not common and cohort=='all':
                        patches=[r['patch'] for r in rs if not r['target_fail'] and r['reg_fail']]
                        if len(sets)>=2:
                            for i,p in enumerate(patches):
                                held.append(dict(clean=int(clean),task=t,patch=p,train=len(sets)-1,
                                                 outcome=holdout(sets,i)))
                result.append(dict(panel='common' if common else 'all',cohort=cohort,clean=int(clean),
                                   repos=len(repos),direct_repos=len(direct_repos),**c))
    write('coverage_sensitivity.csv',result)
    write('coverage_holdout.csv',held)
    for flag in (0,1):
        part=[r for r in held if r['clean']==flag]
        print(flag,len(set(r['task'] for r in part)),Counter(r['outcome'] for r in part))


if __name__=='__main__':
    main()
