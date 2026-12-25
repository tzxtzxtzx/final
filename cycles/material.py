"""Inputs shared by replay and follow-up experiments. Never run trajectory code."""
from archive import (BASE,CACHE,DATA,HERE,IDS,MODELS,OH,ROOT,artifacts,digest,fetch,read,save,
                     signals,trace)
from corpus import file_index,gold,panel,role
from validate import predictions
from structural import sections
import json
import re

N=200
NS=40


def cohort():
    for i,t in enumerate(IDS[:N]):
        for a in OH:
            yield a,t
        if i<NS:
            yield 'sweagent',t


def batch(a):
    return CACHE/a/next(m['artifact'] for m in MODELS if m['id']==a)


def patches():
    ps={a:predictions(batch(a)) for a in OH[1:]}
    out={}
    for a,t in cohort():
        if a=='sweagent':
            continue
        if a=='openhands':
            p=next(artifacts(a,t))[0]
            text=p.read_text(encoding='utf8') if p.exists() else ''
        else:
            group=ps[a].get(t,[])
            text=group[0] if len(group)==1 else ''
        out[a,t]=(text or '').lstrip()
    return out


def bases(patches):
    ref=gold()
    reused={(t,f):CACHE/k for t,f,k,_ in file_index(ref,panel())}
    out={}
    for (_,t),patch in patches.items():
        repo,sha=ref[t]['repo'],ref[t]['base_commit']
        assert re.fullmatch(r'[\w.-]+/[\w.-]+',repo) and re.fullmatch('[0-9a-f]{40}',sha)
        try:
            parts=sections(patch)
        except IndexError:
            continue
        for f,lines in parts.items():
            if not re.fullmatch(r'[\w./-]+\.py',f) or '..' in f or role(t,f)!='source':
                continue
            if '--- /dev/null' in lines:
                continue
            p=reused.get((t,f),BASE/'source'/t/(digest(f.encode())+'.txt'))
            out[t,f]=(p,f'https://raw.githubusercontent.com/{repo}/{sha}/{f}')
    return out


def labels(a):
    return (DATA/'oracle' if a in ('sweagent','openhands') else CACHE)/a/'results.json'


def inputs(files,init=False):
    paths={labels(a) for a in (*OH,'sweagent')}
    paths.update(batch(a) for a in OH[1:])
    paths.update(CACHE/f'gold/{i}.json' for i in range(0,500,50))
    for a,t in cohort():
        paths.add(trace(a,t)[0])
        if a=='openhands':
            paths.update(p for p,_ in artifacts(a,t))
    paths.update(p for p,u in files.values())
    rows=[]
    for p in sorted(paths,key=lambda p:p.relative_to(DATA).as_posix()):
        body=p.read_bytes() if p.exists() else None
        rows.append(dict(key=p.relative_to(DATA).as_posix(),size=len(body) if body is not None else '',
                         sha256=digest(body) if body is not None else ''))
    if any(not row['sha256'] for row in rows):
        raise FileNotFoundError('Missing local inputs. See cycles/README.md')
    if init and not (HERE/'inputs.csv').exists():
        save('inputs',rows)
    if read(HERE/'inputs.csv')!=[{k:str(v) for k,v in r.items()} for r in rows]:
        raise ValueError('Input drift')


if __name__=='__main__':
    ps=patches()
    files=bases(ps)
    fetch([v for v in files.values() if v[0].is_relative_to(BASE)])
    print(len(files),'source files, missing',sum(not p.is_file() for p,u in files.values()))
