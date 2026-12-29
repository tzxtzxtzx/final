"""Recompute single-label loss from the released result counts."""
from collections import Counter, defaultdict
from benchmark import load, write


def summarize(records,mode):
    groups=defaultdict(list)
    for r in records:
        groups[r['task']].append(r)
    for t,rows in sorted(groups.items()):
        usable=[r for r in rows if r['status']=='ok']
        if not usable:
            continue
        if mode=='complete' and len(usable)!=13:
            continue
        if mode!='all' and len({r['labels'] for r in usable})!=1:
            continue
        conflict=set()
        unique={}
        for r in usable:
            key=r['patch']
            if key in unique:
                if any(unique[key][k]!=r[k] for k in ('resolved','nf','nr','sole','labels')):
                    conflict.add(key)
            unique[key]=r
        for key in conflict:
            unique.pop(key)
        tests=Counter(r['sole'] for r in unique.values() if r['sole'])
        failures=[r for r in unique.values() if r['resolved']=='0']
        yield dict(mode=mode,task=t,records=len(usable),conflict=len(conflict),patches=len(unique),failed=len(failures),
                   regression_only=sum(r['nf']=='0' for r in failures),sole=sum(tests.values()),
                   distinct=len(tests),maximum=max(tests.values(),default=0))


if __name__=='__main__':
    data=load('scope_distribution')
    results=[]
    print(Counter(r['status'] for r in data))
    for mode in ('all','aligned','complete'):
        rows=list(summarize(data,mode))
        results.extend(rows)
        for omit in (False,True):
            g=[r for r in rows if not omit or not r['task'].endswith('22871')]
            print(mode,omit,len(g),*[sum(r[k] for r in g) for k in
                  ('records','patches','failed','regression_only','sole','distinct')],
                  sum(r['sole']>0 for r in g),len({r['task'].split('__')[0] for r in g if r['sole']}))
        print([(r['task'].split('__')[1],r['sole'],r['maximum']) for r in rows if r['sole']])
    write('scope_tasks.csv',results)
