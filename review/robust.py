"""Offline size and deletion checks on the frozen 184-task comparison."""
from collections import Counter, defaultdict
from itertools import product
import json
import math
import re
import numpy as np
from scipy.stats import binomtest, t as student
from panel import (OUT, read, save, check, adjust, BASE, MODELS, sources, predictions,
                   ORIG, folder, GOLD, positions, LOCATION, TEST, metrics, sha256)

SEED=2026
COLUMNS=LOCATION+TEST


def sizes(patch,ref):
    files,added,where=positions(patch)
    target,_,gold=positions(ref)
    n=Counter(f for f,i in where)
    budget=tuple(n[f] for f in sorted(target))
    counts=Counter()
    for part in re.split('^diff --git ',patch,flags=re.M)[1:]:
        f=part.splitlines()[0].split(' b/')[1]
        active=False
        for line in part.splitlines():
            if line.startswith('@@ '):
                active=True
                counts['hunks']+=1
            elif active and line.startswith(('+','-')):
                counts['loc']+=1
                counts['ref_loc']+=int(f in target)
    hits=len(where&gold)
    return dict(loc=counts['loc'],ref_loc=counts['ref_loc'],files=len(files),new_files=len(added),
                hunks=counts['hunks'],positions=len(where),ref_budget=sum(budget),
                budget='|'.join(map(str,budget)),gold=len(gold),hits=hits,
                precision=hits/len(where),jaccard=hits/len(where|gold))


def build():
    ids={r['task'] for r in read(OUT/'panel_contrasts.csv') if r['sample']=='expanded'}
    rows={(r['agent'],r['task']):r for r in read(OUT/'panel_scores.csv') if r['task'] in ids}
    check(len(rows)==2537 and len(ids)==184,'sample')
    hashes={(r['agent'],r['file']):r['sha256'] for r in read(OUT/'panel_inputs.csv')}
    paths={m['id']:BASE/m['id']/m['artifact'] for m in MODELS}
    paths.update({p.parent.name:p for p,_ in sources() if p.name!='results.json'})
    result=[]
    for a in sorted(set(k[0] for k in rows)):
        if a not in ORIG:
            p=paths[a]
            check(sha256(p.read_bytes()).hexdigest()==hashes[a,p.name],a)
            batch=predictions(p)
        for t in sorted(ids):
            if (a,t) not in rows:
                continue
            patch=(folder(t,a)/'patch.diff').read_text('utf8') if a in ORIG else batch[t][0].lstrip()
            ref=GOLD[t]['patch']
            r=rows[a,t]
            x=dict(task=t,repo=GOLD[t]['repo'],agent=a,success=int(float(r['success'])))
            for k,val in metrics(patch,ref).items():
                check(math.isclose(float(r[k]),float(val)),(a,t,k))
                x[k]=float(val)
            result.append(dict(**x,**sizes(patch,ref)))
    save(OUT/'robust_sizes.csv',result)
    return result


def split(rows):
    groups=defaultdict(list)
    for r in rows:
        groups[r['task']].append(r)
    return {k:v for k,v in sorted(groups.items()) if len(v)>=8 and len({r['success'] for r in v})==2}


def regression(groups,controls):
    cols=COLUMNS
    agents=sorted({r['agent'] for g in groups.values() for r in g})
    X,Y,ids=[],[],[]
    for i,g in enumerate(groups.values()):
        a=np.array([[r['success']]+[int(r['agent']==s) for s in agents[1:]]+
                    [math.log1p(r[k]) for k in controls] for r in g],float)
        b=np.array([[r[k] for k in cols] for r in g])
        X.extend(a-a.mean(axis=0))
        Y.extend(b-b.mean(axis=0))
        ids.extend([i]*len(g))
    X,Y=np.array(X),np.array(Y)
    check(np.linalg.matrix_rank(X)==X.shape[1],'rank')
    inv=np.linalg.inv(X.T@X)
    beta=inv@X.T@Y
    n=len(groups)
    score=np.zeros((n,len(cols)))
    np.add.at(score,ids,(X@inv[:,0])[:,None]*(Y-X@beta))
    se=np.sqrt(np.square(score).sum(axis=0)*n/(n-1))
    t=student.ppf(.975,n-1)
    ps=2*student.sf(abs(beta[0]/se),n-1)
    return [dict(metric=k,beta=b,se=s,ci_low=b-t*s,ci_high=b+t*s,p=p,holm4=h)
            for k,b,s,p,h in zip(cols,beta[0],se,ps,adjust(ps[:4])+adjust(ps[4:]))]


