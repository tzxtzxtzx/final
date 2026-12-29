"""Conjunctions over a shared, projected output. Only inspect built-in values."""
from dataclasses import dataclass
from itertools import product


@dataclass(frozen=True)
class Rule:
    path: tuple
    op: str
    value: object

    def accepts(self,root):
        try:
            x=root
            for key in self.path:
                if type(x) not in (dict,list,tuple):
                    return False
                x=x[key]
            if self.op=='length':
                return len(x)==self.value
            if self.op=='eq':
                return x==self.value
            if self.op=='has':
                return self.value in x
            if self.op=='absent':
                return self.value not in x
            if self.op=='is':
                return x is self.value
            if self.op=='notnull':
                return x is not None
        except (TypeError,KeyError,IndexError):
            return False
        raise ValueError(self.op)


def accepts(rules,x):
    return all(r.accepts(x) for r in rules)


def fixes(value,path,rules):
    """Sufficient implication for ordinary built-in containers with a fixed type schema."""
    if Rule(path,'eq',value) in rules:
        return True
    if type(value) not in (dict,list,tuple) or Rule(path,'length',len(value)) not in rules:
        return False
    items=value.items() if type(value)==dict else enumerate(value)
    return all(fixes(v,path+(k,),rules) for k,v in items)


def mutations(x):
    if type(x)==str:
        yield ''
        yield x+'!'
        yield x[::-1]
        yield x[:-1]
        yield 'other'
    elif type(x) in (list,tuple,dict):
        if type(x)==dict:
            yield {**x,'__extra__':['other']}
        else:
            yield type(x)(reversed(x))
            yield type(x)([*x,'extra'])
        for key,v in (x.items() if type(x)==dict else enumerate(x)):
            a=dict(x) if type(x)==dict else list(x)
            del a[key]
            yield type(x)(a)
            for v2 in mutations(v):
                b=dict(x) if type(x)==dict else list(x)
                b[key]=v2
                yield type(x)(b)
    elif type(x) in (int,float):
        yield x+1
    elif type(x)==bool:
        yield not x
    else:
        yield 'other'


def candidates(old,new):
    values=[r.value for r in old+new if not r.path and r.op=='eq']
    for x in values:
        yield x
        yield from mutations(x)
    # Construct an output satisfying all positive substring constraints at each path.
    grouped={}
    for r in new:
        if r.op=='has' and isinstance(r.value,str):
            grouped.setdefault(r.path,[]).append(r.value)
    for path,tokens in grouped.items():
        text=' '.join(tokens)
        for seed in values:
            for message in (text,'other',text+'!'):
                try:
                    def put(value,p):
                        if not p:
                            return message
                        k=p[0]
                        clone=dict(value) if isinstance(value,dict) else list(value)
                        clone[k]=put(value[k],p[1:])
                        return type(value)(clone)
                    built=put(seed,path)
                    yield built
                    yield from mutations(built)
                except (KeyError,TypeError,IndexError):
                    continue
    yield from ('','other',[],{},[None],None)


def examine(old,new,probes,anchor=0,typed=False):
    """Compare old conjunction with one replacement and with the full new group."""
    if not old or not new:
        raise ValueError('empty groups require a separate deletion analysis')
    observed={}
    seen=set()
    for x in probes:
        k=repr(x)
        if k in seen:
            continue
        seen.add(k)
        before=accepts(old,x)
        single=new[anchor].accepts(x)
        after=accepts(new,x)
        if after:
            observed.setdefault('accepted',x)
        if not before and single:
            observed.setdefault('escape' if after else 'blocked',x)
        if before and not after:
            observed.setdefault('rejected',x)
    proof=''
    if 'accepted' in observed:
        if all(r in new for r in old):
            proof='retained'
        elif typed and len(old)==1 and old[0].op=='eq' and not old[0].path and fixes(old[0].value,(),new):
            proof='fixed_shape'
    if proof and 'escape' in observed:
        raise ValueError('witness contradicts proof')
    if 'escape' in observed:
        status='partial' if 'blocked' in observed else 'escape'
    elif proof and 'blocked' in observed:
        status='complete'
    elif proof:
        status='implied'
    else:
        status='unknown'
    return status,proof,observed


def controls():
    # Exhaust all strings and pairs in this declared small domain, independent of generated probes.
    domain=[list(v) for n in range(4) for v in product(('', 'ab','ab!','a','b','ba'),repeat=n)]
    old=[Rule((),'eq',['ab'])]
    anchor=Rule((),'length',1)
    for name,extra in [('length',[]),('parts',[Rule((0,),'has',s) for s in 'ab']),
                       ('exact',[Rule((0,),'eq','ab')]),('unrelated',[Rule((0,),'has','')]),
                       ('contradiction',[Rule((0,),'eq','a'),Rule((0,),'eq','b')])]:
        new=[anchor]+extra
        status,proof,w=examine(old,new,domain,typed=True)
        yield dict(control=name,status=status,proof=proof,domain=len(domain),
                   escapes=sum(accepts(new,x) and not accepts(old,x) for x in domain),
                   accepts=sum(accepts(new,x) for x in domain))
