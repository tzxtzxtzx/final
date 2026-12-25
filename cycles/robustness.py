"""Task-paired cluster resampling and deletion of individual repositories."""
from collections import defaultdict
import numpy as np
from archive import HERE,read,save


def perf(rows):
    out=[]
    for r in rows:
        if not r['check']:
            continue
        actual=int(r['reference'])
        a=int(r['refined'])
        b=int(bool(r['v3']))
        out.append([1,actual,a,b,a*actual,b*actual,int(a!=actual),int(b!=actual)])
    return np.sum(out,axis=0) if out else np.zeros(8)


def stat(z):
    n,y,p,q,a,b,u,v=z.T
    with np.errstate(divide='ignore',invalid='ignore'):
        return dict(precision_v1=a/p,precision_v3=b/q,recall_v1=a/y,recall_v3=b/y,
                    precision_gain=b/q-a/p,recall_gain=(b-a)/y,error_change=(v-u)/n)


def main():
    edits=read(HERE/'edits.csv')
    output=[]
    dropped=[]
    by_run=[]
    for name in ('first','second','snapshot','both','all','no_resets','all_lines'):
        group=defaultdict(list)
        banned=set()
        if name=='no_resets':
            banned={(r['instance_id'],r['agent']) for r in read(HERE/'steps.csv') if r['tracked']=='0'}
        elif name=='all_lines':
            banned={(r['instance_id'],r['agent']) for r in edits if r['check']!='match'}
        for r in edits:
            if name in ('first','second','snapshot') and r['batch']!=name:
                continue
            if name in ('both','no_resets','all_lines') and r['batch']=='snapshot':
                continue
            if r['check'] and (r['instance_id'],r['agent']) not in banned:
                group[r['instance_id']].append(r)
        if not group:
            continue
        for method in ('refined','v2','v3','v4'):
            known,reported={},{}
            runs=set()
            for values in group.values():
                for r in values:
                    key=r['instance_id'],r['agent']
                    runs.add(key)
                    if r['reference']=='1':
                        known.setdefault(key,r['step'])
                    if (r[method]=='1' if method=='refined' else bool(r[method])):
                        reported.setdefault(key,r['step'])
            by_run.append(dict(sample=name,rule=method,runs=len(runs),positive=len(known),
                               flagged=len(reported),tp=len(known.keys() & reported.keys()),
                               fp=len(reported.keys()-known.keys()),fn=len(known.keys()-reported.keys()),
                               first_correct=sum(known.get(k)==step for k,step in reported.items())))
        matrix=np.array([perf(v) for v in group.values()])
        repos=np.array([t.rsplit('-',1)[0] for t in group])
        z=matrix.sum(0)
        rnd=np.random.default_rng(20261231)
        weights=rnd.multinomial(len(group),np.ones(len(group))/len(group),size=10000)
        draws=stat(weights@matrix)
        for k,val in stat(z).items():
            arr=draws[k]
            arr=arr[np.isfinite(arr)]
            lo,hi=np.quantile(arr,[.025,.975]) if len(arr) else ('','')
            output.append(dict(sample=name,metric=k,tasks=len(group),steps=z[0],events=z[1],
                               estimate=val if np.isfinite(val) else None,lo=lo,hi=hi,draws=len(arr)))
        for repo in sorted(set(repos)):
            sub=matrix[repos!=repo].sum(0)
            dropped.append(dict(sample=name,omit=repo,steps=sub[0],events=sub[1],
                                **{k:v if np.isfinite(v) else None for k,v in stat(sub).items()}))
    save('intervals',output)
    save('omit_repository',dropped)
    save('per_run',by_run)


if __name__=='__main__':
    main()
