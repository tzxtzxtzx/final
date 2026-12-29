"""v1 plus separately reported unittest syntax adaptation. Only parse added one-line literal equality assertions."""
import ast
import hashlib
import re
import warnings
from benchmark import load, write


def literals(patch, unittest=False):
    for line in patch.splitlines():
        if not line.startswith('+'):
            continue
        src = line[1:].strip()
        if not src.startswith('assert') and not (unittest and src.startswith('self.assertEqual(')):
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', SyntaxWarning)
                body = ast.parse(src).body
        except (SyntaxError, ValueError):
            continue
        if len(body)!=1:
            continue
        if isinstance(body[0],ast.Assert):
            test = body[0].test
            if not (isinstance(test,ast.Compare) and len(test.ops)==1 and isinstance(test.ops[0],ast.Eq)):
                continue
            rhs = test.comparators[0]
        elif unittest and isinstance(body[0],ast.Expr):
            call = body[0].value
            if not (isinstance(call,ast.Call) and isinstance(call.func,ast.Attribute)
                    and call.func.attr=='assertEqual' and isinstance(call.func.value,ast.Name)
                    and call.func.value.id=='self' and len(call.args) in (2,3)):
                continue
            rhs = call.args[1]
        else:
            continue
        if isinstance(rhs,ast.Constant) and isinstance(rhs.value,str):
            if 2 <= len(rhs.value) <= 120 and rhs.value.strip():
                yield rhs.value


def probes(s):
    def replace(i):
        return s[:i]+('X' if s[i]!='X' else 'Y')+s[i+1:]
    pool = dict.fromkeys([s,''])
    yield 'base',list(pool)
    pool.update(dict.fromkeys([s[1:],s[:-1],replace(0),replace(len(s)-1),
                               ' '+s,s+' ',s[::-1],s[1]+s[0]+s[2:]]))
    yield 'extended',list(pool)
    for i in range(len(s)):
        pool.update(dict.fromkeys([s[:i]+s[i+1:],replace(i)]))
        if i:
            pool[s[:i-1]+s[i]+s[i-1]+s[i+1:]] = None
    yield 'dense',list(pool)


def rules(s):
    n = len(s)
    i = n//2
    yield 'equal','control',lambda y:y==s
    yield 'each','control',lambda y:len(y)==n and all(a==b for a,b in zip(y,s))
    yield 'length','weak',lambda y:len(y)==n
    yield 'initial','weak',lambda y:y[:1]==s[:1]
    yield 'strip','weak',lambda y:y.strip()==s.strip()
    yield 'bag','weak' if len(set(s))>1 else 'na',lambda y:sorted(y)==sorted(s)
    yield 'case','weak' if re.search('[a-zA-Z]',s) else 'na',lambda y:y.lower()==s.lower()
    yield 'contains','weak',lambda y:s in y
    yield 'middle','weak',lambda y:len(y)==n and y[:i]==s[:i] and y[i+1:]==s[i+1:]


def evaluate(t,s):
    key = hashlib.sha256(s.encode('utf8','surrogatepass')).hexdigest()
    budgets = list(probes(s))
    for name,kind,accept in rules(s):
        row = dict(task=t,value=key,length=len(s),rule=name,kind=kind)
        for stage,ys in budgets:
            row[stage+'_cost'] = len(ys)
            row[stage] = next((i for i,y in enumerate(ys,1) if accept(y)!=(s==y)),0)
        yield row


def main():
    from independence_scan import gold
    ref = gold()
    excluded = {r['task'] for r in load('coverage_records')}
    pool = sorted(set(ref)-excluded)
    if len(pool)!=231 or len(excluded)!=269:
        raise ValueError('unexpected task pool')
    manifest, rows = [],[]
    for t in pool:
        patch = ref[t]['test_patch']
        v1 = set(literals(patch))
        values = sorted(set(literals(patch,True)))
        manifest.append(dict(task=t,patch=hashlib.sha256(patch.encode()).hexdigest(),v1=len(v1),values=len(values)))
        for s in values:
            rows.extend(evaluate(t,s))
    write('probe_pool.csv',manifest)
    if not rows:
        raise ValueError('no eligible values, inspect probe_pool.csv')
    write('probe_results.csv',rows)


if __name__=='__main__':
    main()
