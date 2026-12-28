"""Offline extraction, stability checks, and task-weighted paired sensitivity estimates."""
import re,json
from statistics import mean
from pathlib import Path
from collections import defaultdict
import numpy as np
from contrast import write,OUT

DATA=OUT.parent/'data'


def parse(text):
    for block in re.split('^RUN ',text,flags=re.M)[1:]:
        meta,_,out=block.partition('\n')
        task,v,mode,repeat,code,seconds=meta.split()
        counts=re.search(r'^Ran (\d+) tests? in ',out,re.M)
        n=int(counts[1]) if counts else 0
        s=re.search(r'^(?:OK|FAILED).*?skipped=(\d+)',out,re.M)
        skipped=int(s[1]) if s else 0
        def methods(kind):
            result=[]
            for method,path in re.findall('^'+kind+r': (\w+) \(([\w.]+)\)',out,re.M):
                cls=path.split('.')[-1]
                if cls==method:
                    cls=path.split('.')[-2]
                result.append(cls+'.'+method)
            return result
        fail,err=methods('FAIL'),methods('ERROR')
        status='X'
        if n>skipped and 'Failed to import test module' not in out and 'ModuleNotFoundError:' not in out and '_FailedTest' not in out:
            if code=='0' and '\nOK' in out:
                status='P'
            elif code=='1' and 'FAILED (' in out:
                status='F' if fail else 'E' if err else 'X'
        yield dict(task=task,version=v,mode=mode,repeat=int(repeat),code=int(code),status=status,
                   count=n,skipped=skipped,seconds=float(seconds),fail='|'.join(sorted(set(fail))),
                   error='|'.join(sorted(set(err))))


def profile(rows,plan,v):
    q=[r for r in rows if r['version']==v]
    main={r['mode']:r for r in q if not r['repeat']}
    reps=[r for r in q if r['repeat']]
    models=[k for k in plan['hashes'] if k.startswith('m')]
    assert len(q)==len(main)+len(reps) and set(main)==set(['base','agent','ref']+models)
    assert [r['mode'] for r in reps]==['ref']+models[:1]
    ref=main['ref']
    def signature(r):
        return tuple(r[k] for k in ('count','skipped','status','fail','error'))
    stable=all(signature(r)==signature(main[r['mode']]) for r in reps)
    def valid(r):
        return r['status']!='X' and (r['count'],r['skipped'])==(ref['count'],ref['skipped'])
    accepted=ref['status']=='P' and stable
    scores={m:main[m]['status'] if valid(main[m]) and accepted else 'X' for m in models}
    stats=dict(task=plan['case'],version=v,methods=len(plan['names'][v]),ran=ref['count']-ref['skipped'],
               skipped=ref['skipped'],stable=int(stable),base=main['base']['status'],agent=main['agent']['status'],
               ref=ref['status'],reject_base=int(main['base']['status']!='P') if accepted and valid(main['base']) else '',
               eligible=sum(s!='X' for s in scores.values()),detected=sum(s in ('E','F') for s in scores.values()),
               assertion=sum(s=='F' for s in scores.values()),ref_seconds=round(mean([ref['seconds'],reps[0]['seconds']]),3))
    return stats,scores


def summarize(values):
    by=defaultdict(list)
    for t,x,y in values:
        by[t].append(y-x)
    d=[mean(q) for q in by.values()]
    lo=hi=lower=upper=''
    if d:
        boot=np.random.default_rng(2026).choice(d,(10000,len(d))).mean(axis=1)
        lo,hi=np.percentile(boot,[2.5,97.5])
    if len(d)>1:
        omitted=[mean(d[:i]+d[i+1:]) for i in range(len(d))]
        lower,upper=min(omitted),max(omitted)
    return dict(tasks=len(d),pairs=len(values),A=sum(x for _,x,y in values),B=sum(y for _,x,y in values),
                gained=sum(y>x for _,x,y in values),lost=sum(y<x for _,x,y in values),
                better=sum(i>0 for i in d),tie=d.count(0),worse=sum(i<0 for i in d),
                macro=mean(d) if d else '',low=lo,high=hi,omit_min=lower,omit_max=upper)


def analyze(rows,plans):
    studies={k:[] for k in ('main','direct','official_detected','same_count','equal_budget',
                            'assertion_only','no_none','ref_only','one_per_line')}
    profiles,pairs,inventory,labels=[],[],[],[]
    for plan in plans:
        t=plan['case']
        q=[r for r in rows if r['task']==t]
        assert {r['version'] for r in q}==set(plan['names'])
        p,s={},{}
        for v,names in plan['names'].items():
            p[v],s[v]=profile(q,plan,v)
            labels.append(dict(task=t,version=v,test=plan['test'],methods='|'.join(names),
                               test_sha=plan['hashes']['B' if v=='D' else v],
                               agent_sha=plan['hashes']['agent'],ref_sha=plan['hashes']['ref']))
            profiles.append(p[v])
        used=set()
        for item in plan['candidates']:
            inventory.append(item)
            if not item['selected']:
                continue
            m='m'+str(item['selected'])
            a,b,g=[s[v][m] for v in 'ABG']
            d=s.get('D',s['B'])[m]
            main='X' not in (a,b) and p['A']['agent']==p['B']['agent']=='P'
            pairs.append(dict(task=t,mode=m,op=item['operator'],distance=item['distance'],line=item['line'],
                              A=a,B=b,G=g,budget=d,main=int(main)))
            rec=t,int(a!='P'),int(b!='P')
            if 'X' not in (a,b):
                studies['ref_only'].append(rec)
            budget=p.get('D',p['B'])
            if 'X' not in (a,d) and p['A']['agent']==budget['agent']=='P' and budget['ran']==p['A']['ran']:
                studies['equal_budget'].append((t,int(a!='P'),int(d!='P')))
            if not main:
                continue
            studies['main'].append(rec)
            studies['assertion_only'].append((t,int(a=='F'),int(b=='F')))
            if item['line'] not in used:
                studies['one_per_line'].append(rec)
                used.add(item['line'])
            if item['distance']==0:
                studies['direct'].append(rec)
            if g in ('F','E'):
                studies['official_detected'].append(rec)
            if p['A']['ran']==p['B']['ran']:
                studies['same_count'].append(rec)
            if not item['operator'].endswith('none'):
                studies['no_none'].append(rec)
    return dict(runs=rows,profiles=profiles,pairs=pairs,candidates=inventory,labels=labels,
                sensitivity=[dict(scope=k,**summarize(v)) for k,v in studies.items()])


if __name__=='__main__':
    rows=[r for group in ('old','new') for r in parse((DATA/f'ast-{group}.log').read_text(encoding='utf8'))]
    plans=[json.loads(p.read_bytes()) for p in sorted((DATA/'astlab').glob('*/plan.json'))]
    assert len(plans)==11 and {r['task'] for r in rows}=={p['case'] for p in plans}
    probe=list(parse((DATA/'ast-probe.log').read_text(encoding='utf8')))
    assert [r['status'] for r in probe]==['P','P','P','P','F','P']
    write('ast_probe.csv',probe)
    for name,values in analyze(rows,plans).items():
        write('ast_'+name+'.csv',values)
        print(name,len(values))
