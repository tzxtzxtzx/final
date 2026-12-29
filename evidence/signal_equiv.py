"""Quotient by equivalence on the model domain, never by a common score."""
import json
from fractions import Fraction as F
from whole_score import game,Model,Skip,z
from whole_inputs import LOCAL,DATA,load,write,signature
from autosmt_sources import population,digest
from transfer_inputs import fragments
from autosmt import groups,changes,TEXT_LIMIT
from semantic_recovery import entails


def partition(lines):
    flat=[q for line in lines for q in line]
    if all(p==flat[0][0] and op in ('has','absent') and type(v)==str and v and not size
           for p,op,v,size in flat):
        def implies(a,b):
            return all(any(entails(q[1:3],t[1:3]) for q in a) for t in b)
        def equal(i,j):
            return implies(lines[i],lines[j]) and implies(lines[j],lines[i])
    else:
        m=Model()
        clauses=[z.And(*[m.term(q) for q in stmt]) for stmt in lines]
        s=z.Solver()
        s.set(timeout=400)
        s.add(m.finish())
        def equal(i,j):
            result=s.check(z.Xor(clauses[i],clauses[j]))
            if result==z.unknown:
                raise Skip()
            return result==z.unsat
    classes=[]
    for i in range(len(lines)):
        for c in classes:
            if equal(i,c[0]):
                c.append(i)
                break
        else:
            classes.append([i])
    return classes


def quotient(old,new):
    # Full feasibility is checked by game, including the containment shortcut.
    before=game(old,new)['fine']
    classes=partition(new)
    after=game(old,[new[c[0]] for c in classes])['fine'] if len(classes)<len(new) else before
    if before['score']!=after['score']:
        raise ValueError('loss of old requirements')
    return classes,before,after


def observed():
    pool=population()
    units=load('autosmt_units')
    context={(v.get('source','expanded'),v['task'],v['agent'],int(v['step']),v['delta']):(x,y)
             for v,x,y in json.loads(LOCAL.read_bytes())+json.loads((DATA/'whole_context.json').read_bytes())}
    for t,a,s,f,k,x,y in json.loads((DATA/'semantic_local.json').read_bytes()):
        if s=='patch':
            context[s,t,a,k,signature(json.dumps([x,y]))]='\n'.join(x),'\n'.join(y)
    rows=[]
    for i,v in enumerate(load('whole_groups'),1):
        if v['mode']!='root' or v['status']!='ok' or int(v['new'])<2:
            continue
        t,j=v['task'],int(v['unit'])
        if v['source']=='reference':
            unit=units[j-1]
            _,_,x,y=next(w for w in fragments(pool[t]) if digest(w[0].encode())==unit['file']
                        and str(w[1])==unit['hunk'])
        else:
            x,y=context[v['source'],t,v['agent'],j,v['delta']]
        token=TEXT_LIMIT.set(4096)
        try:
            a,b=[groups(s,d)[0] for s,d in zip((x,y),changes(x,y))]
        finally:
            TEXT_LIMIT.reset(token)
        k=next(k for k in a if signature(repr(k))==v['group'])
        lines={}
        for q,hit,line in b[k]:
            if hit or v['view']=='visible':
                lines.setdefault(line,[]).append(q)
        if len(lines)!=int(v['new']):
            raise ValueError('lost statement')
        row=dict(row=i,task=t,unit=j,view=v['view'],source=v['source'],players=len(lines),
                 full=v['full_parse'],unconverted=v['unconverted'],binding=v['binding'],classes='',members='')
        try:
            c=partition(list(lines.values()))
            row.update(classes=len(c),members='|'.join('+'.join(map(str,s)) for s in c))
        except (Skip,z.Z3Exception):
            pass
        rows.append(row)
    write('signal_equiv.csv',rows)


def stress():
    x,y=('x',),('y',)
    old=[[(x,'eq',1,False)],[(y,'eq',2,False)]]
    rows=[]
    for kind in ('joint','single'):
        for rep in range(5):
            checks=[[(x,'ge',1,False)],[(x,'le',1,False)]] if kind=='joint' else [old[0]]
            clone=[(x,'gt',0,False)] if kind=='joint' else [(x,'ge',1,False),(x,'le',1,False)]
            new=checks+[clone]*rep+[old[1]]
            classes,before,after=quotient(old,new)
            for i,c in enumerate(classes):
                rows.append(dict(kind=kind,repeats=rep,group=i,count=len(c),
                                 raw=str(sum(before['parts'][j][0] for j in c)),
                                 merged=str(after['parts'][i][0]),share=str(after['parts'][i][0]/len(c)),
                                 score=str(after['score'])))
    write('signal_stress.csv',rows)


if __name__=='__main__':
    stress()
    observed()
