"""Offline test loss audit. Uses reviewed tables, never imports target projects."""
from collections import defaultdict, Counter
from benchmark import load, write


def classify(ref, before, after, outcomes, skipped):
    if ref != ('P','P') or skipped[0]!=skipped[1]:
        return 'review'
    if not before or before.keys()!=after.keys():
        return 'insufficient'
    if any(v not in ('P','F','E') for v in [*before.values(),*after.values(),*outcomes]):
        return 'review'
    if outcomes!=('F','P'):
        return 'review' if 'E' in outcomes else 'no_loss_seen'
    if before==after:
        return 'same_vector_loss'
    if list(before.values()).count('P')==list(after.values()).count('P'):
        return 'same_score_loss'
    return 'loss'


def historical():
    out=[]
    for p in load('panel_audit'):
        if p['status']!='failure':
            continue
        t=p['task'].split('-')[-1]
        source='matrix_scores' if t=='13124' else 'ast_pairs'
        vectors=[{},{}]
        for r in load(source):
            if r['task']!=t:
                continue
            if source=='matrix_scores' and r['version'] in 'AB':
                vectors['AB'.index(r['version'])]={m:r[m] for m in ('m1','m2','m3')}
            # The original "main" filter requires both versions to accept the
            # patch. Conditioning on that would remove every loss by design.
            elif source=='ast_pairs' and {r['A'],r['B']} <= {'P','F','E'}:
                for v,name in zip(vectors,'AB'):
                    v[r['mode']]=r[name]
        def pair(field):
            return tuple(p[v+'_'+field] for v in 'AB')
        flag=classify(pair('ref'),*vectors,pair('agent'),pair('skipped'))
        out.append(dict(task=p['task'],patch=p['patch'],match=p['match'],flag=flag,
                        A='|'.join(vectors[0].values()),B='|'.join(vectors[1].values()),
                        observed='>'.join(pair('agent')),G=p['G_agent']))
    return out


def project(methods):
    """Remove one method, holding the remaining observed outcomes fixed."""
    freq=Counter(k for killed,_ in methods.values() for k in killed)
    failed=sum(f for _,f in methods.values())
    for name,(killed,f) in methods.items():
        drop=sum(freq[k]==1 for k in killed)
        yield name,len(freq),drop,int(f and failed==1)


def simulate():
    patches={(r['task'],r['patch']):r for r in load('real_patches') if r['status']=='failure'}
    tests={(r['task'],r['method']):r for r in load('real_mutations')}
    groups=defaultdict(dict)
    for r in load('real_matched'):
        t,k,name=r['task'],r['patch'],r['method']
        if (t,k) not in patches:
            continue
        m=tests[t,name]
        for scope in ['all',r['kind']]:
            groups[t,k,scope,m['modes']][name]=(set(m['killed'].split('|'))-{''},int(r['failed']))
    out=[]
    for (t,k,scope,modes),methods in sorted(groups.items()):
        if len(methods)<2:
            continue
        p=patches[t,k]
        for name,hits,drop,lost in project(methods):
            out.append(dict(task=t,patch=k,agents=p['agents'],scope=scope,method=name,size=len(methods),
                            modes=modes,hits=hits,drop=drop,lost=lost,
                            other=int(p['target'])+int(p['regression'])-methods[name][1],
                            baseline=sum(f for _,f in methods.values()),
                            fingerprint=p['fingerprint'],members=tuple(sorted(methods))))
    return out


def validate(rows):
    # Only score the exact same observed panel across distinct configurations.
    by=defaultdict(list)
    for r in rows:
        by[r['task'],r['scope'],r['method'],r['members']].append(r)
    for group in by.values():
        for r in group:
            others=[s for s in group if set(s['agents'].split('|')).isdisjoint(r['agents'].split('|'))
                    and s['fingerprint'] and r['fingerprint'] and s['fingerprint']!=r['fingerprint']]
            r['support']=len(others)
            r['warn']=int(any(s['lost'] for s in others)) if others else ''


def summary(rows):
    for scope in ['all','role']:
        for name,cond in [('any',lambda r:True),('positive',lambda r:r['hits']>0),
                          ('outside',lambda r:r['hits']>0 and r['other']>0)]:
            pool=[r for r in rows if (r['scope']=='all')==(scope=='all') and not r['drop'] and cond(r)]
            flagged=[r for r in pool if r['lost']]
            valid=[r for r in pool if r['support']]
            yield dict(scope=scope,condition=name,trials=len(pool),losses=len(flagged),
                       exposed=sum(r['baseline']>0 for r in pool),
                       patches=len({r['patch'] for r in flagged}),tasks=len({r['task'] for r in flagged}),
                       configs=len({r['agents'] for r in flagged}),supported=len(valid),
                       tp=sum(r['lost'] and r['warn'] for r in valid),
                       fp=sum(not r['lost'] and r['warn'] for r in valid),
                       fn=sum(r['lost'] and not r['warn'] for r in valid))


if __name__=='__main__':
    rows=simulate()
    validate(rows)
    write('decay_history.csv',historical())
    write('decay_summary.csv',list(summary(rows)))
    write('decay_cases.csv',[{k:v for k,v in r.items() if k not in ('members','fingerprint')}
                             for r in rows if r['lost'] and not r['drop']])
