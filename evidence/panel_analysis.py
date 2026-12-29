"""Offline paired audit. No source patches or test programs are loaded."""
from collections import defaultdict, Counter
from itertools import combinations
from statistics import mean
from real_stats import compare, estimate, load, write


def mutation_checks():
    failures={(p['task'],p['patch']):int(p['target'])+int(p['regression'])
              for p in load('real_patches')}
    rows=[r for r in compare() if r['low_kind']==r['high_kind']]
    for r in rows:
        r['outside']=failures[r['task'],r['patch']]-r['low_failed']-r['high_failed']
        assert r['outside']>=0
    out=[]
    for n in [0,1,2]:
        for m in [1,2,3]:
            sample=[r for r in rows if r['outside']>=n and r['mutants']>=m]
            result,_=estimate(sample,f'outside{n}_mutants{m}')
            result['patches']=len({(r['task'],r['patch']) for r in sample if r['low_hits']!=r['high_hits']})
            out.append(result)
    write('panel_checks.csv',out)


def judge(a,b,status):
    if a['ref']!='P' or b['ref']!='P':
        return 'reference_review'
    if status!='failure':
        return 'success_control'
    return {('F','P'):'lost',('P','F'):'gained',('P','P'):'both_pass',
            ('F','F'):'both_fail'}.get((a['agent'],b['agent']),'unresolved')


def controls():
    reports={(r['task'],r['patch']):r for r in load('real_patches')}
    profiles={(r['task'],r['version']):r for r in load('ast_profiles')}
    out=[]
    for s in load('ast_sample'):
        if s['selected']!='1':
            continue
        t=s['task']
        p=reports[t,s['agent']]
        assert 'openhands' in p['agents'].split('|')
        for version in 'ABG':
            profile=profiles[t.split('-')[-1],version]
            out.append(dict(instance=t,patch=s['agent'],archive=p['status'],**profile))
    write('panel_controls.csv',out)
    sc='scikit-learn__scikit-learn-13124'
    p=next(p for p in reports.values() if p['task']==sc and p['agents']=='sweagent')
    runs=[r for r in load('matrix_runs') if r['task']=='13124' and r['mode']=='agent']
    assert len(runs)==3 and all(r['source_blob'].startswith('8783444f1') for r in runs)
    out.extend(dict(instance=sc,patch=p['patch'],archive=p['status'],**r)
               for r in load('matrix_scores') if r['task']=='13124')
    audit=[]
    for task in sorted({r['instance'] for r in out}):
        v={r['version']:r for r in out if r['instance']==task}
        a,b=v['A'],v['B']
        row=dict(task=task,patch=a['patch'],match='blob_prefix' if task==sc else 'patch_sha256',
                 status=a['archive'],decision=judge(a,b,a['archive']))
        for name,r in v.items():
            for key in ['agent','base','ref','skipped','detected','eligible']:
                row[name+'_'+key]=r[key]
            row[name+'_rate']=int(r['detected'])/int(r['eligible']) if int(r['eligible']) else ''
        audit.append(row)
    write('panel_audit.csv',audit)


def holdout(vectors):
    """Score each method on other failed patches, then compare on the withheld patch."""
    n=len(vectors[0]['vector'])
    total=[sum(int(v['count']) for v in vectors if v['vector'][i]=='F') for i in range(n)]
    for a,b in combinations(vectors,2):
        if a['role']!=b['role']:
            continue
        common=[(i,x,y) for i,(x,y) in enumerate(zip(a['vector'],b['vector'],strict=True))
                if '?' not in (x,y)]
        if len(common)<2:
            continue
        delta=sum((x=='F')-(y=='F') for _,x,y in common)
        for i,x,y in common:
            d=(x=='F')-(y=='F')
            train=delta-d
            if train:
                yield i,a['role'],len(common)-1,total[i]-(x=='F')-(y=='F'),d*(1 if train>0 else -1),int(a['count'])*int(b['count'])


def external():
    records=load('panel_records')
    tasks=defaultdict(dict)
    by=defaultdict(list)
    for r in records:
        if r['status']!='conflict':
            tasks[r['task']][r['patch']]=r['status']
    for r in load('panel_vectors'):
        by[r['task']].append(r)
    detail=[]
    for task,vs in sorted(by.items()):
        keys=sorted(k for k,v in tasks[task].items() if v=='failure')
        assert all(len(v['vector'])==len(keys) for v in vs)
        bins=defaultdict(Counter)
        for i,role,n,outside,d,w in holdout(vs):
            for name,keep in [('all',True),('outside',outside>0),('strict',outside>0 and n>=2)]:
                if keep:
                    bins[name,i,role][d]+=w
        for (scope,i,role),c in sorted(bins.items()):
            detail.append(dict(scope=scope,task=task,patch=keys[i],role=role,
                               wins=c[1],ties=c[0],losses=c[-1],gap=(c[1]-c[-1])/sum(c.values())))
    write('panel_holdout.csv',detail)
    summary=[]
    for repo in ['ALL']+sorted({t.split('__')[0] for t in tasks}):
        subset=[t for t in tasks if repo=='ALL' or t.startswith(repo+'__')]
        for scope in ['all','outside','strict']:
            patches=defaultdict(list)
            for r in detail:
                if r['task'] in subset and r['scope']==scope:
                    patches[r['task'],r['patch']].append(r['gap'])
            scores=defaultdict(list)
            for (task,_),g in patches.items():
                scores[task].append(mean(g))
            z=list(map(mean,scores.values()))
            summary.append(dict(repo=repo,scope=scope,tasks=len(subset),
                failures=sum(list(tasks[t].values()).count('failure') for t in subset),
                successes=sum(list(tasks[t].values()).count('success') for t in subset),
                comparable=len(z),held=len(patches),positive=sum(x>0 for x in z),
                ties=z.count(0),negative=sum(x<0 for x in z),gap=mean(z) if z else ''))
    write('panel_summary.csv',summary)


if __name__=='__main__':
    controls()
    mutation_checks()
    external()
