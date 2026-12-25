"""Separate past-only cues, prospective alerts and observed follow-up."""
from collections import Counter,defaultdict
import numpy as np
from archive import HERE,ROOT,read,save

WINDOWS=(5,10,20,0)


def decode(g):
    for x in g:
        for k in ('step','tracked','request','error'):
            x[k]=int(x[k])
        x['anchor']=int(x['revisit']) if x['trigram'] in ('same','unknown') else None
    return g


def cues(g):
    # Local IDs for previously visited balances. Preserve first origin across visits.
    state={0:0}
    for i,x in enumerate(g):
        if x['phase']!='S' or not x['tracked']:
            continue
        anchor=x['anchor']
        k=x['step']
        if anchor is None:
            state[k]=k
            continue
        root=state[anchor]
        state[k]=root
        interval=g[anchor:i]
        probes=[y for y in interval if y['phase']=='T']
        earlier={y['request'] for y in g[:anchor]}
        failed={y['request'] for y in probes if y['test']=='fail'}
        errors=any(y['error'] for y in probes)
        novel={y['request'] for y in interval if y['phase'] in 'RT'}-earlier
        past=[y for y in g[:i] if y['anchor'] is not None]
        yield dict(step=k,origin=root,anchor=anchor,ordinal=len(past)+1,
                   repeated=int(anchor!=root),span=k-anchor,
                   chain=int(bool(past) and past[-1]['step']==k-1 and root<past[-1]['anchor']),
                   same_again=int(sum(v==root for v in state.values())>=3),
                   failures=len(failed),test_error=int(errors),probes=len(probes),new_requests=len(novel),
                   quiet=int(not novel and not failed and not errors))


def future(g,c,w,reference=None):
    k=c['step']
    tail=g[k:k+w] if w else g[k:]
    old=g[c['anchor']:k-1]
    failed={y['request'] for y in old if y['test']=='fail'}
    changed=[x for x in tail if x['phase']=='S']
    if reference is None:
        novel=[x for x in changed if x['tracked'] and x['anchor'] is None]
        again=[x for x in changed if x['anchor'] is not None]
        blind=any(not x['tracked'] for x in changed)
    else:
        novel=[x for x in changed if reference[x['step']] is None]
        again=[x for x in changed if reference[x['step']] is not None]
        blind=False
    recovered=any(x['request'] in failed and x['test']=='pass' and not x['error'] for x in tail)
    same=any((x['anchor'] if reference is None else reference[x['step']])==k for x in again)
    # Do not conflate a chain of rollbacks with another trip to the very same state.
    progress=bool(novel) or recovered
    stalled=not progress and not blind and same
    return dict(window=w or 'end',complete=int(not w or len(tail)==w),left=len(tail),
                unseen=int(bool(novel)),again=int(bool(again)),same=int(same),
                passed=int(any(x['test']=='pass' and not x['error'] for x in tail)),
                recovery=int(recovered),blind=int(blind),progress=int(progress),loop=int(stalled),
                other=int(not progress and not stalled))


def events(revised=False):
    records=[]
    for source in (('new',) if revised else ('development','new')):
        folder=ROOT/'diagnostics' if source=='development' else HERE
        groups=defaultdict(list)
        for x in read(folder/('events.csv' if source=='development' else 'steps.csv')):
            if revised:
                x.update(tracked=x['track3'],revisit=x['v3'],trigram='same' if x['v3'] else '')
            groups[x['agent'],x['instance_id']].append(x)
        ref=defaultdict(dict)
        for x in read(folder/('revisits.csv' if source=='development' else 'edits.csv')):
            if source=='new' and not x['check']:
                continue
            past=x['prior_text_step' if source=='development' else 'prior']
            ref[x['agent'],x['instance_id']][int(x['step'])]=int(past) if past else None
        for r in read(folder/'runs.csv'):
            key=r['agent'],r['instance_id']
            g=decode(groups[key])
            assert all(x['step']==j for j,x in enumerate(g,1))
            for c in cues(g):
                k=c['step']
                # Restrict the stronger analysis to verified anchors and full timeline coverage.
                exact=ref[key].get(k)==c['anchor'] and len(ref[key])==sum(x['phase']=='S' for x in g)
                for basis in (['online','checked'] if exact else ['online']):
                    for w in WINDOWS:
                        records.append(dict(sample=source,agent=key[0],instance_id=key[1],basis=basis,
                                            batch=r.get('batch','development'),
                                            **c,**future(g,c,w,ref[key] if basis=='checked' else None),
                                            resolved=int(r['resolved']) if r['resolved']!='' else None))
    save('revised_episodes' if revised else 'episodes',records)
    return records