def summarize(gaps,boot=False):
    d=np.array(gaps)
    up=int(sum(d>1e-12))
    down=int(sum(d< -1e-12))
    out=dict(tasks=len(d),higher=up,lower=down,tied=len(d)-up-down,mean=d.mean(),
             sign_p=binomtest(up,up+down).pvalue if up+down else 1.)
    if boot:
        draws=np.random.default_rng(SEED).choice(d,(10000,len(d))).mean(axis=1)
        out['lo'],out['hi']=np.quantile(draws,[.025,.975])
    return out


def gaps(g,key):
    w,l=[[r[key] for r in g if r['success']==flag] for flag in (1,0)]
    return np.mean(w)-np.mean(l)


def run():
    rows=build()
    base=split(rows)
    check(len(base)==184,'tasks')
    specs={'base':[],'churn':['loc'],'structure':['loc','files','hunks','new_files'],
           'opportunity':['loc','files','hunks','new_files','ref_budget','ref_loc']}
    models=[]
    for name,controls in specs.items():
        for r in regression(base,controls):
            models.append(dict(model=name,**r))
    original={r['metric']:r for r in read(OUT/'panel_adjusted.csv') if r['sample']=='expanded'}
    for r in models[:8]:
        check(abs(r['beta']-float(original[r['metric']]['beta']))<1e-10,r['metric'])
    save(OUT/'robust_models.csv',models)
    loo=[]
    for kind in ('repo','agent'):
        for item in sorted({r[kind] for r in rows}):
            groups=split([r for r in rows if r[kind]!=item])
            fitted=regression(groups,specs['opportunity'])
            for r in fitted:
                s=summarize([gaps(g,r['metric']) for g in groups.values()])
                loo.append(dict(kind=kind,omit=item,**s,**r))
    save(OUT/'robust_leave.csv',loo)
    summary=[]
    details=[]
    conditions={
        'all':lambda a,b:True,
        'same_loc':lambda a,b:a['loc']==b['loc'],
        'within_25pct':lambda a,b:max(a['loc'],b['loc'])<=1.25*min(a['loc'],b['loc']),
        'no_larger':lambda a,b:a['loc']<=b['loc'],
        'same_budget':lambda a,b:a['budget']==b['budget'] and a['ref_budget']>0,
        'same_budget_hit':lambda a,b:a['budget']==b['budget'] and a['strict'] and b['strict'],
        'same_budget_loc':lambda a,b:a['budget']==b['budget'] and a['ref_budget']>0 and a['loc']==b['loc'],
        'same_budget_files':lambda a,b:a['budget']==b['budget'] and a['file']==b['file']==1 and a['ref_budget']>0,
        'same_budget_churn':lambda a,b:a['budget']==b['budget'] and a['ref_budget']>0 and a['ref_loc']==b['ref_loc']}
    for name,keep in conditions.items():
        vals=defaultdict(list)
        for t,g in base.items():
            pairs=[(a,b) for a,b in product(g,g) if a['success'] and not b['success'] and keep(a,b)]
            if not pairs:
                continue
            row=dict(sample=name,task=t,pairs=len(pairs))
            for m in ['recall','precision','jaccard','loc','ref_budget']:
                row[m]=np.mean([a[m]-b[m] for a,b in pairs])
                vals[m].append(row[m])
            details.append(row)
        for k,v in vals.items():
            summary.append(dict(sample=name,metric=k,**summarize(v,True)))
    for r,p in zip(summary,adjust([x['sign_p'] for x in summary])):
        r['holm_all']=p
    save(OUT/'robust_match.csv',summary)
    save(OUT/'robust_tasks.csv',details)
    print(len(base),len(rows),len(loo),len(summary))


if __name__=='__main__':
    run()
