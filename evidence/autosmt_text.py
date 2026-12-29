"""Post-hoc exact encoding of str containment for one shared string projection."""
import z3 as z
from autosmt import groups,changes,TEXT_LIMIT
from autosmt_sources import digest,population
from transfer_inputs import fragments
from benchmark import load,write


def solve_tokens(left,right):
    words=sorted({w for op,w in left+right})
    if len(words)>150 or not words:
        return
    chars=set(''.join(words))
    sep=next((chr(i) for i in range(33,0x110000) if chr(i) not in chars),None)
    if sep is None:
        return
    solver=z.Solver()
    solver.set(timeout=1500)
    var={w:z.Bool('token'+str(j)) for j,w in enumerate(words)}
    for w in words:
        if w=='':
            solver.add(var[w])
        for u in words:
            if u!=w and u in w:
                solver.add(z.Implies(var[w],var[u]))
    def encode(pairs):
        return [var[w] if op=='has' else z.Not(var[w]) for op,w in pairs]
    old=z.And(*encode(left))
    new=z.And(*encode(right))
    def accepts(pairs,x):
        return all((w in x)==(op=='has') for op,w in pairs)
    answers={}
    proofs={}
    for k,test in [('old_sat',old),('new_sat',new),('escape',z.And(new,z.Not(old))),
                   ('reject',z.And(old,z.Not(new))),('blocked',z.And(encode(right)[0],z.Not(old),z.Not(new)))]:
        result=solver.check(test)
        answers[k]=str(result)
        if result==z.sat:
            model=solver.model()
            used=[w for w in words if z.is_true(model.eval(var[w],model_completion=True))]
            x=sep.join(used)
            if any((w in x)!=(w in used) for w in words):
                raise ValueError('model realization mismatch')
            a,b=accepts(left,x),accepts(right,x)
            if not {'old_sat':a,'new_sat':b,'escape':b and not a,'reject':a and not b,
                    'blocked':accepts(right[:1],x) and not a and not b}[k]:
                raise ValueError('predicate mismatch')
            proofs[k]=x
    if 'unknown' in answers.values():
        status='unknown'
    elif 'unsat' in (answers['old_sat'],answers['new_sat']):
        status='empty'
    else:
        status={('sat','sat'):'both',('sat','unsat'):'wider',('unsat','sat'):'narrower',
                ('unsat','unsat'):'equal'}[answers['escape'],answers['reject']]
    return status,answers,proofs


def run():
    pool=population()
    units=load('autosmt_units')
    rows=[]
    for group in load('autosmt_results'):
        if group['layer']!='reference':
            continue
        unit=units[int(group['unit'])-1]
        _,_,x,y=next(q for q in fragments(pool[unit['task']]) if digest(q[0].encode())==unit['file']
                     and str(q[1])==unit['hunk'])
        a,b=[groups(s,d)[0] for s,d in zip((x,y),changes(x,y))]
        key=next(k for k in a if digest(repr(k).encode())==group['group'])
        facts=[e[0] for e in a[key]+b[key]]
        if not all(p==facts[0][0] and op in ('has','absent') and type(value)==str and not size
                   for p,op,value,size in facts):
            continue
        solved=solve_tokens(*[[(op,v) for (p,op,v,_),_,_ in side[key]] for side in (a,b)])
        if solved is None:
            continue
        status,checks,proofs=solved
        conflicts=[k for k,v in checks.items() if group[k] not in (v,'unknown','') and v!='unknown']
        extended=''
        if unit['old_ir']!=unit['old'] or unit['new_ir']!=unit['new']:
            token=TEXT_LIMIT.set(4096)
            try:
                sides=[groups(s,d) for s,d in zip((x,y),changes(x,y))]
            finally:
                TEXT_LIMIT.reset(token)
            if all(n==m and key in side for side,n,m in sides):
                terms=[[f for f,_,_ in side[key]] for side,_,_ in sides]
                if all(p==facts[0][0] and op in ('has','absent') and type(v)==str and not size
                       for seq in terms for p,op,v,size in seq):
                    result=solve_tokens(*[[(op,v) for _,op,v,_ in seq] for seq in terms])
                    extended=result[0] if result else 'unknown'
        rows.append(dict(extended=extended,unit=group['unit'],group=group['group'],initial=group['status'],status=status,
                         conflicts='|'.join(conflicts),verified=len(proofs),**checks,
                         escape_sha=digest(proofs['escape'].encode()) if 'escape' in proofs else ''))
    write('autosmt_text.csv',rows)


if __name__=='__main__':
    run()
