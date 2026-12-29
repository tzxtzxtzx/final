"""Exact finite-space attribution, including correlation between baseline and current result."""
from itertools import product,combinations
from math import factorial
from fractions import Fraction as Q
from benchmark import load,write


def subsets(n):
    return [frozenset(x) for size in range(n+1) for x in combinations(range(n),size)]


def score(case,policy,names,points):
    # Input is conditional on passing the primary constraint (four folds, or one message).
    # Each point is (old_accept, additional test bits, nonnegative integer weight).
    n=len(names)
    bins={}
    for accepted,bits,w in points:
        key=accepted,tuple(bits)
        bins[key]=bins.get(key,0)+w
    space=subsets(n)
    full=space[-1]
    def mass(group,old):
        return sum(w for (ok,bits),w in bins.items() if old==ok and all(bits[i] for i in group))
    total=mass(space[0],False)
    valid=mass(space[0],True)
    escapes={s:mass(s,False) for s in space}
    remains=escapes[full]
    same=[s for s in space if escapes[s]==remains and mass(s,True)==mass(full,True)]
    minimal=[s for s in same if len(s)==len(same[0])]
    def rate(x,d):
        return round(float(x/d),8) if d else ''
    base=dict(case=case,policy=policy,old_reject_mass=total,old_accept_mass=valid,
              compensation=rate(total-remains,total),residual=rate(remains,total),
              false_reject=rate(valid-mass(full,True),valid),min_size=len(same[0]),
              min_sets='|'.join('+'.join(names[i] for i in sorted(s)) or 'empty' for s in minimal))
    parts=[]
    for i,k in enumerate(names):
        value=Q(0)
        for s in space:
            if i not in s:
                value+=Q(factorial(len(s))*factorial(n-len(s)-1),factorial(n))*(escapes[s]-escapes[s|{i}])
        parts.append(dict(case=case,policy=policy,check=k,
                          unique=rate(escapes[full-{i}]-remains,total),shapley=rate(value,total)))
    return base,parts


def fold_cases():
    pairs=[(r['first'],r['second']) for r in load('transfer_folds')]
    original=('1 4','2 3')
    def split_ok(v):
        i,j=map(int,v.split())
        return i<3<=j
    for policy in ('uniform','near','far','independent_draw','trusted'):
        pts=[]
        for pair in pairs:
            d=sum(p!=q for p,q in zip(pair,original))
            weight={'near':4**(2-d),'far':4**d}.get(policy,1)
            # baseline sampled uniformly from the same 100 plans, or from a known fixed oracle
            equality=[(True,1),(False,99)] if policy=='independent_draw' else [(pair==original if policy=='trusted' else True,1)]
            for stable,mult in equality:
                pts.append((pair==original,[stable,*map(split_ok,pair)],weight*mult))
        yield score('13124',policy,['repeat','fold1','fold2'],pts)


def message_cases():
    a='Select a valid choice'
    b='is not one of the available choices'
    ref=a+'. That choice '+b+'.'
    for policy in ('uniform','near','far'):
        pts=[]
        for first,second,middle,suffix in product([a,'X'],[b,'Y'],['. That choice ',''],['.','!']):
            msg=first+middle+second+suffix
            d=sum([first!=a,second!=b,middle!='. That choice ',suffix!='.'])
            weight={'near':4**(4-d),'far':4**d}.get(policy,1)
            pts.append((msg==ref,[a in msg,b in msg],weight))
        yield score('13933_constructed',policy,['prefix_token','second_token'],pts)


def bounds(c,r,k):
    # Each point may receive any weight in [1,k]. Endpoint assignments attain both extrema.
    if min(c,r)<0 or k<1:
        raise ValueError('invalid masses or ratio')
    if not c+r:
        return '', ''
    return round(c/(c+k*r),8),round(k*c/(k*c+r),8)


if __name__=='__main__':
    rows=[*fold_cases(),*message_cases()]
    ranges=[]
    for row,_ in rows:
        if row['policy']=='uniform':
            total=row['old_reject_mass']
            r=round(row['residual']*total)
            for k in (1,2,4,10):
                lo,hi=bounds(total-r,r,k)
                ranges.append(dict(case=row['case'],ratio=k,low=lo,high=hi))
    write('compensation_bounds.csv',ranges)
    write('compensation_rates.csv',[r for r,_ in rows])
    write('compensation_contributions.csv',[p for _,parts in rows for p in parts])