def totals(group):
    labeled=[x for x in group if x['resolved'] is not None]
    return dict(n=len(group),tasks=len({x['instance_id'] for x in group}),
                **{k:sum(x[k] for x in group) for k in ('unseen','again','same','passed','recovery','blind',
                                                          'progress','loop','other')},
                labeled=len(labeled),success=sum(x['resolved'] for x in labeled))


def contrast(group,cue,outcome):
    # Cluster by task; keep multiple model submissions of the same issue together.
    by=defaultdict(lambda:np.zeros(4))
    for x in group:
        if x[outcome] is None:
            continue
        j=0 if x[cue] else 2
        by[x['instance_id']][j:j+2]+=[x[outcome],1]
    if not by:
        return
    z=np.array(list(by.values()))
    a,b,c,d=z.sum(0)
    if not b or not d:
        return
    row=dict(cue=cue,target=outcome,with_n=int(b),without_n=int(d),with_rate=a/b,
             without_rate=c/d,diff=a/b-c/d,lo=None,hi=None)
    if min((z[:,1]>0).sum(),(z[:,3]>0).sum())>=5:
        draw=np.random.default_rng(20261230).integers(0,len(z),(10000,len(z)))
        aa,bb,cc,dd=z[draw].sum(1).T
        keep=(bb>0)&(dd>0)
        row['lo'],row['hi']=np.quantile(aa[keep]/bb[keep]-cc[keep]/dd[keep],[.025,.975])
    return row


def analyze(records,prefix=''):
    first=[r for r in records if r['ordinal']==1]
    counts,comparisons=[],[]
    for sample in sorted({x['sample'] for x in records}):
        for basis in ('online','checked'):
            for w in (5,10,20,'end'):
                sub=[x for x in first if (x['sample'],x['basis'],x['window'])==(sample,basis,w)]
                for group in ['all','complete','first','second',*sorted({x['agent'] for x in sub})]:
                    g=[x for x in sub if group in ('all',x['agent'],x['batch']) or (group=='complete' and x['complete'])]
                    if not g:
                        continue
                    counts.append(dict(sample=sample,basis=basis,window=w,group=group,**totals(g)))
                    if group not in ('all','complete'):
                        continue
                    for cue in ('failures','test_error','probes','new_requests','quiet'):
                        for metric in ('progress','again','loop','passed','resolved'):
                            row=contrast(g,cue,metric)
                            if row:
                                comparisons.append(dict(sample=sample,basis=basis,window=w,group=group,**row))
    save(prefix+'outcomes',counts)
    save(prefix+'contrasts',comparisons)
    policies={'first':lambda x:True,'second':lambda x:x['ordinal']>=2,
              'same_state':lambda x:x['same_again'],'quiet':lambda x:x['quiet'],
              'quiet_second':lambda x:x['quiet'] and x['ordinal']>=2,
              'quiet_same':lambda x:x['quiet'] and x['same_again']}
    policies_rows=[]
    for sample in sorted({x['sample'] for x in records}):
        for w in (10,'end'):
            source=[r for r in records if r['sample']==sample and r['window']==w and r['basis']=='online']
            for name,active in policies.items():
                chosen={}
                for x in source:
                    if active(x):
                        chosen.setdefault((x['instance_id'],x['agent']),x)
                hits=list(chosen.values())
                policies_rows.append(dict(sample=sample,window=w,policy=name,steps=sum(x['left'] for x in hits),
                                          **totals(hits)))
    save(prefix+'policies',policies_rows)


if __name__=='__main__':
    analyze(events())
    analyze(events(True),'revised_')
