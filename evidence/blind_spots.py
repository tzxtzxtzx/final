"""Exhaustive finite-domain experiment using only locally defined Boolean functions."""
from itertools import combinations,product
from math import comb
from loss_audit import audit
from benchmark import write

# Two switches must disagree to turn on the lamp. Truth table ordered 00,01,10,11.
SPEC='0110'
DOMAIN=range(4)
TABLES=[''.join(bits) for bits in product('01',repeat=4)]
WRONG=set(TABLES)-{SPEC}
# Fixed probes: stuck off, stuck on, and both-on fault.
PROBES=('0000','1111','0111')


def run(checks,table):
    return 'P' if all(table[i]==SPEC[i] for i in checks) else 'F'


def observation(checks,submission):
    return dict(ref=run(checks,SPEC),base=run(checks,PROBES[0]),
                agent=run(checks,submission),tests=str(len(checks)),skipped='0',
                **{'m'+str(i):run(checks,p) for i,p in enumerate(PROBES)})


def experiment():
    # The oracle enumerates every incorrect implementation, independently of the detector.
    suites=[s for n in range(1,5) for s in combinations(DOMAIN,n)]
    detected={s:{t for t in WRONG if run(s,t)=='F'} for s in suites}
    for a,b in product(suites,repeat=2):
        if a==b:
            continue
        lost=detected[a]-detected[b]
        gained=detected[b]-detected[a]
        truth='mixed' if lost and gained else 'loss' if lost else 'gain' if gained else 'equal'
        candidates=sorted(WRONG-set(PROBES))
        flags=[audit(observation(a,t),observation(b,t)) for t in candidates]
        counts=dict(strict=sum(f['strict_candidate'] for f in flags),
                    combined=sum(bool('submission_signal_lost' in f['flags'] or f['lost']) for f in flags),
                    mutation=len(flags) if flags[0]['lost'] else 0)
        for k in (1,3,12):
            # Count subsets containing at least one witness by complement.
            total=comb(len(flags),k)
            yield dict(A=''.join(map(str,a)),B=''.join(map(str,b)),truth=truth,
                       lost=len(lost),gain=len(gained),k=k,windows=total,
                       **{n:total-comb(len(flags)-count,k) for n,count in counts.items()})


def summarize(rows):
    for k in (1,3,12):
        for name in ('mutation','strict','combined'):
            group=[r for r in rows if r['k']==k]
            pos=[r for r in group if r['lost']]
            neg=[r for r in group if not r['lost']]
            yield dict(k=k,method=name,pairs=len(group),with_loss=len(pos),
                       hits=sum(r[name] for r in pos),trials=sum(r['windows'] for r in pos),
                       sensitivity=sum(r[name] for r in pos)/sum(r['windows'] for r in pos),
                       false_alarms=sum(r[name] for r in neg),
                       mixed_pairs=sum(r['truth']=='mixed' for r in pos))


if __name__=='__main__':
    rows=list(experiment())
    write('blind_spots.csv',rows)
    write('blind_summary.csv',list(summarize(rows)))
