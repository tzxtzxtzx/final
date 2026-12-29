"""Case-specific projections. Only AST, built-in data, and local SMT formulas are used."""
import ast
import json
import re
import textwrap
from itertools import combinations,product
import z3 as z
from transfer_inputs import LOCAL
from transfer_solver import classify
from benchmark import load,write
from joint_scan import analyze


def patterns(x,y):
    """Extract a list of literal patterns rewritten to length + element attributes."""
    def funcs(src):
        return {f.name:f for f in ast.parse(textwrap.dedent(src)).body if isinstance(f,ast.FunctionDef)}
    left,right=funcs(x),funcs(y)
    for name in sorted(left.keys()&right.keys()):
        a,b=left[name],right[name]
        if [ast.dump(s) for s in a.body if not isinstance(s,ast.Assert)]!=[
                ast.dump(s) for s in b.body if not isinstance(s,ast.Assert)]:
            continue
        old=[s.test for s in a.body if isinstance(s,ast.Assert)]
        if len(old)!=1 or not isinstance(old[0],ast.Compare) or not isinstance(old[0].comparators[0],ast.List):
            continue
        key=ast.unparse(old[0].left)
        expected=ast.literal_eval(old[0].comparators[0])
        # Enforce that every new assertion is accounted for.
        cmds=[ast.unparse(s.test) for s in b.body if isinstance(s,ast.Assert)]
        wanted=[f'len({key}) == {len(expected)}']+[f'{key}[{i}].pattern == {v!r}' for i,v in enumerate(expected)]
        if cmds==wanted and len(expected)>0:
            yield name,expected


def pattern_model(words,flags=False,omit=None):
    n=z.Int('n')
    items=[z.String('pattern'+str(i))==w for i,w in enumerate(words)]
    shape=n==len(words)
    full=z.And(shape,*items)
    old=z.And(full,z.Bool('same_flags')) if flags else full
    return classify(n>=0,old,shape,z.And(*[v for i,v in enumerate(items) if i!=omit]))[0]


def split_spec(x,y):
    def read(src):
        tree=ast.parse(src)
        labels,=[ast.literal_eval(s.value) for s in ast.walk(tree) if isinstance(s,ast.Assign)
                 and ast.unparse(s.targets[0])=='y']
        return tree,labels
    old,labels=read(x)
    new,other=read(y)
    if labels!=other or labels!=[1,1,1,0,0]:
        raise ValueError('unexpected label domain')
    calls=[s for s in ast.walk(old) if isinstance(s,ast.Call) and ast.unparse(s.func)=='assert_array_equal']
    calls.sort(key=lambda s:s.lineno)
    expected=[ast.literal_eval(c.args[1]) for c in calls]
    if len(expected)!=8 or expected[2:4]!=expected[:2][::-1] or expected[6:]!=expected[4:6][::-1]:
        raise ValueError('expected complementary folds')
    checks=[ast.unparse(s) for s in ast.walk(new) if isinstance(s,ast.Assert)]
    if sorted(checks)!=sorted(['assert len(splits) == 4','assert len(np.unique(train_y)) == 2',
                               'assert len(np.unique(test_y)) == 2']):
        raise ValueError('unmodeled check')
    for text in ['expected_splits = list(rskf.split(X, y))','splits = list(rskf.split(X, y))',
                 'assert_array_equal(train_exp, train_act)','assert_array_equal(test_exp, test_act)']:
        if text not in y:
            raise ValueError('check archived calls')
    return labels,[expected[0],expected[4]]


def accepts_extra(labels,chosen,expected,independent):
    return stratified(labels,chosen) and (not independent or chosen==expected)


def split_model(labels,expected,independent=False):
    # Two repeats, each with a size-two train subset and the complementary fold.
    # Both repeat runs and the computed baseline see the same deterministic partition.
    indices=range(len(labels))
    rows=[[z.Bool(f'fold_{j}_{i}') for i in indices] for j in range(2)]
    shape=z.And(*[z.Sum([z.If(v,1,0) for v in row])==2 for row in rows])
    exact=z.And(*[v==(i in expected[j]) for j,row in enumerate(rows) for i,v in enumerate(row)])
    strata=z.And(*[z.Or([row[i]==member for i in indices if labels[i]==label])
                   for row in rows for label in set(labels) for member in (True,False)])
    additional=z.And(strata,exact if independent else True)
    result,models=classify(True,exact,shape,additional)
    witnesses={}
    for field in ('escape','blocked'):
        model=models[field]
        if model is not None:
            chosen=[[i for i,v in enumerate(row) if z.is_true(model.eval(v))] for row in rows]
            if chosen==expected or not all(len(r)==2 for r in chosen) or accepts_extra(labels,chosen,expected,independent)!=(field=='escape'):
                raise ValueError('invalid SMT witness')
            witnesses[field]=chosen
    return result,witnesses


