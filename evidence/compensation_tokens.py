"""Post-hoc exact counting over realizable token profiles, conditional on common checks."""
from itertools import product
from autosmt_text import population,load,write,fragments,digest,groups,changes
from compensation import bounds


def profiles(left,right):
    a,b=set(left),set(right)
    common=a & b
    words=sorted({v for op,v in a|b})
    if len(words)>18:
        raise ValueError('profile budget exceeded')
    edges=[(i,j) for i,w in enumerate(words) for j,s in enumerate(words) if i!=j and s in w]
    def accepts(bits,terms):
        return all(bits[words.index(v)]==(op=='has') for op,v in terms)
    new=sorted(b-common)
    hist=[[0,0,0,0] for _ in new]
    for bits in product((False,True),repeat=len(words)):
        if '' in words and not bits[0] or any(bits[i] and not bits[j] for i,j in edges):
            continue
        if not accepts(bits,common):
            continue
        old=accepts(bits,a)
        full=accepts(bits,b)
        for i,anchor in enumerate(new):
            if accepts(bits,[anchor]):
                hist[i][2*old+full]+=1
    for i,(blocked,escape,reject,keep) in enumerate(hist):
        lo,hi=bounds(blocked,escape,4)
        yield dict(anchor=i,common=len(common),added=len(new),words=len(words),
                   blocked=blocked,escape=escape,reject=reject,keep=keep,
                   rate=bounds(blocked,escape,1)[0],low=lo,high=hi,
                   old_accept_loss=bounds(reject,keep,1)[0])


def main():
    pool=population()
    units=load('autosmt_units')
    rows=[]
    for row in load('autosmt_text'):
        u=units[int(row['unit'])-1]
        if any(u[k]=='0' or u[k]!=u[k+'_ir'] for k in ('old','new')):
            continue
        _,_,x,y=next(v for v in fragments(pool[u['task']])
                     if digest(v[0].encode())==u['file'] and str(v[1])==u['hunk'])
        a,b=[groups(s,d)[0] for s,d in zip((x,y),changes(x,y))]
        key=next(k for k in a if digest(repr(k).encode())==row['group'])
        if max(len(a[key]),len(b[key]))<2:
            continue
        for part in profiles(*[[(op,v) for (_,op,v,_),_,_ in side[key]] for side in (a,b)]):
            if bool(part['escape'])!=(row['escape']=='sat'):
                raise ValueError('count and solver disagree')
            rows.append(dict(task=u['task'],unit=u['unit'],group=row['group'],status=row['status'],**part))
    write('compensation_tokens.csv',rows)


if __name__=='__main__':
    main()
