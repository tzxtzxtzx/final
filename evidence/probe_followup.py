"""Post-hoc only. Keep v1/v2 measurements unchanged."""
import hashlib
import re
from probe_holdout import probes,rules,literals
from benchmark import load,write


def extra(s):
    pool = dict.fromkeys(dict(probes(s))['extended'])
    m = re.search('[a-zA-Z]',s)
    if m:
        i = m.start()
        pool[s[:i]+s[i].swapcase()+s[i+1:]] = None
    i = len(s)//2
    pool[s[:i]+('X' if s[i]!='X' else 'Y')+s[i+1:]] = None
    for i in range(1,len(s)):
        if s[i]!=s[i-1]:
            pool[s[:i-1]+s[i]+s[i-1]+s[i+1:]] = None
            break
    return list(pool)


def followup():
    from independence_scan import gold
    ref = gold()
    for r in load('probe_pool'):
        t=r['task']
        patch=ref[t]['test_patch']
        if hashlib.sha256(patch.encode()).hexdigest()!=r['patch']:
            raise ValueError('changed reference')
        for s in sorted(set(literals(patch,True))):
            ys = extra(s)
            key = hashlib.sha256(s.encode('utf8','surrogatepass')).hexdigest()
            for name,kind,accept in rules(s):
                first = next((i for i,y in enumerate(ys,1) if accept(y)!=(s==y)),0)
                yield dict(task=t,value=key,rule=name,kind=kind,cost=len(ys),first=first)


if __name__=='__main__':
    data=list(followup())
    write('probe_posthoc.csv',data)
    print(sum(r['cost'] for r in data if r['rule']=='equal'))
    print(sum(r['first']>0 for r in data if r['kind']=='weak'))
