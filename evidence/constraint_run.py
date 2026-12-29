"""Compare process and submission edits separately. No patch execution."""
from hashlib import sha256
import re
import json
from independence_scan import load,write,steps,changed,parse,path,AGENTS,gold
from corpus import predictions,CACHE,MODELS
from constraint_ast import pairs,checks,compare


def digest(x):
    return sha256(x.encode()).hexdigest()


def hunks(patch):
    for file in re.split('^diff --git ',patch,flags=re.M)[1:]:
        name=file.splitlines()[0].partition(' b/')[2]
        if not name.startswith('tests/') or not name.endswith('.py'):
            continue
        for j,h in enumerate(re.split('^@@ ',file,flags=re.M)[1:],1):
            yield name,j,[s[1:] for s in h.splitlines()[1:] if s.startswith('-')],[s[1:] for s in h.splitlines()[1:] if s.startswith('+')]


def process(a,raw):
    for k,c,o,args in steps(a,raw):
        f,x,y=parse(c,args)
        if x is None or 'has been edited' not in o or not f.endswith('.py'):
            continue
        match=re.search(r'(?:^|/)(tests/.*)',f)
        if match:
            yield match[1],k,*changed(x,y or '')


def identity(c):
    return (c.target,c.op,c.size,type(c.value),c.value)


def show(x):
    if type(x)==set:
        return 'set('+repr(sorted(x,key=repr))+')'
    return repr(x)


def examine(meta,edits,ref,units,results):
    count=0
    for name,k,x,y in edits:
        count+=1
        paired=pairs(x,y)
        key=dict(task=meta['task'],agent=meta['agent'],source=meta['source'],index=meta['index'],
                 file=name,step=k)
        units.append(dict(**key,removed=len(x),added=len(y),old_targets=len(checks(x)),
                          new_targets=len(checks(y)),paired=len(paired)))
        for a,b in paired:
            candidates=[d for f,c,d in ref if f==name and identity(a)==identity(c)]
            direction,found=compare(a,b)
            row=dict(**key,target=a.target,old=a.op,new=b.op,old_len=int(a.size),new_len=int(b.size),
                     before=show(a.value),after=show(b.value),direction=direction,
                     gain=show(found['gain']) if 'gain' in found else '',
                     loss=show(found['loss']) if 'loss' in found else '',reference='unknown')
            if len(candidates)==1:
                row['reference']=compare(candidates[0],b)[0]
            results.append(row)
    meta['units']=count


def main():
    tasks=sorted(r['task'] for r in load('probe_pool') if r['values']=='0')
    refs=gold()
    archive={m['id']:predictions(CACHE/m['id']/m['artifact']) for m in MODELS}
    manifest,units,results=[],[],[]
    for t in tasks:
        ref=[(f,c,d) for f,_,x,y in hunks(refs[t]['test_patch']) for c,d in pairs(x,y)]
        for a in AGENTS:
            p=path(a,t)
            blob=p.read_bytes() if p.is_file() else None
            meta=dict(task=t,agent=a,source='trace',index=0,sha=sha256(blob).hexdigest() if blob else '',units=0)
            manifest.append(meta)
            if blob:
                examine(meta,process(a,json.loads(blob)),ref,units,results)
        for a,patches in archive.items():
            for i,p in enumerate(patches.get(t) or [None]):
                meta=dict(task=t,agent=a,source='patch',index=i,sha=digest(p) if p is not None else '',units=0)
                manifest.append(meta)
                if p:
                    examine(meta,hunks(p),ref,units,results)
    write('constraint_manifest.csv',manifest)
    if units:
        write('constraint_units.csv',units)
    if results:
        write('constraint_results.csv',results)
    print(len(manifest),len(units),len(results))


if __name__=='__main__':
    main()
