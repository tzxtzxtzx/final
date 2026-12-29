"""Coalition value = fraction of old duties logically implied. No designated anchor."""
from fractions import Fraction as F
from math import comb
import z3 as z
from duty_struct import Model,Skip,split


def credit(masks,n,weights):
    if len(masks)!=1<<n or not n or not weights or min(weights)<=0 or masks[0]:
        raise ValueError('invalid game')
    full=(1<<n)-1
    total=sum(weights)
    values=[sum((w for j,w in enumerate(weights) if m>>j&1),F(0))/total for m in masks]
    minimal=[s for s,m in enumerate(masks) if m==masks[-1] and
             all(masks[s^(1<<i)]!=m for i in range(n) if s>>i&1)]
    smallest=min(s.bit_count() for s in minimal)
    parts=[]
    for i in range(n):
        bit=1<<i
        phi=F(0)
        for s in range(1<<n):
            if s&bit:
                continue
            if masks[s]&~masks[s|bit]:
                raise ValueError('nonmonotone')
            phi+=(values[s|bit]-values[s])/ (n*comb(n-1,s.bit_count()))
        parts.append((phi,values[-1]-values[full^bit],values[bit]))
    if sum(p[0] for p in parts)!=values[-1]:
        raise ValueError('credit mismatch')
    single=0
    for i in range(n):
        single|=masks[1<<i]
    return dict(score=values[-1],size=smallest,sets=[s for s in minimal if s.bit_count()==smallest],
                synergy=(masks[-1]&~single).bit_count(),parts=parts)


def game(old,new):
    # old/new are lists of statements, each a conjunction of facts.
    if not old or not new or len(new)>8:
        raise Skip()
    if any(not line for line in old+new):
        raise Skip()
    flat=[q for line in old+new for q in line]
    if all(q[0]==flat[0][0] and q[1] in ('has','absent') and
           type(q[2])==str and not q[3] for q in flat):
        # Exact only for containment on a single reachable string. Indexed paths
        # still require a valid path, so the empty coalition never proves a term.
        from semantic_recovery import entails
        a,b=[[[q[1:3] for q in line] for line in side] for side in (old,new)]
        for side in (a,b):
            terms=[t for line in side for t in line]
            if any(w=='' or any(p=='has' and w in s for p,s in terms) and op=='absent' for op,w in terms):
                raise Skip()
        atoms=list(dict.fromkeys(t for line in a for t in line))
        masks=[]
        coarse=[]
        for mask in range(1<<len(b)):
            facts=[q for j,line in enumerate(b) if mask>>j&1 for q in line]
            known={t for t in atoms if any(entails(q,t) for q in facts)}
            masks.append(sum(1<<j for j,t in enumerate(atoms) if t in known))
            coarse.append(sum(1<<j for j,line in enumerate(a) if set(line)<=known))
        weights=[sum(F(1,len(set(line))) for line in a if t in line) for t in atoms]
        return dict(atoms=len(atoms),statements=len(a),players=len(b),
                    coarse=credit(coarse,len(b),[1]*len(a)),
                    fine=credit(masks,len(b),[1]*len(atoms)),
                    balanced=credit(masks,len(b),weights))
    m=Model()
    original=[z.And(*[m.term(q) for q in line]) for line in old]
    pieces=[list(dict.fromkeys(q for f in line for q in split(f))) for line in old]
    atoms=list(dict.fromkeys(q for line in pieces for q in line))
    tests=[m.term(q) for q in atoms]
    right=[z.And(*[m.term(q) for q in line]) for line in new]
    tokens={}
    for line in new:
        for p,op,v,_ in line:
            if op=='has' and type(v)==str:
                tokens.setdefault(p,[]).append(v)
    hint=[(m.var(p,'str'),z.StringVal('|'.join(v)+'!')) for p,v in tokens.items()]
    for line in new:
        for f in line:
            for p,op,v,size in split(f):
                if op=='eq' and type(v)==str and p not in tokens:
                    hint.append((m.var(p,'str'),z.StringVal(v)))
                    tokens[p]=[v]
    domain=m.finish()
    solver=z.Solver()
    solver.set(timeout=900)
    solver.add(domain)
    fast=z.Solver()
    fast.set(timeout=150)
    def sat(expr,candidate=None):
        if candidate and fast.check(z.simplify(z.substitute(z.And(domain,expr),*candidate)))==z.sat:
            return True
        if hint and fast.check(z.simplify(z.substitute(z.And(domain,expr),*hint)))==z.sat:
            return True
        ans=solver.check(expr)
        if ans==z.unknown:
            raise Skip()
        return ans==z.sat
    if not sat(z.And(*original)) or not sat(z.And(*right)):
        raise Skip()
    ids=[sum(1<<atoms.index(q) for q in line) for line in pieces]
    for expr,line in zip(original,pieces):
        if sat(z.Xor(expr,z.And(*[tests[atoms.index(q)] for q in line]))):
            raise ValueError('lossy decomposition')
    n=len(new)
    masks=[]
    for s in range(1<<n):
        condition=z.And(*[r for j,r in enumerate(right) if s>>j&1])
        selected={}
        for idx,line in enumerate(new):
            if s>>idx&1:
                for p,op,v,_ in line:
                    if op=='has' and type(v)==str:
                        selected.setdefault(p,[]).append(v)
        candidate=[(m.var(p,'str'),z.StringVal('|'.join(selected.get(p,[])))) for p in tokens]
        known=0
        for j in range(n):
            if s>>j&1:
                known|=masks[s^(1<<j)]
        for j,test in enumerate(tests):
            if not known>>j&1 and not sat(z.And(condition,z.Not(test)),candidate):
                known|=1<<j
        masks.append(known)
    # Remove properties true in the domain even without checks.
    base=masks[0]
    active=[j for j in range(len(atoms)) if not base>>j&1]
    ids=[i&~base for i in ids if i&~base]
    if not ids:
        raise Skip()
    fine=[sum(1<<k for k,j in enumerate(active) if s>>j&1) for s in masks]
    coarse=[sum(1<<k for k,bits in enumerate(ids) if s&bits==bits) for s in masks]
    balanced=[sum(F(1,bits.bit_count()) for bits in ids if bits>>j&1) for j in active]
    return dict(atoms=len(active),statements=len(ids),players=n,
                coarse=credit(coarse,n,[1]*len(ids)),
                fine=credit(fine,n,[1]*len(active)),
                balanced=credit(fine,n,balanced))
