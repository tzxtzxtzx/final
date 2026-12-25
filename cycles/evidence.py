"""Retrospective evidence categories and script drift checks. No inferred agent intent."""
from collections import defaultdict
from archive import HERE,read,save
from episodes import decode


def tier(row,seq):
    k=int(row['step'])
    old=seq[int(row['anchor']):k-1]
    future=seq[k:]
    tests=[x for x in old if x['phase']=='T']
    failed={x['request']:x['step'] for x in tests if x['test']=='fail'}
    fixed=[x for x in future if x['request'] in failed and x['test']=='pass' and not x['error']]
    # The old failure may have cleared before rollback. Require a fresh failure
    # on the returned state followed by one source edit and the same test passing.
    clean=False
    link=None
    for trial in future:
        if trial['phase']=='S':
            break
        if trial['test']!='fail':
            continue
        retry=next((x for x in seq[trial['step']:] if x['phase']=='T'
                    and x['request']==trial['request']),None)
        if retry and retry['test']=='pass' and not retry['error']:
            edits=[x['phase'] for x in seq[trial['step']:retry['step']-1] if x['phase'] in 'SE']
            if edits==['S']:
                clean=True
                link=(trial['step'],retry['step'])
                break
    assert bool(fixed)==bool(int(row['recovery']))
    block=[]
    for x in future:
        if x['phase']=='S':
            break
        block.append(x)
    tested=any(x['phase']=='T' for x in block)
    new=any(x['phase'] in ('R','T') and x['request'] not in {z['request'] for z in seq[:k]} for x in block)
    compared=any(x['phase']=='T' and x['request'] in {z['request'] for z in tests} for x in block)
    if clean:
        label='controlled_recovery'
    elif int(row['new_endpoint']):
        label='new_endpoint'
    elif tested:
        label='probe_on_return'
    elif int(row['closed']) and not new:
        label='possible_stall'
    else:
        label='unclear'
    return dict(tier=label,tested=int(tested),fresh_request=int(new),same_probe=int(compared),
                clean=int(clean),failure_step=link[0] if link else None,pass_step=link[1] if link else None,
                edited_recovery=int(bool(fixed) and all(any(z['phase']=='E' for z in
                    seq[failed[x['request']]:x['step']-1]) for x in fixed)))


def evaluate(steps,paths):
    out=[]
    for r in paths:
        if r['sample']=='new' and r['first']=='1':
            g=steps[r['agent'],r['instance_id']]
            out.append(dict(**r,**tier(r,g)))
    return out


def pairs(g):
    previous={}
    for x in g:
        if x['phase']!='T':
            continue
        req=x['request']
        old=previous.get(req)
        previous[req]=x
        if not old:
            continue
        gap=g[old['step']:x['step']-1]
        changed=any(y['phase']=='S' for y in gap)
        context=any(y['phase']=='E' for y in gap)
        moved=int(x['script'])>old['step']
        yield dict(step=x['step'],prior=old['step'],request=req,source=int(changed),other=int(context),
                   script=int(moved),fail=int(old['test']=='fail'),
                   passed=int(x['test']=='pass' and not x['error']),negative=int(old['negative']))


def main():
    groups=defaultdict(list)
    for x in read(HERE/'steps.csv'):
        groups[x['agent'],x['instance_id']].append(x)
    rows=[]
    flags=[]
    for (a,t),g in groups.items():
        decode(g)
        for x in g:
            if int(x['negative']):
                flags.append(dict(agent=a,instance_id=t,step=x['step'],request=x['request'],
                                  error=x['error'],test=x['test']))
        for x in pairs(g):
            rows.append(dict(agent=a,instance_id=t,**x))
    save('repeated_tests',rows)
    save('printed_warnings',flags)
    stats=[]
    for scope in ('all','after_failure','negative'):
        group=[x for x in rows if scope=='all' or (scope=='after_failure' and x['fail'])
               or (scope=='negative' and x['negative'])]
        for k in ('all','source_only','other_only','both','neither','script'):
            sub=[x for x in group if k=='all' or (k=='script' and x['script']) or
                 k=={(1,1):'both',(1,0):'source_only',(0,1):'other_only',(0,0):'neither'}[x['source'],x['other']]]
            stats.append(dict(scope=scope,context=k,n=len(sub),runs=len({(x['agent'],x['instance_id']) for x in sub}),
                              script=sum(x['script'] for x in sub),passed=sum(x['passed'] for x in sub)))
    save('test_context',stats)
    scored=evaluate(groups,read(HERE/'exact_paths.csv'))
    save('evidence',scored)
    summary=[]
    for group in ('all','first','second','snapshot'):
        for tier_name in ('all','controlled_recovery','new_endpoint','probe_on_return','possible_stall','unclear'):
            sub=[x for x in scored if group in ('all',x['batch']) and tier_name in ('all',x['tier'])]
            summary.append(dict(group=group,tier=tier_name,n=len(sub),tasks=len({x['instance_id'] for x in sub}),
                                **{k:sum(int(x[k] or 0) for x in sub)
                                   for k in ('tested','fresh_request','same_probe','clean','closed','edited_recovery','resolved')},
                                labels=sum(x['resolved']!='' for x in sub)))
    save('evidence_summary',summary)


if __name__=='__main__':
    main()
