"""Exact finite-state search for conjunctions on a single list element (Python str).
State retains the longest suffix that is a prefix of a substring literal, its
seen mask, length if bounded, and prefix progress for the excluded old word.
"""
from collections import deque,Counter
from joint_core import Rule,accepts
from joint_grid import grid
from joint_scan import analyze
from context_inputs import LOCAL
from benchmark import write
import json


def search(old,new,alphabet=None,limit=None,budget=50000):
    if (len(old)!=1 or old[0].path or old[0].op!='eq' or type(old[0].value)!=list or
        len(old[0].value)!=1 or type(old[0].value[0])!=str or
        Rule((),'length',1) not in new):
        return 'unsupported',None,0
    word=old[0].value[0]
    letters=set(word)
    required=[]
    forbidden=[]
    size=None
    fixed=None
    for r in new:
        if r==Rule((),'length',1):
            continue
        if r.path!=(0,):
            return 'unsupported',None,0
        if r.op=='length' and type(r.value)==int:
            if size is not None and size!=r.value:
                return 'empty',None,0
            size=r.value
        elif r.op in ('eq','has','absent') and isinstance(r.value,str):
            letters.update(r.value)
            if r.op=='eq':
                if fixed is not None and r.value!=fixed:
                    return 'empty',None,0
                fixed=r.value
            else:
                (required if r.op=='has' else forbidden).append(r.value)
        else:
            return 'unsupported',None,0
    if alphabet is None:
        other=next((c for c in ' !#x0' if c not in letters),None)
        if other is None:
            other=next((chr(i) for i in range(32,0x110000) if chr(i) not in letters),None)
        if other is None:
            return 'unsupported',None,0
        letters.add(other)
    else:
        letters=set(alphabet)
        if any(len(c)!=1 for c in letters):
            return 'unsupported',None,0
    def allowed(v):
        return (limit is None or len(v)<=limit) and set(v)<=letters and accepts(new,[v])
    if fixed is not None:
        if not allowed(fixed):
            return 'empty',None,1
        return ('complete',None,1) if fixed==word else ('escape',fixed,1)
    if '' in forbidden:
        return 'empty',None,1
    required=list(dict.fromkeys(t for t in required if t))
    tokens=required+forbidden
    prefixes={''}|{t[:i] for t in tokens for i in range(1,len(t))}
    goal=(1<<len(required))-1
    cap=size if limit is None else limit if size is None else min(limit,size)
    start=('',0,0,0)
    queue=deque([(start,'')])
    seen={start}
    while queue:
        (suffix,mask,index,_),text=queue.popleft()
        if mask==goal and text!=word and allowed(text):
            return 'escape',text,len(seen)
        if cap is not None and len(text)>=cap:
            continue
        for c in sorted(letters):
            end=suffix+c
            if any(end.endswith(t) for t in forbidden):
                continue
            bits=mask
            for i,t in enumerate(required):
                if end.endswith(t):
                    bits|=1<<i
            while end not in prefixes:
                end=end[1:]
            idx=index+1 if 0<=index<len(word) and c==word[index] else -1
            state=(end,bits,idx,len(text)+1 if cap is not None else 0)
            if state not in seen:
                if len(seen)>=budget:
                    return 'unknown',None,len(seen)
                seen.add(state)
                queue.append((state,text+c))
    return ('complete' if allowed(word) else 'empty'),None,len(seen)


def replay():
    for row in grid():
        old=[Rule((),'eq',['ab'])]
        new=[Rule((),'length',1)]
        for part in filter(None,row['extras'].split('|')):
            op,v=part.split('=')
            new.append(Rule((0,),op,int(v) if op=='length' else v))
        bounded,w,n=search(old,new,'ab',3)
        full,example,m=search(old,new)
        yield dict(extras=row['extras'],bounded=bounded,shortest=w or '',states=n,
                   unrestricted=full,example=example or '',full_states=m)


def real():
    for j,(r,x,y) in enumerate(json.loads(LOCAL.read_bytes()),1):
        if not int(r['removed']):
            continue
        for spec in analyze(x,y,7):
            _,_,kind,old,new,_,_,dyn=spec
            if dyn or kind!='container':
                continue
            status,value,n=search(old,new)
            if status!='unsupported':
                yield dict(unit=j,task=r['task'],status=status,shortest=json.dumps(value),
                           length=len(value) if value is not None else '',states=n)


if __name__=='__main__':
    results=list(replay())
    print(Counter(r['bounded'] for r in results),Counter(r['unrestricted'] for r in results))
    write('joint_search.csv',results)
    write('joint_shortest.csv',list(real()))
