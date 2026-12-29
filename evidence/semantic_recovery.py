"""Separate logical recovery of removed predicates from incidental rejection."""
from itertools import product
from benchmark import load,write
from autosmt_text import population,digest,fragments,groups,changes,solve_tokens


def entails(term,old):
    op,s=term
    mode,t=old
    if mode=='has' and not t:
        return True
    return mode==op and (t in s if op=='has' else s in t)


def closure(terms,atoms):
    # Independent check via all realizable membership profiles.
    words=sorted({w for op,w in atoms})
    if len(words)>18:
        raise ValueError('profile budget')
    implications=[(i,j) for i,w in enumerate(words) for j,s in enumerate(words) if i!=j and s in w]
    always=set(atoms)
    count=0
    for bits in product((False,True),repeat=len(words)):
        if ('' in words and not bits[0]) or any(bits[i] and not bits[j] for i,j in implications):
            continue
        true={('has' if bit else 'absent',w) for bit,w in zip(bits,words)}
        if terms<=true:
            count+=1
            always.intersection_update(true)
    if not count:
        raise ValueError('empty support')
    return always


def recovery(left,right):
    a,b=set(left),set(right)
    common=a & b
    added=sorted(b-common)
    full=closure(b,a|b)
    old=closure(a,a|b)
    for i,anchor in enumerate(added):
        base=common|{anchor}
        missing={q for q in a if not any(entails(p,q) for p in base)}
        recovered={q for q in missing if any(entails(p,q) for p in b)}
        if a-closure(base,a|b)!=missing or missing&full!=recovered:
            raise ValueError('per-term profile mismatch')
        if b-old!={q for q in b if not any(entails(p,q) for p in a)}:
            raise ValueError('extra mismatch')
        # Within consistent conjunctions of containment literals, implications
        # are unary. Cross-check the full-coverage decision against SAT.
        status,checks,_=solve_tokens(sorted(a),sorted(b))
        if status in ('unknown','empty'):
            raise ValueError('inconclusive')
        if (missing==recovered)!=(checks['escape']=='unsat'):
            raise ValueError('entailment disagreement')
        yield dict(anchor=i,missing=len(missing),restored=len(recovered),
                   extra=sum(not any(entails(p,q) for p in a) for q in b),
                   recovery=round(len(recovered)/len(missing),8) if missing else '')


def main():
    pool=population()
    units=load('autosmt_units')
    out=[]
    cache={}
    for row in load('compensation_tokens'):
        j=row['unit']
        pair=j,row['group']
        if pair not in cache:
            v=units[int(j)-1]
            _,_,x,y=next(w for w in fragments(pool[v['task']])
                         if digest(w[0].encode())==v['file'] and str(w[1])==v['hunk'])
            a,b=[groups(s,d)[0] for s,d in zip((x,y),changes(x,y))]
            key=next(k for k in a if digest(repr(k).encode())==row['group'])
            cache[pair]=list(recovery(*[[(op,w) for (_,op,w,_),_,_ in side[key]] for side in (a,b)]))
        info=cache[pair][int(row['anchor'])]
        out.append(dict(task=row['task'],unit=j,group=row['group'],rate=row['rate'],
                        old_accept_loss=row['old_accept_loss'],**info))
    write('semantic_recovery.csv',out)


if __name__=='__main__':
    main()
