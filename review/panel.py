"""Non-Django task-level comparisons. Never apply patches or execute submitted code."""
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys
import re

import numpy as np
from scipy.stats import binomtest, t as tdist
from check import OUT, read, save, positions, adjust, check
from expand_fetch import folder, GOLD, SUB
from more_fetch import NEW, BASE, sources
from trace26 import TREE
sys.path.insert(0,'validation')
from validate import predictions
from acquire import MODELS
sys.path.insert(0,'src')
from align import compare

LOCATION=['file','context','strict','recall']
TEST=['tree','existing_test','remove','new_test']
ORIG=list(SUB)
OLD=[m['id'] for m in MODELS]


def metrics(patch,ref):
    files,new,lines=positions(patch)
    target,_,expected=positions(ref)
    if not files or not lines or not expected:
        raise ValueError('empty')
    tests,removed=set(),False
    for part in re.split(r'^diff --git ',patch,flags=re.M)[1:]:
        f=part.splitlines()[0].split(' b/')[1]
        if TREE.search(f):
            for line in part.splitlines():
                if line.startswith(('+','-')) and not line.startswith(('+++','---')) and line[1:].strip():
                    tests.add(f)
                    if line[0]=='-' and not line[1:].strip().startswith('#'):
                        removed=True
    return dict(file=Fraction(len(files&target),len(files|target)),
                context=compare(patch,ref)['hunk_overlap'],strict=int(bool(lines&expected)),
                recall=Fraction(len(lines&expected),len(expected)),tree=int(bool(tests)),
                existing_test=int(bool(tests-new)),remove=int(removed),new_test=int(bool(tests&new)))


def collect(names):
    good=[r for r in read(OUT/'non_django_inputs.csv') if r['status']=='ok']
    tasks=sorted(t for t,n in Counter(r['instance_id'] for r in good).items() if n==2)
    check(len(tasks)==256,'sample')
    panel=defaultdict(dict)
    audit=[]
    for r in good:
        a,t=r['agent'],r['instance_id']
        if t in tasks:
            buf=(folder(t,a)/'patch.diff').read_bytes()
            check(sha256(buf).hexdigest()==r['patch_hash'],t)
            panel[t][a]=dict(success=int(r['resolved']=='True'),**metrics(buf.decode('utf8'),GOLD[t]['patch']))
    artifacts={m['id']:BASE/m['id']/m['artifact'] for m in MODELS}
    artifacts.update({p.parent.name:p for p,_ in sources() if p.name!='results.json'})
    new_urls={p:u for p,u in sources()}
    manifest=[]
    for a in names:
        path=artifacts[a]
        for p in [path,path.parent/'results.json']:
            manifest.append(dict(agent=a,file=p.name,url=new_urls.get(p,'see validation/inputs.csv'),
                                 sha256=sha256(p.read_bytes()).hexdigest()))
        labels=json.loads((path.parent/'results.json').read_bytes())
        pred=predictions(path)
        check(set(pred)<=set(GOLD) and set(labels['resolved'])<=set(GOLD),a)
        for t in tasks:
            ok=int(t in labels['resolved'])
            ps=pred.get(t,[])
            status='ok'
            if t in labels['no_logs'] or t in labels['no_generation']:
                status='unavailable'
            elif len(ps)!=1 or not ps[0] or not ps[0].strip():
                status='missing_or_multiple'
            else:
                try:
                    panel[t][a]=dict(success=ok,**metrics(ps[0].lstrip(),GOLD[t]['patch']))
                except (ValueError,IndexError):
                    status='unsupported'
            audit.append(dict(task=t,agent=a,success=ok,status=status))
    return panel,audit,manifest


def fit(sample,groups,cols):
    # Demean by task; partial out submission indicators. Task-cluster sandwich.
    agents=sorted(set(a for _,g in groups for a in g))
    X,Y,ids=[],[],[]
    for i,(_,g) in enumerate(groups):
        x=np.array([[v['success']]+[int(a==k) for k in agents[1:]] for a,v in g.items()],float)
        y=np.array([[float(v[k]) for k in cols] for v in g.values()])
        X.extend(x-x.mean(axis=0))
        Y.extend(y-y.mean(axis=0))
        ids.extend([i]*len(g))
    X,Y=np.array(X),np.array(Y)
    check(np.linalg.matrix_rank(X)==X.shape[1],sample)
    inv=np.linalg.inv(X.T@X)
    b=inv@X.T@Y
    influence=(X@inv[:,0])[:,None]*(Y-X@b)
    n=len(groups)
    scores=np.zeros((n,len(cols)))
    np.add.at(scores,ids,influence)
    se=np.sqrt((scores**2).sum(axis=0)*n/(n-1))
    for i,k in enumerate(cols):
        yield dict(sample=sample,metric=k,tasks=n,runs=len(ids),beta=b[0,i],se=se[i],
                   p=2*tdist.sf(abs(b[0,i]/se[i]),n-1) if se[i] else 1.)


def analyze(panel,configs):
    summary,details,models=[],[],[]
    for name,names,minimum in configs:
        groups=[]
        for task,items in sorted(panel.items()):
            if name=='both_original_agree' and items[ORIG[0]]['success']!=items[ORIG[1]]['success']:
                continue
            g={a:items[a] for a in names if a in items}
            if name=='exact_file':
                g={a:v for a,v in g.items() if v['file']==1}
            if name=='strict_hit':
                g={a:v for a,v in g.items() if v['strict']==1}
            if len(g)>=minimum and len({v['success'] for v in g.values()})==2:
                groups.append((task,g))
        if not groups:
            continue
        print(name,len(groups),flush=True)
        for cols in [LOCATION,TEST]:
            family=[]
            for k in cols:
                ds=[]
                for task,g in groups:
                    x,y=[[v[k] for v in g.values() if v['success']==s] for s in (1,0)]
                    gap=Fraction(sum(x),len(x))-Fraction(sum(y),len(y))
                    ds.append(float(gap))
                    details.append(dict(sample=name,task=task,metric=k,win=len(x),loss=len(y),gap=float(gap)))
                hi,lo=sum(i>0 for i in ds),sum(i<0 for i in ds)
                p=binomtest(hi,hi+lo).pvalue if hi+lo else 1.
                draws=np.random.default_rng(2026).choice(ds,(10000,len(ds))).mean(axis=1)
                l,h=np.quantile(draws,[.025,.975])
                family.append(dict(sample=name,metric=k,n=len(ds),higher=hi,lower=lo,tied=len(ds)-hi-lo,
                                   mean=np.mean(ds),ci_low=l,ci_high=h,p=p))
            for dest,rows in [(summary,family),(models,list(fit(name,groups,cols)))]:
                for row,p in zip(rows,adjust([r['p'] for r in rows])):
                    dest.append(dict(**row,holm4=p))
    return summary,details,models


def run():
    names=OLD+list(NEW)
    panel,audit,manifest=collect(names)
    full=ORIG+names
    configs=[('original',ORIG,2),('previous',ORIG+OLD,6),('new_only',list(NEW),3),
             ('expanded',full,8),('both_original_agree',full,8),('complete',full,len(full)),('batch_only',names,8),('exact_file',full,2),('strict_hit',full,2)]
    summary,details,models=analyze(panel,configs)
    scores=[dict(task=t,agent=a,**{k:float(s) for k,s in v.items()})
            for t,g in sorted(panel.items()) for a,v in g.items()]
    for k,rows in [('inputs',manifest),('audit',audit),('scores',scores),('tests',summary),
                   ('contrasts',details),('adjusted',models)]:
        save(OUT/f'panel_{k}.csv',rows)


if __name__=='__main__':
    run()
