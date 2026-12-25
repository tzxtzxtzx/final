"""Reproduce the six prespecified comparisons from public, paired CSVs."""
from settings import SEED, CONFIG
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('results/paired_60')
OUT = Path('results/statistics')
AGENTS = {'sweagent':'SWE-agent', 'openhands':'OpenHands'}
METRICS = dict(n_steps='轨迹长度', first_edit='首次编辑位置', test_rate='测试调用频率',
               repeat_rate='重复编辑率', file_jaccard='文件对齐度', hunk_overlap='代码块重叠率')
B = CONFIG["bootstrap"]


def load():
    keys = ['agent','instance_id']
    d = pd.read_csv(ROOT/'features.csv').merge(pd.read_csv(ROOT/'alignment.csv'),
            on=keys, how='outer', validate='one_to_one', indicator=True)
    if len(d)!=120 or not d._merge.eq('both').all() or set(d.agent)!=set(AGENTS):
        raise ValueError('Incomplete join')
    pairs = d.pivot(index='instance_id',columns='agent',values='resolved')
    if len(pairs)!=60 or pairs.isna().any().any() or sorted(pairs.value_counts())!=[15]*4:
        raise ValueError('Unexpected paired strata')
    if not np.isfinite(d[list(METRICS)+['file_coverage']]).all().all():
        raise ValueError('Review missing feature values before analysis')
    return d.sort_values(keys)


def holm(p):
    p = np.asarray(p)
    order = np.argsort(p)
    adj = np.maximum.accumulate(p[order]*np.arange(len(p),0,-1))
    return np.minimum(1,adj[np.argsort(order)])


def bootstrap(x,y,rng):
    # The sign matrix assigns zero to ties. Multinomial counts resample whole runs.
    signs = np.sign(x[:,None]-y)
    def weights(n):
        return rng.multinomial(n,np.full(n,1/n),size=B)/n
    draws = ((weights(len(x)) @ signs)*weights(len(y))).sum(axis=1)
    return signs.mean(), *np.quantile(draws,[.025,.975])


def compare(x,y,binary,rng):
    effect,lo,hi = bootstrap(x,y,rng)
    if binary:
        table = [[int(v.sum()),int(len(v)-v.sum())] for v in (x,y)]
        odds,p = stats.fisher_exact(table, alternative='two-sided')
        result = dict(test='Fisher',odds_ratio=odds,success_hits=table[0][0],failure_hits=table[1][0])
    else:
        u,p = stats.mannwhitneyu(x,y,alternative='two-sided',method='asymptotic',use_continuity=True)
        result = dict(test='Mann-Whitney',U=u)
    return dict(n_success=len(x),n_failure=len(y),delta=effect,ci_low=lo,ci_high=hi,p=p,**result)


def describe(v):
    q1,med,q3 = v.quantile([.25,.5,.75])
    return dict(n=len(v),median=med,q1=q1,q3=q3,iqr=q3-q1,mean=v.mean(),sd=v.std(ddof=1))


def paired(d):
    pairs = d.pivot(index='instance_id',columns='agent',values='resolved')
    ids = pairs.index[pairs.sweagent!=pairs.openhands]
    sub = d[d.instance_id.isin(ids)]
    rows=[]
    for m in METRICS:
        v=sub.pivot(index='instance_id',columns='resolved',values=m)
        diff=v[True]-v[False]
        pos,neg=int((diff>0).sum()),int((diff<0).sum())
        p=stats.binomtest(pos,pos+neg).pvalue if pos+neg else 1.
        rows.append(dict(metric=m,n=len(diff),positive=pos,negative=neg,ties=len(diff)-pos-neg,
                         median_difference=diff.median(),mean_difference=diff.mean(),p=p))
    table=pd.DataFrame(rows)
    table['p_holm']=holm(table.p)
    return table


def main():
    d=load()
    OUT.mkdir(parents=True,exist_ok=True)
    rng=np.random.default_rng(SEED)
    desc=[]
    tests=[]
    for agent in AGENTS:
        a=d[d.agent==agent]
        for flag in [True,False]:
            for m in [*METRICS,'file_coverage']:
                desc.append(dict(agent=agent,resolved=flag,metric=m,**describe(a.loc[a.resolved==flag,m])))
        for scenario in ['main','exclude_known_truncation']:
            if scenario!='main' and not a.truncated.eq('True').any():
                continue
            group=a if scenario=='main' else a[a.truncated!='True']
            family=[]
            for m in METRICS:
                x,y=[group.loc[group.resolved==flag,m].to_numpy(float) for flag in (True,False)]
                family.append(dict(agent=agent,scenario=scenario,metric=m,
                                   **compare(x,y,m=='hunk_overlap',rng)))
            for row,p in zip(family,holm([r['p'] for r in family])):
                tests.append(dict(**row,p_holm=p))
    tests=pd.DataFrame(tests)
    for name,table in [('descriptive',pd.DataFrame(desc)),('tests',tests),('paired',paired(d))]:
        table.to_csv(OUT/(name+'.csv'),index=False,lineterminator='\n',float_format='%.12g')
    print(tests[['agent','scenario','metric','delta','ci_low','ci_high','p','p_holm']].to_string(index=False))


if __name__=='__main__':
    main()
