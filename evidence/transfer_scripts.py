"""Secondary stratum: changes outside project test directories. Never execute scripts."""
import json,ast,textwrap
from collections import defaultdict
from hashlib import sha256
import z3 as z
from independence_scan import load,write,sources,steps,parse,changed
from transfer_solver import classify


def docstrings(before,after):
    def expressions(src):
        tests=[n.test for n in ast.parse(textwrap.dedent(src)).body if isinstance(n,ast.Assert)]
        if len(tests)!=2:
            raise ValueError('check count')
        out=[]
        for test in tests:
            if ast.unparse(test.comparators[0])!='result' or not isinstance(test.ops[0],(ast.In,ast.NotIn)):
                raise ValueError('unexpected membership')
            p=z.Contains(z.String('output'),ast.literal_eval(test.left))
            out.append(z.Not(p) if isinstance(test.ops[0],ast.NotIn) else p)
        return out
    return classify(True,z.And(*expressions(before)),*expressions(after))


def script_model(t,k,x,y):
    if t.endswith('-8595') and k in (57,58):
        if k==57:
            for text in ('foo()', 'bar()'):
                if (f'"{text}" in result' not in x or f'"example.{text}" in result' not in y):
                    raise ValueError('substring implication changed')
        return 'output_text',docstrings(x,y)
    if t.endswith('-22456') and k==77:
        if 's.args == (text,)' not in x or 'len(s.args) == 1' not in y or 'str(s.args[0]) == text' not in y:
            raise ValueError('tuple projection')
        n=z.Int('length')
        good=z.String('render')==z.String('text')
        return 'rendered_tuple',classify(n>=0,z.And(n==1,good),n==1,good)
    if t.endswith('-24149') and k==50:
        if y.count('np.isfinite')!=2 or 'get_x() == 1' not in x or 'get_x() == 2' not in x:
            raise ValueError('bar projection')
        # Fix length 3 and first bar NaN. Model the other two by finite flags + real values.
        f,g=z.Bools('finite1 finite2')
        a,b=z.Reals('left1 left2')
        return 'bar_positions',classify(True,z.And(f,g,a==1,b==2),f,g)
    if t.endswith('-22719') and k==32:
        if 'isinstance(result, list)' not in x or 'len(result) == 0' not in y:
            raise ValueError('container projection')
        n=z.Int('length')
        return 'type_omitted',classify(n>=0,z.And(n==0,z.Bool('list_type')),n==0,True)
    if t.endswith('-24870') and k==29:
        if 'len(cs.levels) == 5' not in x or 'len(cs.levels) >= 3' not in y:
            raise ValueError('level projection')
        n=z.Int('levels')
        return 'level_count',classify(n>=0,n==5,n>=3,True)
    if t.endswith('-6599') and k==42:
        if 'timedelta64[s]' not in x or 'dtype.kind' not in y:
            raise ValueError('dtype projection')
        kind,seconds=z.Bools('timedelta seconds')
        return 'dtype_unit',classify(True,z.And(kind,seconds),kind,True)


def main():
    pool=defaultdict(dict)
    for r in load('independence_actions'):
        if r['tree']=='0' and r['status']=='confirmed':
            pool[r['task'],r['agent']][int(r['step'])]=r
    rows=[]
    screen=[]
    for t,a,p in sources():
        if (t,a) not in pool:
            continue
        for k,c,o,args in steps(a,json.loads(p.read_bytes())):
            if k not in pool[t,a]:
                continue
            r=pool[t,a].pop(k)
            f,x,y=parse(c,args)
            old,new=changed(x,y or '')
            if sha256(json.dumps([old,new]).encode()).hexdigest()!=r['delta']:
                raise ValueError('changed archive')
            paired=any('assert' in l for l in old) and any('assert' in l for l in new)
            screen.append(dict(task=t,agent=a,step=k,delta=r['delta'],assert_delta=int(paired)))
            if not paired:
                continue
            model=script_model(t,k,x,y)
            if model:
                name,(result,models)=model
                rows.append(dict(task=t,agent=a,step=k,projection=name,**result))
    if any(pool.values()):
        raise ValueError('missing script archive')
    write('transfer_script_pool.csv',screen)
    write('transfer_scripts.csv',rows)
    print(len(screen),sum(r['assert_delta'] for r in screen))


if __name__=='__main__':
    main()
