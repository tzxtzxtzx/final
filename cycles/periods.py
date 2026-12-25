"""Post hoc recurrence of whole action blocks. Every decision uses only a completed prefix."""
from collections import defaultdict
from archive import HERE,read,save


def scan(g,limit=12):
    requests=[]
    pairs=[]
    for i,x in enumerate(g,1):
        requests.append(x['request'])
        pairs.append((x['request'],x['reply']))
        for p in range(1,min(limit,i//2)+1):
            if requests[-2*p:-p]!=requests[-p:]:
                continue
            unit=g[i-p:i]
            if not all(int(z['nonempty']) for z in unit) or not any(z['phase'] in 'RTSE' for z in unit):
                continue
            for label,keys in [('request',requests),('exact',pairs)]:
                if label=='exact' and (not all(int(z['reply']) for z in unit) or pairs[-2*p:-p]!=pairs[-p:]):
                    continue
                times=2
                while (times+1)*p<=i and keys[i-(times+1)*p:i-times*p]==keys[-p:]:
                    times+=1
                yield dict(step=i,start=i-times*p+1,period=p,rounds=times,scope=label,
                           phases=''.join(z['phase'] for z in unit),
                           edits=int(any(z['phase']=='S' for z in unit)),
                           probe=int(any(z['phase']=='T' for z in unit)),
                           bad=int(any(z['phase']=='T' and (int(z['error']) or z['test']=='fail') for z in unit)))


def main():
    runs={(r['agent'],r['instance_id']):r for r in read(HERE/'runs.csv')}
    seq=defaultdict(list)
    for r in read(HERE/'steps.csv'):
        seq[r['agent'],r['instance_id']].append(r)
    hits=[]
    for key,g in seq.items():
        r=runs[key]
        for m in scan(g):
            future=g[m['step']:]
            block=g[m['step']-m['period']:m['step']]
            repeated=0
            for j,x in enumerate(future):
                b=block[j%m['period']]
                if x['request']!=b['request'] or (m['scope']=='exact' and x['reply']!=b['reply']):
                    break
                repeated+=1
            hits.append(dict(agent=key[0],instance_id=key[1],batch=r['batch'],status=r['status'],**m,
                             left=len(future),extra=repeated,terminal=int(repeated==len(future)),resolved=r['resolved']))
    save('blocks',hits)
    stats=[]
    for scope in ('request','exact'):
        for minimum in (2,3,4,5):
            for focus in ('all','edit_test','edit_failed_test'):
                chosen={}
                for x in hits:
                    if x['scope']!=scope or x['rounds']<minimum:
                        continue
                    if focus!='all' and not (x['edits'] and x['probe']):
                        continue
                    if focus=='edit_failed_test' and not x['bad']:
                        continue
                    chosen.setdefault((x['agent'],x['instance_id']),x)
                values=list(chosen.values())
                stats.append(dict(scope=scope,minimum=minimum,focus=focus,n=len(values),
                            labeled=sum(x['resolved']!='' for x in values),
                            passed=sum(x['resolved']=='1' for x in values),
                            extra=sum(x['extra'] for x in values),
                            persists=sum(x['extra']>=x['period'] for x in values),
                            terminal_more=sum(x['terminal'] and x['left']>=x['period'] for x in values)))
    save('block_policies',stats)


if __name__=='__main__':
    main()
