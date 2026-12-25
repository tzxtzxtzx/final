"""Landmark prediction, task-clustered intervals and within-run comparisons."""
from collections import Counter, defaultdict
import numpy as np
from signals import ROOT, read, save, grouped
from behavior import train, auc

SEED=20261229
POINTS=(10,20,30,40)


def cluster(groups, differences):
    by = defaultdict(list)
    for key,value in zip(groups,differences,strict=True):
        by[key].append(value)
    agg = np.array([(sum(g),len(g)) for g in by.values()])
    indices = np.random.default_rng(SEED).integers(len(agg),size=(10000,len(agg)))
    boot = agg[:,0][indices].sum(1)/agg[:,1][indices].sum(1)
    lo,hi = np.quantile(boot,[.025,.975])
    return dict(tasks=len(agg),diff=np.mean(differences),lo=lo,hi=hi)


def prefix(seq):
    a = Counter(x['phase'] for x in seq)
    basic = [a[k] for k in 'RSET']+[sum(x['error'] for x in seq),
                                  sum(x['test']=='fail' for x in seq),sum(x['test']=='pass' for x in seq)]
    alerts = [x for x in seq if x['event']]
    extra = [sum(x['repeat'] for x in seq),sum(x['same_epoch'] for x in seq),len(alerts),
             sum(bool(x['event']) for x in seq[-5:]),sum(x['event']=='failed_repeat' for x in seq),
             sum(x['event']=='inverse' for x in seq),sum(x['error'] for x in seq[-5:])]
    return dict(basic=basic,extra=extra)


def build(seq):
    report = {(r['instance_id'],r['agent']):r for r in read(ROOT/'deepening/runs.csv')}
    runs,landmarks,contexts = [],[],[]
    for key,g in seq.items():
        r = report[key]
        info = dict(instance_id=key[0],agent=key[1],sample=r['sample'])
        a = Counter(x['event'] for x in g)
        first = next((x['step'] for x in g if x['event']), None)
        runs.append(dict(**info,steps=len(g),repeat=sum(x['repeat'] for x in g),
                         same_epoch=sum(x['same_epoch'] for x in g),first=first,flags=len(g)-a[''],
                         **{k:a[k] for k in ('read_repeat','test_repeat','failed_repeat','inverse')},
                         resolved=int(r['resolved'])))
        for k in POINTS:
            if len(g)<k or g[k-1]['op']=='submit':
                continue
            feats = prefix(g[:k])
            landmarks.append(dict(**info,k=k,**feats,failure=1-int(r['resolved']),
                                  soon=int(any(x['event'] for x in g[k:k+5])),
                                  complete=int(len(g)>=k+5)))
        # Disjoint matched strata. Restrict to full windows only in the retrospective comparison.
        for i,x in enumerate(g[:-5]):
            if x['phase'] not in 'RT':
                continue
            later = g[i+1:i+6]
            contexts.append(dict(**info,step=i+1,phase=x['phase'],error=x['error'],
                                 current=int(bool(x['event'])),recent=int(any(z['event'] for z in g[max(0,i-4):i])),
                                 soon=int(any(z['event'] for z in later)),edit=int(any(z['phase']=='S' for z in later))))
    save('runs',runs)
    save('windows',contexts)
    return landmarks,contexts


def matched(rows):
    summaries = []
    for sample in ('original','extension'):
        for control in ('phase','phase_error','phase_error_recent'):
            cells = defaultdict(lambda:defaultdict(list))
            for r in rows:
                if r['sample']!=sample:
                    continue
                key = (r['instance_id'],r['agent'],r['phase'])
                if 'error' in control:
                    key += (r['error'],)
                if 'recent' in control:
                    key += (r['recent'],)
                cells[key][r['current']].append(r)
            for measure in ('soon','edit'):
                runs = defaultdict(list)
                for key,c in cells.items():
                    if len(c)==2:
                        runs[key[:2]].append([np.mean([x[measure] for x in c[b]]) for b in (1,0)])
                if not runs:
                    continue
                a,b = np.array([np.mean(g,axis=0) for g in runs.values()]).T
                summaries.append(dict(sample=sample,control=control,target=measure,runs=len(runs),
                                      flagged=a.mean(),plain=b.mean(),**cluster([k[0] for k in runs],a-b)))
    save('matched',summaries)


def forecasts(rows):
    summaries,detail = [],[]
    for k in POINTS:
        for target in ('failure','soon'):
            for scope in ('available','full') if target=='soon' else ('available',):
                group = [r for r in rows if r['k']==k and (scope=='available' or r['complete'])]
                y = np.array([r[target] for r in group],dtype=int)
                ids = np.array([r['instance_id'] for r in group])
                repo = np.array([t.rsplit('-',1)[0] for t in ids])
                agent = np.array([r['agent'] for r in group])
                orig = np.array([r['sample']=='original' for r in group])
                x = {name:np.array([[float(r['agent']=='sweagent')]+r['basic']+
                     (r['extra'] if name=='monitor' else []) for r in group]) for name in ('counts','monitor')}
                for scheme in ('transfer','repository'):
                    pred = {key:np.full(len(y),np.nan) for key in ('prior','counts','monitor')}
                    if scheme=='transfer':
                        splits = [(orig,~orig)]
                    else:
                        splits = [(repo!=z,repo==z) for z in sorted(set(repo))]
                    for tr,te in splits:
                        assert not set(ids[tr]) & set(ids[te])
                        for a in set(agent):
                            pred['prior'][te & (agent==a)]=y[tr & (agent==a)].mean()
                        for name,design in x.items():
                            pred[name][te]=train(design[tr],y[tr],design[te])
                    ix = np.flatnonzero(~orig if scheme=='transfer' else np.ones(len(group),bool))
                    assert all(np.isfinite(v[ix]).all() for v in pred.values())
                    meta = dict(k=k,target=target,scope=scope,split=scheme)
                    for i in ix:
                        detail.append(dict(**meta,instance_id=ids[i],agent=agent[i],label=y[i],
                                           **{m:p[i] for m,p in pred.items()}))
                    loss = {m:(p[ix]-y[ix])**2 for m,p in pred.items()}
                    for base in ('counts','prior'):
                        summaries.append(dict(**meta,control=base,n=len(ix),positives=y[ix].sum(),
                                              brier=loss['monitor'].mean(),base=loss[base].mean(),
                                              auc=auc(y[ix],pred['monitor'][ix]),
                                              **cluster(ids[ix],loss['monitor']-loss[base])))
    save('forecast',summaries)
    save('scores',detail)


def main():
    landmarks,contexts = build(grouped())
    matched(contexts)
    forecasts(landmarks)


if __name__=='__main__':
    main()
