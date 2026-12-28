"""Build inert input files from cached archives. Never import project code on host."""
from pathlib import Path
import hashlib,ast,csv,json,re,tarfile
from mutator import apply_diff,digest,generate

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent/'data/astlab'


def block(diff,name):
    tag=f'a/{name} b/{name}\n'
    piece,=[s for s in diff.split('diff --git ')[1:] if s.startswith(tag)]
    return 'diff --git '+piece


def tests(text):
    return {c.name+'.'+m.name:digest(ast.dump(m))
            for c in ast.parse(text).body if isinstance(c,ast.ClassDef)
            for m in c.body if isinstance(m,ast.FunctionDef) and m.name.startswith('test_')}


def select(versions,task):
    maps={v:tests(t) for v,t in versions.items()}
    common=set.intersection(*(set(m) for m in maps.values()))
    same={k for k in common if len({m[k] for m in maps.values()})==1}
    rank=lambda k:digest('2026/'+task+'/'+k)
    stable=sorted(same,key=rank)[:8]
    names={v:sorted((set(m)-same)|set(stable)) for v,m in maps.items()}
    if len(names['B'])>len(names['A']):
        names['D']=sorted(sorted(names['B'],key=rank)[:len(names['A'])])
    return names


def build(row):
    case=row['task'].split('-')[-1]
    d=ROOT/case
    src,test=row['source'],row['test']
    with tarfile.open(d/'base.tar.gz') as tar:
        prefix='django-'+row['commit']+'/'
        def read(name):
            return tar.extractfile(prefix+name).read().decode()
        base,up=read(src),read(test)
    def change(mode,name,s):
        chunk=block((d/(mode+'.diff')).read_text(encoding='utf8'),name)
        result=apply_diff(s,chunk)
        if mode=='agent':
            before,after=re.search(r'index (\w+)\.\.(\w+)',chunk).groups()
            for code,expected in [(s,before),(result[0],after)]:
                raw=code.encode()
                assert hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest().startswith(expected),(case,name)
        return result
    ref,lines=change('ref',src,base)
    sources={'base':base,'ref':ref,'agent':change('agent',src,base)[0]}
    variants={'A':up,'B':change('agent',test,up)[0],'G':change('official',test,up)[0]}
    names=select(variants,case)
    assert all(names.values())
    candidates=generate(ref,lines,case)
    for r,code in candidates:
        if r['selected']:
            sources['m'+str(r['selected'])]=code
    for k,s in {**variants,**sources}.items():
        (d/(k+'.txt')).write_bytes(s.encode())
    plan=dict(case=case,src=src,test=test,names=names,
              hashes={k:digest(s) for k,s in {**variants,**sources}.items()},
              candidates=[r for r,_ in candidates])
    (d/'plan.json').write_text(json.dumps(plan),encoding='utf8')
    print(case,len(candidates),{v:len(q) for v,q in names.items()},flush=True)


if __name__=='__main__':
    import sys
    for row in csv.DictReader((HERE/'ast_sample.csv').open(encoding='utf8')):
        if row['selected']=='1' and (not sys.argv[1:] or row['task'][-5:] in sys.argv[1:]):
            build(row)
