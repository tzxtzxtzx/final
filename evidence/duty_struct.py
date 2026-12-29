"""Separate retained structural properties from recovery by other assertions."""
import json
import z3 as z
from autosmt import Model,groups,changes,Skip,TEXT_LIMIT
from autosmt_sources import population,digest
from semantic_agents import DATA,signature,load,write
from transfer_inputs import fragments


def split(f):
    p,op,value,size=f
    if op=='eq' and not size and type(value) in (list,tuple,dict):
        yield p,'eq',len(value),True
        for k,x in (value.items() if type(value)==dict else enumerate(value)):
            yield from split((p+(k,),'eq',x,False))
    else:
        yield f


def measure(old,new):
    """Each new statement is a single anchor, never split it into synthetic checks."""
    if any(type(f[2]) in (tuple,list,dict) and f[1]!='eq' for f in old):
        raise Skip()
    m=Model()
    left=[m.term(f) for f in old]
    atoms=list(dict.fromkeys(q for f in old for q in split(f)))
    tests=[m.term(q) for q in atoms]
    right=[z.And(*[m.term(q) for q in stmt]) for stmt in new]
    s=z.Solver()
    s.set(timeout=2000)
    tokens={}
    for stmt in new:
        for path,op,value,_ in stmt:
            if op=='has' and type(value)==str:
                tokens.setdefault(path,[]).append(value)
    hint=[(m.var(path,'str'),z.StringVal('|'.join(parts)+'!')) for path,parts in tokens.items()]
    domain=m.finish()
    s.add(domain)
    fast=z.Solver()
    fast.set(timeout=300)

    def sat(expr):
        # A concrete string can prove SAT only. Never infer UNSAT from this restriction.
        if tokens and fast.check(z.simplify(z.substitute(z.And(domain,expr),*hint)))==z.sat:
            return True
        ans=s.check(expr)
        if ans==z.unknown:
            raise Skip()
        return ans==z.sat
    full=z.And(*right)
    if not sat(z.And(*left)) or not sat(full):
        raise Skip()
    if sat(z.Xor(z.And(*left),z.And(*tests))):
        raise ValueError('decomposition changed truth')
    missing={i for i,q in enumerate(tests) if sat(z.And(full,z.Not(q)))}
    if bool(missing)!=sat(z.And(full,z.Not(z.And(*left)))):
        raise ValueError('implication mismatch')
    rows=[]
    for i,b in enumerate(right):
        gap={j for j,q in enumerate(tests) if sat(z.And(b,z.Not(q)))}
        if not missing<=gap:
            raise ValueError('nonmonotone')
        rows.append(dict(anchor=i,statements=len(new),atoms=len(atoms),retained=len(atoms)-len(missing),
                         gap=len(gap),restored=len(gap-missing),remaining=len(missing),
                         partial=int(0<len(missing)<len(gap))))
    return rows


def evaluate(meta,x,y):
    token=TEXT_LIMIT.set(4096)
    try:
        sides=[groups(s,d) for s,d in zip((x,y),changes(x,y))]
    finally:
        TEXT_LIMIT.reset(token)
    a,b=[v[0] for v in sides]
    for k in sorted(a.keys()&b.keys()):
        # Restrict to changed statements on each side. Shared context is outside this projection.
        old=[q for q,h,_ in a[k] if h]
        if not any(type(q[2]) in (tuple,list,dict) for q in old):
            continue
        new={}
        for q,h,line in b[k]:
            if h:
                new.setdefault(line,[]).append(q)
        if not new:
            continue
        info=dict(**meta,group=signature(repr(k)),unconverted=sum(n-m for _,n,m in sides))
        try:
            for row in measure(old,list(new.values())):
                yield dict(**info,**row)
        except (Skip,TypeError,z.Z3Exception):
            yield dict(**info,**dict.fromkeys('anchor statements atoms retained gap restored remaining partial'.split(),''))


def main():
    rows=[]
    pool=population()
    guards={int(v['unit']):v['eligible'] for v in load('semantic_guard')}
    for v in load('autosmt_units'):
        j=int(v['unit'])
        if j not in guards:
            continue
        _,_,x,y=next(w for w in fragments(pool[v['task']])
                     if digest(w[0].encode())==v['file'] and str(w[1])==v['hunk'])
        rows.extend(evaluate(dict(task=v['task'],source='reference',agent='gold',
                                  unit=j,guard=guards[j],delta=''),x,y))
    for t,a,src,f,k,x,y in json.loads((DATA/'semantic_local.json').read_bytes()):
        rows.extend(evaluate(dict(task=t,source=src,agent=a,unit=k,guard='',
                                  delta=signature(json.dumps([x,y]))),'\n'.join(x),'\n'.join(y)))
    write('duty_struct.csv',rows)


if __name__=='__main__':
    main()
