"""Finite enumeration after development. Do not tune the witness generator on this grid."""
from itertools import product,combinations
from joint_core import Rule,accepts,candidates,examine
from benchmark import write


def grid():
    words=[''.join(t) for n in range(4) for t in product('ab',repeat=n)]
    domain=[[w] for w in words]
    old=[Rule((),'eq',['ab'])]
    options=[Rule((0,),op,v) for op in ('has','absent') for v in ('a','b','ab','ba')]
    options.extend(Rule((0,),'length',n) for n in (1,2,3))
    options.append(Rule((0,),'eq','ab'))
    for n in range(4):
        for extras in combinations(options,n):
            new=[Rule((),'length',1),*extras]
            generated=list(candidates(old,new))
            # Compare within the same finite space only.
            limited=[x for x in domain if x in generated]
            valid=[x for x in domain if accepts(new,x)]
            errors=[x for x in valid if not accepts(old,x)]
            state,proof,w=examine(old,new,limited,typed=True)
            # Independently check generation without restricting to the small alphabet.
            wide=examine(old,new,(x for x in generated if type(x)==list and
                         all(type(item)==str for item in x)),typed=True)[2]
            yield dict(extras='|'.join(r.op+'='+str(r.value) for r in extras),
                       domain=len(domain),generated=len(limited),accepted=len(valid),
                       escapes=len(errors),first=errors[0][0] if errors else '',
                       detected=int('escape' in w),state=state,proof=proof,
                       unrestricted_escape=int('escape' in wide))


if __name__=='__main__':
    rows=list(grid())
    write('joint_grid.csv',rows)
    print(len(rows),sum(r['accepted']==0 for r in rows))
    for k in ('escapes','detected','unrestricted_escape','proof'):
        print(k,sum(bool(r[k]) for r in rows))
    print('wider only',sum(not r['escapes'] and r['unrestricted_escape'] for r in rows))
    print('overlap',sum(bool(r['escapes']) and r['unrestricted_escape'] for r in rows))
