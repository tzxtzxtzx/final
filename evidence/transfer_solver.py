"""SMT obligations over projected outputs. All models are local, no subject code runs."""
import z3 as z
from benchmark import write,load


def solve(formula):
    solver=z.Solver()
    solver.set(timeout=3000,random_seed=0)
    solver.add(formula)
    status=solver.check()
    return str(status),solver.model() if status==z.sat else None


def classify(domain,old,anchor,rest):
    new=z.And(anchor,rest)
    checks={'feasible':new,'blocked':z.And(anchor,z.Not(old),z.Not(rest)),
            'escape':z.And(new,z.Not(old)),'reject':z.And(old,z.Not(new))}
    results,models={},{}
    for key,test in checks.items():
        results[key],models[key]=solve(z.And(domain,test))
    if results['feasible']=='unsat':
        state='empty'
    elif 'unknown' in results.values():
        state='unknown'
    elif results['escape']=='unsat':
        state='complete' if results['blocked']=='sat' else 'retained'
    elif results['reject']=='sat':
        state='changed'
    elif results['blocked']=='sat':
        state='partial'
    else:
        state='escape'
    return dict(status=state,**results),models


def controls():
    i,n=z.Ints('i n')
    b,c=z.Bools('b c')
    fields=z.Int('field_count')
    cases=[
        ('integer_bounds',True,i==4,i>=4,i<=4),
        ('integer_gap',True,i==4,i>=4,i<=5),
        ('bool_fields',True,z.And(b,c),b,c),
        ('bool_missing',True,z.And(b,c),b,True),
        ('list_shape',n>=0,z.And(n==1,i==4),n==1,z.And(i>=4,i<=4)),
        ('dict_key_missing',z.And(fields>=1,b),z.And(fields==1,b,i==4),b,i==4),
        ('dict_key_count',z.And(fields>=1,b),z.And(fields==1,b,i==4),b,z.And(i==4,fields==1)),
        ('conflict',True,i==4,i>4,i<4),
        ('swap',True,i==4,i==3,True)]
    for name,*args in cases:
        result,_=classify(*args)
        yield dict(case=name,**result)


def string_grid():
    s=z.String('s')
    ab=z.Union(z.Re('a'),z.Re('b'))
    finite=z.And(z.InRe(s,z.Star(ab)),z.Length(s)<=3)
    for row in load('joint_search'):
        rules=[]
        for part in filter(None,row['extras'].split('|')):
            k,v=part.split('=')
            rules.append({'has':lambda:z.Contains(s,v),'absent':lambda:z.Not(z.Contains(s,v)),
                          'length':lambda:z.Length(s)==int(v),'eq':lambda:s==v}[k]())
        out=dict(extras=row['extras'])
        for field,domain in [('bounded',finite),('unrestricted',True)]:
            group=z.And(domain,*rules)
            valid,_=solve(group)
            diff,_=solve(z.And(group,s!='ab'))
            status='unknown' if 'unknown' in (valid,diff) else (
                'empty' if valid=='unsat' else 'escape' if diff=='sat' else 'complete')
            out[field]=status
            out[field+'_agrees']=int(status==row[field])
        yield out


if __name__=='__main__':
    print(z.get_version_string())
    write('transfer_controls.csv',list(controls()))
    grid=list(string_grid())
    write('transfer_grid.csv',grid)
    for field in ('bounded','unrestricted'):
        print(field,sum(r[field+'_agrees'] for r in grid),sum(r[field]=='unknown' for r in grid))
