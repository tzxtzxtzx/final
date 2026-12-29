"""Retain every v1 denominator. Publish metadata, not source fragments."""
import json
from collections import Counter
from context_inputs import LOCAL, patches
from constraint_run import load,write,digest,gold,identity
from context_ast import align
from constraint_ast import compare


def reference(t,ref):
    for f,i,x,y in patches(ref[t]['test_patch']):
        for a,b,dep,d in align(x,y)[2]:
            if a.check and b.check and dep=='unverified':
                yield f,a,b


def match(name,l,r,dep,refs):
    if not l.check or not r.check or dep!='unverified':
        return 'unknown'
    candidates=[]
    for f,a,b in refs:
        if f!=name or a.target!=l.target:
            continue
        if l.scope and a.scope and l.scope.split('.')[-1]!=a.scope.split('.')[-1]:
            continue
        if identity(a.check)==identity(l.check):
            candidates.append('aligned' if identity(b.check)==identity(r.check) else 'different')
        elif identity(b.check)==identity(l.check) and identity(a.check)==identity(r.check):
            candidates.append('reverse')
    return candidates[0] if len(candidates)==1 else 'unknown'


def main():
    ref=gold()
    units=[]
    results=[]
    records=json.loads(LOCAL.read_bytes())
    if [r for r,x,y in records]!=load('constraint_units'):
        raise ValueError('refresh context_inputs')
    bytask={t:list(reference(t,ref)) for t in {r['task'] for r,x,y in records}}
    for j,(r,x,y) in enumerate(records,1):
        a,b,m=align(x,y)
        unit=dict(unit=j,task=r['task'],source=r['source'],agent=r['agent'],step=r['step'],
                  removed=r['removed'],v1=r['paired'],old_targets=len(a),new_targets=len(b))
        if not int(r['removed']):
            m=[]
            reason='no_old_lines'
        elif m:
            reason='matched'
        elif not a:
            reason='no_old_target'
        elif not b:
            reason='no_new_target'
        elif not a.keys() & b.keys():
            reason='different_target'
        elif any(len(a[k])>1 or len(b[k])>1 for k in a.keys() & b.keys()):
            reason='repeated'
        else:
            reason='context_only'
        unit.update(reason=reason,pairs=len(m),comparable=sum(d!='structural' for l,h,s,d in m),
                    changes=sum(d in ('gain','loss','both') for l,h,s,d in m))
        units.append(unit)
        for l,h,s,d in m:
            results.append(dict(unit=j,task=r['task'],source=r['source'],agent=r['agent'],step=r['step'],
                  target=digest(l.target),old_line=l.line,new_line=h.line,
                  multiline=int(l.multiline or h.multiline),fragment=int('fragment' in (l.mode,h.mode)),
                  dependency=s,expected_binding=int(l.expected!=h.expected),
                  assertion_edit=int(l.text!=h.text),direction=d,
                  reference=match(r['file'],l,h,s,bytask[r['task']])))
    write('context_units.csv',units)
    write('context_pairs.csv',results)
    for source in ('trace','patch'):
        rows=[r for r in units if r['source']==source]
        data=[r for r in results if r['source']==source]
        print(source,Counter(r['reason'] for r in rows))
        print('units',*[sum(bool(r[k]) for r in rows) for k in ('pairs','comparable','changes')],
              'tasks',len({r['task'] for r in rows if r['pairs']}))
        print(len(data),Counter(r['direction'] for r in data),Counter(r['reference'] for r in data),
              Counter(r['dependency'] for r in data),sum(r['multiline'] for r in data))
    print([(r['unit'],r['reference']) for r in results if r['reference']!='unknown'])


if __name__=='__main__':
    main()
