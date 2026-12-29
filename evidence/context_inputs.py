"""Reconstruct original test fragments for exactly the published v1 units."""
import json
import re
from hashlib import sha256
from constraint_run import load, MODELS, CACHE, predictions, steps, path, parse, digest
from independence_scan import DATA

LOCAL=DATA/'context_inputs.json'


def patches(text):
    for part in re.split('^diff --git ',text,flags=re.M)[1:]:
        f=part.splitlines()[0].partition(' b/')[2]
        if not f.startswith('tests/') or not f.endswith('.py'):
            continue
        for i,h in enumerate(re.split('^@@ ',part,flags=re.M)[1:],1):
            lines=h.splitlines()[1:]
            yield f,i,*('\n'.join(l[1:] for l in lines if l.startswith((' ',sign))) for sign in '-+')


def traces(a,raw):
    for k,c,o,args in steps(a,raw):
        f,x,y=parse(c,args)
        m=re.search(r'(?:^|/)(tests/.*\.py)$',f)
        if m and x is not None and 'has been edited' in o:
            yield m[1],k,x,y or ''


def main():
    store={m['id']:predictions(CACHE/m['id']/m['artifact']) for m in MODELS}
    units=iter(load('constraint_units'))
    result=[]
    for row in load('constraint_manifest'):
        if row['units']=='0':
            continue
        t,a=row['task'],row['agent']
        if row['source']=='trace':
            data=path(a,t).read_bytes()
            check=sha256(data).hexdigest()
            fragments=traces(a,json.loads(data))
        else:
            p=store[a][t][int(row['index'])]
            check=digest(p)
            fragments=patches(p)
        if check!=row['sha']:
            raise ValueError('source changed')
        for f,k,x,y in fragments:
            unit=next(units)
            if (f,str(k))!=(unit['file'],unit['step']) or any(unit[v]!=row[v] for v in ('task','agent','source','index')):
                raise ValueError('unit mismatch')
            result.append([unit,x,y])
    if next(units,None) is not None:
        raise ValueError('incomplete archive')
    LOCAL.write_text(json.dumps(result),encoding='utf8')


if __name__=='__main__':
    main()
