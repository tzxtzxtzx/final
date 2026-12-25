"""Separate legacy groups. A task, not an individual edit, is the resampling unit."""
from collections import defaultdict
import numpy as np
from corpus import HOME, read, save
from selection import interval


def table(name):
    return read(HOME/(name+'.csv'))


def groups(rows,keys):
    g = defaultdict(list)
    for r in rows:
        g[tuple(r[k] for k in keys)].append(r)
    for v in sorted(g):
        yield dict(zip(keys,v)),g[v]


def mean(rows,k):
    items = [float(r[k]) for r in rows if r[k]!='']
    return np.mean(items) if items else None


def cluster(rows, key):
    """Resample whole task groups, retaining equal weight per trajectory."""
    sample = [np.array([float(r[key]) for r in g]) for _,g in groups(rows,['instance_id'])]
    if not sample:
        return dict(n=0,tasks=0,diff=None,lo=None,hi=None)
    rng = np.random.default_rng(20261228)
    ix = rng.integers(len(sample),size=(10000,len(sample)))
    boot = np.array([s.sum() for s in sample])[ix].sum(axis=1)/np.array([len(s) for s in sample])[ix].sum(axis=1)
    lo, hi = np.quantile(boot,[.025,.975])
    return dict(n=len(rows),tasks=len(sample),diff=mean(rows,key),lo=lo,hi=hi)


def main():
    order, feedback = table('order'), table('feedback')
    rows = []
    for cohort in ('original','extension'):
        for agent in ('sweagent','openhands','both'):
            def keep(r):
                return r['sample']==cohort and agent in (r['agent'],'both')
            sub = [r for r in order if keep(r)]
            rows.append(dict(sample=cohort,agent=agent,measure='cycles',value=mean(sub,'observed'),
                             comparator=mean(sub,'expected'),**cluster(sub,'diff')))
            for limit in (1,3,5,10):
                for mode in ('all','remaining','after_edit'):
                    part = [r for r in feedback if keep(r) and
                            (mode=='all' or mode=='remaining' and int(r['remaining'])>=limit or
                             mode=='after_edit' and r['after_edit']=='1')]
                    sub = []
                    for id_, g in groups(part,['instance_id','agent']):
                        both = {key['summary']:np.mean([bool(r['distance']) and int(r['distance'])<=limit
                                                      for r in group])
                                for key,group in groups(g,['summary'])}
                        if len(both)==2:
                            sub.append(dict(**id_,target=both['fail'],base=both['pass'],
                                            diff=both['fail']-both['pass']))
                    rows.append(dict(sample=cohort,agent=agent,measure=f'{mode}_{limit}',value=mean(sub,'target'),
                                     comparator=mean(sub,'base'),**cluster(sub,'diff')))
    save('sequence_tests',rows)
    summary = []
    for key,g in groups(table('replay_runs'),['sample','agent','resolved']):
        ok = [r for r in g if r['status']=='ok']
        multiple = [r for r in ok if int(r['edits'])>=2]
        summary.append(dict(**key,available=len(g),replayed=len(ok),multiple=len(multiple),
                            snapshots=sum(r['strict_snapshots']=='1' for r in ok),
                            positive_path=sum(r['cancel']!='' for r in multiple),
                            canceled=sum(float(r['cancel'] or 0)>0 for r in multiple),
                            retreats=sum(int(r['retreat'])>0 for r in multiple),
                            **{k:mean(multiple,k) for k in ('first_progress','first_retained','cancel')}))
    save('replay_groups',summary)
    out = []
    for name,keys,values in [('progress',['sample','agent','decile'],['progress','distance']),
                             ('quarters',['sample','agent','quarter'],['R','S','T','E','O','error'])]:
        out=[]
        for key,g in groups(table(name),keys):
            out.append(dict(**key,n=len(g),**{v:mean(g,v) for v in values}))
        save(name+'_groups',out)
    ref = table('reference')
    by = []
    for key,g in groups(ref,['sample','resolved']):
        for mode in ('all','no_omissions'):
            sub = [r for r in g if mode=='all' or r['omitted']=='0']
            by.append(dict(**key,scope=mode,n=len(sub),both_parsed=sum(r['same_py_ast']!='' for r in sub),
                           identical=sum(r['same_py_ast']=='1' for r in sub),usable=sum(r['ast_usable']=='1' for r in sub)))
    save('identical',by)


if __name__=='__main__':
    main()