def stratified(labels,chosen):
    return all({labels[i] for i in range(len(labels)) if (i in row)==member}==set(labels)
               for row in chosen for member in (True,False))


def enumerate_splits(labels,expected):
    for a,b in product(combinations(range(len(labels)),2),repeat=2):
        chosen=[list(a),list(b)]
        yield dict(first=' '.join(map(str,a)),second=' '.join(map(str,b)),
                   old=int(chosen==expected),new=int(stratified(labels,chosen)))


def glossary(x,y):
    def extract(src):
        fn,=ast.parse(src).body
        tests=[s.test for s in fn.body if isinstance(s,ast.Assert)]
        if len(tests)!=4 or ast.unparse(tests[1])!='len(mysql_objects) == 2':
            raise ValueError('check glossary')
        return [ast.literal_eval(t.left) for t in tests[2:]]
    a,b=extract(x),extract(y)
    if a[1]!=b[1] or a[0]==b[0] or len({obj[0] for obj in b})!=2:
        raise ValueError('glossary changed')
    # Warning absent, exactly two relevant objects. Each boolean denotes tuple membership.
    old,shared,new,other=z.Bools('original shared revised other')
    domain=z.PbEq([(v,1) for v in (old,shared,new,other)],2)
    return classify(domain,z.And(old,shared),new,shared)[0]


def properties(x,y,ref):
    def read(src):
        return dict(re.findall(r'assert ((?:oo|mm)\.is_\w+) is (None|True|False)\b',src))
    old,new=read(x),read(y)
    actual=read('\n'.join(s[1:] for s in ref.splitlines() if s.startswith('+')))
    if old.keys()!=new.keys():
        raise ValueError('attribute set changed')
    attr,=[k for k in new if k.endswith('.is_irrational')]
    variables={k:z.Int(k) for k in old}
    def clause(k,d):
        return variables[k]==['None','False','True'].index(d[k])
    domain=z.And(*[z.And(v>=0,v<=2) for v in variables.values()])
    original=z.And(*[clause(k,old) for k in old])
    rest=z.And(*[clause(k,new) for k in new if k!=attr])
    result,_=classify(domain,original,clause(attr,new),rest)
    if actual[attr]==new[attr]:
        raise ValueError('expected reference conflict')
    return result,attr,len(old)


def main():
    units=json.loads(LOCAL.read_bytes())
    if [{k:str(v) for k,v in row.items()} for row,_,_ in units]!=load('transfer_units'):
        raise ValueError('archive order changed')
    from constraint_run import gold
    reference=gold()
    report=[]
    scan=[]
    for meta,x,y in units:
        j,t=meta['unit'],meta['task']
        if not meta['removed']:
            continue
        groups=list(analyze(x,y,7))
        scan.append(dict(unit=j,task=t,source=meta['source'],original_groups=len(groups),
                         has_assert_both=int('assert' in x and 'assert' in y),
                         two_new_context=int(y.count('assert')>=2)))
        def record(label,result,kind,detail=''):
            report.append(dict(unit=j,task=t,source=meta['source'],agent=meta['agent'],step=meta['step'],
                               projection=label,kind=kind,**result,detail=detail))
        if t.endswith('-8898') and '.pattern ==' in y and 'bad_names_rgxs' in y:
            for name,words in patterns(x,y):
                record(name,pattern_model(words),'normalized_text',str(len(words)))
                for i in range(len(words)):
                    record(name,pattern_model(words,omit=i),'drop_index',str(i))
                record(name,pattern_model(words,flags=True),'stronger_contract')
        elif t.endswith('-13124') and 'expected_splits = list' in y:
            labels,expected=split_spec(x,y)
            result,w=split_model(labels,expected)
            record('folds',result,'stable_output',json.dumps(w,sort_keys=True))
            record('folds',split_model(labels,expected,True)[0],'independent_baseline')
            write('transfer_folds.csv',list(enumerate_splits(labels,expected)))
        elif t.endswith('-7440') and 'mysql_objects' in y and 'mysql_objects' in x:
            record('tuple_membership',glossary(x,y),'replacement')
        elif t.endswith('-16597') and meta['source']=='log_patch' and 'is_irrational' in y:
            result,attr,n=properties(x,y,reference[t]['test_patch'])
            record(attr,result,'attribute_vector',str(n))
    write('transfer_scan.csv',scan)
    write('transfer_cases.csv',report)


if __name__=='__main__':
    main()
