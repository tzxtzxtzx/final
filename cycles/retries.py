"""Follow requests with an actual failing summary. Stop at a missing summary, never skip it."""
from collections import defaultdict,Counter
from archive import HERE,ROOT,read,save
from episodes import contrast, decode


def transitions(seq):
    prev={}
    streak=Counter()
    for i,x in enumerate(seq):
        if x['phase']!='T':
            continue
        req=x['request']
        j=prev.get(req)
        prev[req]=i
        failed=x['test']=='fail'
        if j is not None and seq[j]['test']=='fail':
            gap=seq[j+1:i]
            edits=[z for z in gap if z['phase']=='S']
            repeat=any(z['anchor'] is not None for z in edits)
            blind=any(not z['tracked'] for z in edits)
            changed=bool(edits)
            other=any(z['phase']=='E' for z in gap)
            newprobe=any(z['phase']=='T' for z in gap)
            proximate=not (changed or other or newprobe)
            passed=x['test']=='pass' and not x['error']
            state=('no_source' if not changed else 'blind' if blind else
                   'return' if repeat else 'novel')
            yield dict(step=i+1,previous=j+1,request=req,distance=i-j,streak=streak[req]+int(failed),
                       edit=int(changed),other_edit=int(other),other_probe=int(newprobe),bare=int(proximate),
                       path=state,recovered=int(passed),failed=int(failed),unknown=int(not failed and not passed),
                       strict=int(not other and not newprobe))
        streak[req]=streak[req]+1 if failed else 0


def follow(seq,row):
    tail=seq[row['step']:]
    same=[x for x in tail if x['phase']=='T' and x['request']==row['request']]
    return dict(remaining=len(tail),retry=int(bool(same)),
                later_pass=int(any(x['test']=='pass' and not x['error'] for x in same)),
                left_edit=int(any(x['phase']=='S' for x in tail)))


def summary(g):
    labeled=[r for r in g if r['resolved'] is not None]
    return dict(n=len(g),tasks=len({r['instance_id'] for r in g}),labeled=len(labeled),
                resolved=sum(r['resolved'] for r in labeled),
                **{k:sum(r[k] for r in g) for k in ('recovered','failed','unknown','retry','later_pass',
                                                     'left_edit','remaining')})


def main():
    records,stats,comparisons,alerts,flow=[],[],[],[],[]
    for sample in ('development','new'):
        folder=ROOT/'diagnostics' if sample=='development' else HERE
        groups=defaultdict(list)
        for x in read(folder/('events.csv' if sample=='development' else 'steps.csv')):
            groups[x['agent'],x['instance_id']].append(x)
        for r in read(folder/'runs.csv'):
            key=r['agent'],r['instance_id']
            seq=decode(groups[key])
            if not seq:
                continue
            g=list(transitions(seq))
            flow.append(dict(sample=sample,agent=key[0],instance_id=key[1],
                             fail=sum(z['test']=='fail' for z in seq),pairs=len(g)))
            for i,x in enumerate(g):
                records.append(dict(sample=sample,agent=key[0],instance_id=key[1],batch=r.get('batch','old'),
                               first=int(i==0),**x,**follow(seq,x),
                               resolved=int(r['resolved']) if r['resolved']!='' else None))
        sub=[r for r in records if r['sample']==sample]
        for scope in ('all','first','strict_first','first_batch','second_batch','snapshot'):
            g=[r for r in sub if scope=='all' or (r['first'] and (scope=='first' or
                  (scope=='strict_first' and r['strict']) or scope==r['batch']+'_batch' or
                  scope==r['batch']))]
            for group in ('all','changed','no_source','bare','novel','return','blind'):
                cell=[x for x in g if group in ('all',x['path']) or
                      (group=='changed' and x['edit']) or (group=='bare' and x['bare'])]
                if cell:
                    stats.append(dict(sample=sample,scope=scope,group=group,**summary(cell)))
            if scope!='all':
                for target in ('recovered','resolved'):
                    d=contrast(g,'edit',target)
                    if d:
                        comparisons.append(dict(sample=sample,scope=scope,**d))
        for label,fire in {'fail_twice':lambda x:x['failed'],'twice_no_source':lambda x:x['failed'] and not x['edit'],
                           'twice_bare':lambda x:x['failed'] and x['bare'],
                           'fail_thrice':lambda x:x['failed'] and x['streak']>=3,
                           'thrice_bare':lambda x:x['failed'] and x['streak']>=3 and x['bare']}.items():
            chosen={}
            for r in sub:
                if fire(r):
                    chosen.setdefault((r['agent'],r['instance_id']),r)
            alerts.append(dict(sample=sample,policy=label,**summary(list(chosen.values()))))
    save('retry_flow',flow)
    save('retries',records)
    save('retry_summary',stats)
    save('retry_contrasts',comparisons)
    save('retry_alerts',alerts)


if __name__=='__main__':
    main()
