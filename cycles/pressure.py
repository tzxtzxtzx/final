"""Synthetic probes with known full text. No generated string is executed."""
from collections import Counter
import random
from archive import save,signals
from variants import revise


def streams():
    rng=random.Random(314159)
    for i in range(100):
        a,b,c,d=rng.sample(list('abcdefGHIJK0123459甲乙丙丁πΩ'),4)
        yield 'reverse',[(0,a,b),(0,b,a)]
        yield 'indirect',[(0,a,b),(0,b,c),(0,c,a)]
        yield 'two_files',[(0,a,b),(1,b,c),(0,b,a),(1,c,b)]
        yield 'file_swap',[(0,a,b),(1,b,a)]
        yield 'move',[(0,a+b,b+a)]
        left=a+a+b+a+a+c+a+a
        right=a+a+c+a+a+b+a+a
        yield 'same_trigram',[(0,left,right)]
        yield 'two_moves',[(0,left,d),(0,d,right)]
        yield 'earlier_anchor',[(0,left,right),(0,right,left)]
        yield 'multiple_anchor',[(0,a+b,c),(0,c,b+a),(0,b+a,a+b)]
        yield 'insertion',[(0,'',a+'\n'),(0,a+'\n','')]
        # Observation loss: the second change is deliberately hidden from both monitors.
        yield 'missing_write',[(0,a,b),(1,c,d),(0,b,a)]


def experiment(name,triples):
    texts={}
    for f,old,new in triples:
        texts.setdefault(f,old)
    initial=tuple(texts.values())
    states={initial:0}
    events=[]
    for k,(f,old,new) in enumerate(triples,1):
        assert texts[f]==old
        texts[f]=new
        if name=='missing_write' and k==2:
            continue
        state=tuple(texts.values())
        anchor=states.get(state)
        states[state]=k
        events.append(dict(step=k,req=str(k),obs='ok',nonempty=True,phase='S',test='',error=0,op='edit',
                           subtype='insert' if not old else 'str_replace',files=[str(f)],change=(old,new),reset=False))
    old=[dict(x,change=None) if x['subtype']=='insert' else x for x in events]
    last=list(signals.monitor(old))[-1]
    current=last['revisit'] if last['trigram'] in ('same','unknown') else None
    return anchor,current,list(revise(old))[-1][0],list(revise(events))[-1][0]


def main():
    rows=Counter()
    for name,triples in streams():
        ref,*values=experiment(name,triples)
        for i,v in enumerate(values,1):
            rows[name,i,'n']+=1
            rows[name,i,'correct']+=int(v==ref)
            rows[name,i,'false']+=int(v is not None and ref is None)
            rows[name,i,'missed']+=int(v is None and ref is not None)
            rows[name,i,'wrong_anchor']+=int(v is not None and ref is not None and v!=ref)
    save('stress',[dict(scenario=s,version=i,**{k:rows[s,i,k] for k in
          ('n','correct','false','missed','wrong_anchor')}) for s,i in sorted({(s,i) for s,i,k in rows})])


if __name__=='__main__':
    main()
