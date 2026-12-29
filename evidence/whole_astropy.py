"""Verify the archived chronology with arithmetic on literals only."""
import ast,json,re
from fractions import Fraction
from whole_inputs import parse,steps,write,load,digest
from whole_fetch import CACHE


def recompute(source):
    a,b=[ast.literal_eval(s) for s in re.findall(r'np\.array\((\[.*?\])\)',source)]
    if len(a)!=len(b) or any(len(x)!=len(y) for x,y in zip(a,b)):
        raise ValueError('shape mismatch')
    selected=[v for row,mask in zip(a,b) for v,keep in zip(row,mask) if keep]
    columns=[[row[i] for row,mask in zip(a,b) if mask[i]] for i in range(len(a[0]))]
    return selected,Fraction(sum(selected),len(selected)),[Fraction(sum(c),len(c)) for c in columns]


def main():
    t='astropy__astropy-12891'
    blob=(CACHE/(t+'.json')).read_bytes()
    sig=next(v['sha'] for v in load('whole_external') if v['task']==t)
    if sig!=digest(blob):
        raise ValueError(t)
    observed={k:(c,o,args) for k,c,o,args in steps('sweagent',json.loads(blob))}
    f,x,y=parse(observed[17][0],observed[17][2])
    g,a,b=parse(observed[18][0],observed[18][2])
    if (f!=g or x.count('np.isclose')!=2 or y.count('np.allclose')!=2 or
            a.replace('expected=2.75','expected=3.0')!=b or 'expected=2.75' not in a):
        raise ValueError('edited fragment mismatch')
    for code in (x,y):
        handler,=[n for n in ast.walk(ast.parse(code)) if isinstance(n,ast.ExceptHandler)]
        if not (ast.unparse(handler.type)=='Exception' and len(handler.body)==1 and
                ast.unparse(handler.body[0]).startswith('print(')):
            raise ValueError('unexpected catch')
    selected,mean,axis=recompute(a)
    if (selected,mean,axis)!=([1,3,5],3,[1,5,3]):
        raise ValueError('unexpected arithmetic')
    rows=[]
    for k,expected in [(16,'2.75'),(19,'3.0')]:
        c,o,_=observed[k]
        if (c.strip()!='python '+f or 'All tests completed!' not in o or 'Result: 3.0 kg' not in o
                or 'Result: [1. 5. 3.] kg' not in o or
                ('Error: AssertionError' in o)!=(k==16) or ('Error: ValueError' in o)!=(k==16)):
            raise ValueError('unexpected record')
        rows.append(dict(task=t,step=k,output_sha=digest(o.encode()),expected=expected,
                         selected='|'.join(map(str,selected)),mean=mean,axis='|'.join(map(str,axis)),
                         assertion_error=int('Error: AssertionError' in o),
                         value_error=int('Error: ValueError' in o),completed=1))
    write('whole_astropy.csv',rows)


if __name__=='__main__':
    main()
