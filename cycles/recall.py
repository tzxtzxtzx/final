"""A non-blocking prefix reminder. Test an earlier status, never infer a fresh one."""
import argparse
import json
from collections import defaultdict
from archive import HERE,read,save
from episodes import decode


def remind(seq):
    # At alert time, surface failed requests strictly before that step.
    root={0:0}
    current=0
    failed={}
    for i,x in enumerate(seq):
        if not x['tracked']:
            break
        if x['phase']=='T':
            if x['test']=='fail':
                failed[x['request']]=(i+1,current)
            if x['test']=='pass' and not x['error']:
                failed.pop(x['request'],None)
        if x['phase']!='S':
            continue
        a=x['anchor']
        current=i+1 if a is None else root[a]
        root[i+1]=current
        if a is not None:
            # Rank unresolved failures at this source state before more recent failures elsewhere.
            candidates=[(s==current,k,req) for req,(k,s) in failed.items()]
            match,k,req=max(candidates,default=(False,None,None))
            yield dict(step=i+1,anchor=a,origin=current,active=len(failed),
                       same_state=int(match),failed_step=k,request=req)


def followup(seq,row):
    k,req=row['step'],row['request']
    later=seq[k:]
    retry=next((x for x in later if x['phase']=='T' and x['request']==req),None)
    through=seq[k:retry['step']-1] if retry else []
    return dict(retry=int(bool(retry)),within10=int(bool(retry and retry['step']<=k+10)),
                unchanged=int(bool(retry and not any(x['phase'] in 'SE' for x in through))),
                recovered=int(bool(retry and retry['test']=='pass' and not retry['error'])),
                failed_again=int(bool(retry and retry['test']=='fail')))


def views():
    stream=defaultdict(list)
    for r in read(HERE/'steps.csv'):
        r.update(tracked=r['track3'],revisit=r['v3'],trigram='same' if r['v3'] else '')
        stream[r['agent'],r['instance_id']].append(r)
    return {k:decode(seq) for k,seq in stream.items()}


def main():
    rows=[]
    for (a,t),seq in views().items():
        for i,r in enumerate(remind(seq)):
            rows.append(dict(agent=a,instance_id=t,first=int(i==0),**r,**followup(seq,r)))
    save('reminders',rows)
    stats=[]
    for unit in ('first','all'):
        g=[r for r in rows if r['first'] or unit=='all']
        for group in ('any','available','same_state'):
            sub=[r for r in g if group=='any' or (group=='available' and r['active'])
                 or (group=='same_state' and r['same_state'])]
            stats.append(dict(unit=unit,group=group,n=len(sub),**{k:sum(x[k] for x in sub)
                              for k in ('retry','within10','unchanged','recovered','failed_again')}))
    save('recall_summary',stats)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--show',nargs=2,metavar=('AGENT','TASK'))
    parser.add_argument('--steps',type=int)
    args=parser.parse_args()
    if args.show:
        if args.steps is not None and args.steps<=0:
            parser.error('use a positive prefix length')
        seq=views().get(tuple(args.show))
        if not seq:
            parser.error('no such archived run')
        print(json.dumps(list(remind(seq[:args.steps])),indent=2))
    else:
        main()
