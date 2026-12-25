"""Secondary analyses. These are not additional pre-specified hypotheses."""
from collections import defaultdict, Counter
from itertools import combinations
import numpy as np
from validate import SEED, MODELS, collect, summary, matched, describe, save, OUT, read


def concordance(win,lose):
    return sum((a>b)+0.5*(a==b) for a in win for b in lose)/(len(win)*len(lose))


def head_to_head(complete):
    by=defaultdict(list)
    for r in complete:by[r['instance_id']].append(r)
    rank=[]
    metrics=['line_recall','file_jaccard','line_jaccard','file_coverage','any_hit']
    for t,items in sorted(by.items()):
        row=dict(instance_id=t,repo=items[0]['repo'])
        for m in metrics:
            win,loss=([x[m] for x in items if x['resolved']==s] for s in (1,0))
            row[m]=concordance(win,loss)
        rank.append(row)
    save('task_ranks',rank)
    results=[]
    for setting in ('all','no_django','equal_repo'):
        sample=[x for x in rank if setting!='no_django' or x['repo']!='django/django']
        for m in metrics[1:]:
            a=np.array([[x['line_recall'],x[m]] for x in sample])
            if setting=='equal_repo':
                a=np.array([a[[x['repo']==repo for x in sample]].mean(axis=0)
                            for repo in sorted({x['repo'] for x in sample})])
            d=a[:,0]-a[:,1]
            ci=np.quantile(np.random.default_rng(SEED).choice(d,(10000,len(d))).mean(axis=1),[.025,.975])
            results.append(dict(setting=setting,comparator=m,units=len(a),line=a[:,0].mean(),
                                other=a[:,1].mean(),diff=d.mean(),lo=ci[0],hi=ci[1]))
    save('concordance',results)


def fixed(y,x):
    """OLS slope of coverage on binary resolution, net of task and submission means."""
    z=x-x.mean(axis=0)-x.mean(axis=1,keepdims=True)+x.mean()
    return np.sum(z*y)/np.sum(z*z)


def secondary(runs):
    names=[m['id'] for m in MODELS]
    data=[r for r in runs if r['new']]
    main={x['instance_id'] for x in matched(data,'line_recall',8)}
    complete=[x for x in data if x['instance_id'] in main]
    head_to_head(complete)
    samples=[
        ('full_coverage',[r for r in complete if r['file_coverage']==1]),
        ('exact_files',[r for r in complete if r['file_jaccard']==1]),
        ('all_functions',[r for r in complete if r['func_recall']==1]),
        ('exclude_single_position',[r for r in complete if r['gold_positions']>1]),
        ('any_position_hit',[r for r in complete if r['any_hit']]),
        ('openhands_only',[r for r in complete if r['submission'].startswith('oh_')]),
        ('opus_only',[r for r in complete if r['submission'].endswith('opus')]),
        ('remove_mismatched_submission',[r for r in complete if r['submission']!='oh_opus']),
        ('all_available_exact_files',[r for r in data if r['file_jaccard']==1])]
    output=[]
    for sample,rows in samples:
        for m in ('line_recall','file_jaccard'):
            s=describe(list(matched(rows,m,2)),True)
            output.append(dict(sample=sample,metric=m,**{k:s[k] for k in ('n','high','low','tie','mean','lo','hi')}))
    save('conditional',output)
    pairs=[]
    for a,b in combinations(names,2):
        # Compare only pairs discordant on a given task. Pairs overlap across configurations.
        subset=[x for x in complete if x['submission'] in (a,b)]
        for m in ('line_recall','file_jaccard'):
            d=describe(list(matched(subset,m,2)))
            pairs.append(dict(a=a,b=b,metric=m,**{k:d[k] for k in ('n','high','low','tie','mean')}))
    save('model_pairs',pairs)
    matrix={(r['instance_id'],r['submission']):r for r in complete}
    def array(m):
        return np.array([[float(matrix[t,a][m]) for a in names] for t in sorted(main)])
    x=array('resolved')
    effects=[]
    for m in ('line_recall','file_jaccard','line_jaccard','file_coverage'):
        y=array(m)
        rng=np.random.default_rng(SEED)
        lo,hi=np.quantile([fixed(y[i],x[i]) for i in rng.integers(len(x),size=(3000,len(x)))],[.025,.975])
        effects.append(dict(metric=m,n=len(main),coefficient=fixed(y,x),lo=lo,hi=hi))
    save('adjusted',effects)
    strata=Counter()
    for t in sorted(main):
        for a in names:
            r=matrix[t,a]
            if r['func_recall'] is not None:
                state=('both' if r['func_recall']>0 and r['any_hit'] else
                       'function_only' if r['func_recall']>0 else
                       'position_only' if r['any_hit'] else 'neither')
                strata[state,r['resolved']]+=1
    save('granularity',[dict(match=s,success=strata[s,1],failure=strata[s,0]) for s in
                        ('both','function_only','position_only','neither')])
    print('Complete task matrix:',x.shape)


if __name__=='__main__':
    rows,checks=collect()
    summary(rows,checks)
    secondary(rows)
