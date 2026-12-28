"""Non-Django replication using the original submissions. No trajectory extrapolation."""
import hashlib
import json
import sys
import numpy as np
import pandas as pd
from scipy import stats
from expand_fetch import TASKS, MAIN, PRIOR, D, SUB, GOLD, folder, url
from check import OUT, positions, check, TABLE
sys.path.insert(0,'src')
import align
import study

METRICS=['file_jaccard','hunk_overlap','existing','strict']
BINARY={'hunk_overlap','strict'}


def collect():
    labels={a:set(json.loads((D/'oracle'/a/'results.json').read_bytes())['resolved']) for a in SUB}
    rows=[]
    for t in TASKS:
        ref=GOLD[t]['patch']
        g,added,loc=positions(ref)
        for a in SUB:
            base=folder(t,a)
            info=dict(agent=a,instance_id=t,repo=GOLD[t]['repo'],
                      cohort='main' if t in MAIN else 'extension' if t in PRIOR else 'additional',
                      summary=t in labels[a],source=url(t,a,''),ref_files=len(g),ref_positions=len(loc),base_commit=GOLD[t]['base_commit'])
            rows.append(info)
            if not all((base/name).exists() for name in ['report.json','patch.diff']):
                info.update(status='missing')
                continue
            report=(base/'report.json').read_bytes()
            patch=(base/'patch.diff').read_bytes()
            info.update(report_hash=hashlib.sha256(report).hexdigest(),
                        patch_hash=hashlib.sha256(patch).hexdigest())
            j=json.loads(report)[t]
            if not isinstance(j.get('resolved'),bool) or not j.get('tests_status'):
                info.update(status='unscored')
                continue
            info.update(resolved=j['resolved'],status='ok' if j['resolved']==info['summary'] else 'conflict')
            if not patch.strip():
                info.update(status='empty')
                continue
            s=patch.decode('utf8')
            files,new,lines=positions(s)
            info.update(**align.compare(s,ref), existing=len((files-new)&g)/len((files-new)|g),
                        strict=int(bool(lines&loc)),added=len(new),ref_added=len(added))
    d=pd.DataFrame(rows)
    check(set(d.loc[d.status=='missing','instance_id'])=={'psf__requests-1142'} and
          d.status.value_counts().to_dict()=={'ok':525,'conflict':12,'missing':1},'check sample drift')
    print(d.groupby(['cohort','status']).size())
    old=pd.read_csv(TABLE/'alignment.csv')
    joined=d.merge(old,on=['agent','instance_id'],suffixes=('','_old'))
    check(len(joined)==74,'main')
    for metric in ['file_jaccard','hunk_overlap','file_coverage']:
        np.testing.assert_allclose(joined[metric],joined[metric+'_old'])
    return d


def groups(d):
    for label,flag in [('consistent',d.status.eq('ok')),('reports',d.status.isin(['ok','conflict']))]:
        z=d[flag].copy()
        z=z[z.groupby('instance_id').agent.transform('size')==2].copy()
        z.resolved=z.resolved.astype(bool)
        for name,sub in [('main',z[z.cohort=='main']),('outside',z[z.cohort!='main']),
                         ('additional',z[z.cohort=='additional']),('all',z)]:
            yield label,name,sub
        if label=='consistent':
            exclude={'astropy__astropy-8872','pylint-dev__pylint-7277','psf__requests-1724',
                     'psf__requests-1766','sphinx-doc__sphinx-8595','astropy__astropy-13398'}
            yield label,'exclude_known',z[~z.instance_id.isin(exclude)]


def stratify(q,agent,cohort):
    """Compare means inside matched strata. Permute within strata with fixed counts."""
    rng=np.random.default_rng(2026)
    q=q.assign(multi=q.ref_files.gt(1),size=pd.cut(q.ref_positions,[-1,5,20,np.inf]))
    for cols in [['repo'],['repo','multi','size']]:
        draws=np.zeros((10000,len(METRICS)))
        observed=np.zeros(len(METRICS))
        total=n=strata=0
        for _,v in q.groupby(cols,observed=True):
            ok=v.resolved.to_numpy(bool)
            if ok.all() or not ok.any():
                continue
            mat=v[METRICS].to_numpy(float)
            # weights proportional to the number of cross-outcome comparisons in each stratum
            weights=np.where(ok,(~ok).sum(),-ok.sum())
            observed+=weights@mat
            draws+=rng.permuted(np.tile(weights,(len(draws),1)),axis=1)@mat
            total+=ok.sum()*(~ok).sum()
            n+=len(v)
            strata+=1
        check(total>0,'empty strata')
        ps=(1+(np.abs(draws)>=np.abs(observed)-1e-9).sum(axis=0))/(len(draws)+1)
        for m,gap,p,holm in zip(METRICS,observed/total,ps,study.holm(ps)):
            yield dict(agent=agent,cohort=cohort,controls='+'.join(cols),metric=m,
                       n=n,strata=strata,comparisons=total,gap=gap,p=p,holm4=holm)


def run():
    d=collect()
    d.to_csv(OUT/'non_django_inputs.csv',index=False,lineterminator='\n')
    results,paired,within,control=[],[],[],[]
    for label,cohort,z in groups(d):
        rng=np.random.default_rng(2026)
        for agent in SUB:
            q=z[z.agent==agent]
            family=[]
            if label=="consistent" and cohort in ("outside","all"):
                control.extend(stratify(q,agent,cohort))
            for m in METRICS:
                x,y=[q.loc[q.resolved==s,m].to_numpy(float) for s in (True,False)]
                row=dict(labels=label,cohort=cohort,agent=agent,metric=m,
                         mean_success=x.mean(),mean_failure=y.mean(),median_success=np.median(x),
                         median_failure=np.median(y),**study.compare(x,y,m in BINARY,rng))
                family.append(row)
                if label=='consistent' and cohort in ('all','outside'):
                    for repo,v in q.groupby('repo'):
                        a,b=[v.loc[v.resolved==s,m].to_numpy(float) for s in (True,False)]
                        if len(a)*len(b):
                            within.append(dict(cohort=cohort,agent=agent,metric=m,repo=repo,
                                n_success=len(a),n_failure=len(b),delta=np.sign(a[:,None]-b).mean()))
            for row,p in zip(family,study.holm([r['p'] for r in family])):
                row['holm4']=p
                results.append(row)
        ids=z.groupby('instance_id').resolved.nunique()
        sub=z[z.instance_id.isin(ids[ids==2].index)]
        family=[]
        for m in METRICS:
            if sub.empty:
                continue
            tab=sub.pivot(index='instance_id',columns='resolved',values=m)
            diff=tab[True]-tab[False]
            hi,lo=int((diff>0).sum()),int((diff<0).sum())
            family.append(dict(labels=label,cohort=cohort,metric=m,n=len(diff),higher=hi,lower=lo,
                      tied=len(diff)-hi-lo,mean_diff=diff.mean(),
                      p=stats.binomtest(hi,hi+lo).pvalue if hi+lo else 1.))
        for row,p in zip(family,study.holm([r['p'] for r in family])):
            row['holm4']=p
            paired.append(row)
    for name,rows in [('groups',results),('paired',paired),('repos',within),('strata',control)]:
        pd.DataFrame(rows).to_csv(OUT/f'non_django_{name}.csv',index=False,float_format='%.12g',lineterminator='\n')


if __name__=='__main__':
    run()
