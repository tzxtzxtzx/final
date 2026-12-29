"""Group checks over the same local value and synthesize witnesses; no archived code runs."""
import ast
import json
from itertools import product
from collections import Counter
from context_ast import align,blocks,norm
from context_inputs import LOCAL
from constraint_run import digest,load,write
from joint_scope import aliases,phases
from joint_core import Rule,accepts,examine,candidates,controls


def suffix(target,base):
    path=[]
    node=ast.parse(target,mode='eval').body
    while norm(node)!=base:
        if not isinstance(node,ast.Subscript) or not isinstance(node.slice,ast.Constant):
            return None
        path.append(node.slice.value)
        node=node.value
    return tuple(reversed(path))


def token(node,param):
    if isinstance(node,ast.Constant) and type(node.value)==str:
        return node.value,False
    if isinstance(node,ast.Call) and norm(node.func)=='str' and len(node.args)==1 and not node.keywords:
        if isinstance(node.args[0],ast.Attribute) and node.args[0].attr in ('id','pk'):
            return str(param),True
    raise ValueError('unknown token')


def rule(e,path,param):
    c=e.check
    if c and c.size and c.op=='eq':
        return Rule(path,'length',c.value),False
    if c and not c.size and c.op in ('eq','contains','excludes','is'):
        return Rule(path,{'contains':'has','excludes':'absent'}.get(c.op,c.op),c.value),False
    stmt=ast.parse(e.text).body[0]
    if isinstance(stmt,ast.Expr) and isinstance(stmt.value,ast.Call):
        call=stmt.value
        if len(call.args)==2 and not call.keywords:
            name=norm(call.func)
            if name=='self.assertIn':
                val,dyn=token(call.args[0],param)
                return Rule(path,'has',val),dyn
            if name in ('self.assertContains','self.assertNotContains'):
                val,dyn=token(call.args[1],param)
                return Rule(path,'has' if name=='self.assertContains' else 'absent',val),dyn
    raise ValueError('unsupported')


def collect(side,scope,base):
    return [(e,p) for (s,t),es in side.items() if s==scope
            and (p:=suffix(t,base)) is not None for e in es]


def groups(a,b,param):
    for scope,base in sorted(a):
        left,right=collect(a,scope,base),collect(b,scope,base)
        entries=left+right
        if any(e.mode=="fragment" for e,p in entries) and any(len(side)>1 and len({e.target for e,p in side})==1 for side in (left,right)):
            continue
        if not right or max(len(left),len(right))<2 or not any(e.touched for e,p in entries):
            continue
        # Do not conjoin observations from different assignments, branches or mutation epochs.
        if any(any((e.dep,e.fixtures)!=(side[0][0].dep,side[0][0].fixtures)
                   for e,p in side) for side in (left,right)):
            continue
        if (left[0][0].dep,left[0][0].fixtures)!=(right[0][0].dep,right[0][0].fixtures):
            continue
        try:
            rules=[rule(e,p,param) for e,p in entries]
        except ValueError:
            continue
        old=[r for r,dyn in rules[:len(left)]]
        new=[r for r,dyn in rules[len(left):]]
        if old==new:
            continue
        dynamic=any(dyn for _,dyn in rules)
        if any(not r.path and r.op=='eq' for r in old):
            anchor=next((i for i,r in enumerate(new) if r.op=='length'),0)
            yield scope,base,'container',old,new,anchor,candidates(old,new),dynamic
        elif all(not r.path and r.op in ('has','absent') and isinstance(r.value,str) for r in old+new):
            words=sorted({r.value for r in old+new})
            if len(words)<=8:
                tests=[' '.join(w for w,include in zip(words,bits) if include)
                       for bits in product((False,True),repeat=len(words))]
                yield scope,base,'text',old,new,0,tests,dynamic


def exception_groups(x,y,param):
    def extract(src):
        found={}
        def visit(body,scope):
            env={}
            for i,s in enumerate(body):
                if isinstance(s,(ast.ClassDef,ast.FunctionDef)):
                    visit(s.body,scope+'.'+s.name)
                if isinstance(s,ast.Assign) and len(s.targets)==1:
                    env[norm(s.targets[0])]=s.value
                if not isinstance(s,ast.With) or len(s.items)!=1 or len(s.body)!=1:
                    continue
                call=s.items[0].context_expr
                if not isinstance(call,ast.Call) or not call.args or not isinstance(s.body[0],ast.Expr):
                    continue
                method=norm(call.func)
                exc=norm(call.args[0])
                key=scope,norm(s.body[0].value)
                rs=[Rule(('class',),'eq',exc)]
                dyn=False
                if method=='self.assertRaisesMessage' and len(call.args)==2:
                    literal=env.get(norm(call.args[1]),call.args[1])
                    if not isinstance(literal,ast.Constant) or type(literal.value)!=str:
                        continue
                    rs.append(Rule(('message',),'has',literal.value))
                elif method=='self.assertRaises' and s.items[0].optional_vars:
                    variable=norm(s.items[0].optional_vars)
                    for later in body[i+1:]:
                        if not any(isinstance(n,ast.Name) and n.id==variable for n in ast.walk(later)):
                            continue
                        c=later.value if isinstance(later,ast.Expr) else None
                        if not (isinstance(c,ast.Call) and norm(c.func)=='self.assertIn'
                                and len(c.args)==2 and norm(c.args[1])==f'str({variable}.exception)'):
                            rs=[]
                            break
                        try:
                            val,d=token(c.args[0],param)
                        except ValueError:
                            rs=[]
                            break
                        dyn|=d
                        rs.append(Rule(('message',),'has',val))
                if len(rs)>1:
                    found[key]=None if key in found else (rs,dyn,method)
        # Reassemble an orphan leading hunk and a stripped first line. Never
        # join observations across a method boundary.
        lines=src.splitlines()
        end=next((i for i,l in enumerate(lines) if l.lstrip().startswith(('def ','class ','@'))),len(lines))
        head=lines[:end]
        if head and head[0].strip() and not head[0][0].isspace():
            indent=min((len(l)-len(l.lstrip()) for l in head[1:] if l.strip()),default=0)
            head[0]=' '*indent+head[0]
        for text in ('\n'.join(head),'\n'.join(lines[end:])):
            for tree,mode in blocks(text):
                visit(tree.body,'')
        return found
    a,b=extract(x),extract(y)
    for key in sorted(a.keys()&b.keys()):
        if not a[key] or not b[key]:
            continue
        old,d,_=a[key]
        new,e,method=b[key]
        if old==new or old[0]!=new[0]:
            continue
        tests=[{'class':new[0].value,'message':m} for m in
               ('',' '.join(r.value for r in new[1:]),old[1].value)]
        yield *key,('exception_text' if method=='self.assertRaises' else 'exception_replacement'),old,new,0,tests,d or e


def analyze(x,y,param):
    a,b,_=align(x,y)
    yield from groups(a,b,param)
    yield from exception_groups(x,y,param)
    yield from aliases(x,y)
    yield from phases(x,y)


def record(unit,meta,spec,param):
    scope,base,kind,old,new,i,tests,dyn=spec
    state,proof,w=examine(old,new,tests,i)
    if kind in ('text','exception_replacement','pre_save_nullness') and 'escape' in w:
        state='group_difference'
    if kind=='alias_retained':
        state='retained'
    row=dict(unit=unit,task=meta['task'],source=meta['source'],target=digest(scope+'|'+base),
             kind=kind,parameter=param if dyn else '',old=len(old),new=len(new),status=state,proof=proof)
    for name in ('blocked','escape','rejected'):
        row[name]=json.dumps(w[name],ensure_ascii=False,sort_keys=True) if name in w else ''
    row['extra_field']=''
    if 'escape' in w and isinstance(w['escape'],dict) and kind=='container':
        extra={**w['escape'],'__extra__':['other']}
        if accepts(new,extra) and not accepts(old,extra):
            row['extra_field']=json.dumps(extra,sort_keys=True)
    return row


def ablate(unit,meta,spec,param):
    scope,base,kind,old,new,anchor,tests,dyn=spec
    if kind not in ('container','exception_text','alias_retained'):
        return
    for i,r in enumerate(new):
        reduced=new[:i]+new[i+1:]
        trials=list(candidates(old,new))+list(candidates(old,reduced))
        if kind=='exception_text':
            trials=[{'class':name,'message':msg} for name in (new[0].value,'Other')
                    for msg in ('',new[1].value)]
        if kind=='container':
            for t in list(trials):
                if isinstance(t,list) and t:
                    trials.append(t+t)
                elif isinstance(t,dict):
                    for k,v in t.items():
                        if isinstance(v,list) and v:
                            trials.append({**t,k:v+v})
        row=dict(unit=unit,source=meta['source'],target=digest(scope+'|'+base),
                 parameter=param if dyn else '',rule=i+1,op=r.op,witness='')
        for t in trials:
            if not accepts(old,t) and accepts(reduced,t) and not accepts(new,t):
                row['witness']=json.dumps(t,ensure_ascii=False,sort_keys=True)
                break
        yield row


def main():
    data=json.loads(LOCAL.read_bytes())
    if [r for r,x,y in data]!=load('constraint_units'):
        raise ValueError('changed input')
    rows=[]
    drops=[]
    for j,(r,x,y) in enumerate(data,1):
        if not int(r['removed']):
            continue
        for p in (7,42):
            for spec in analyze(x,y,p):
                if p==7 or spec[-1]:
                    rows.append(record(j,r,spec,p))
                    drops.extend(ablate(j,r,spec,p))
    print(Counter(r['status'] for r in rows))
    write('joint_results.csv',rows)
    write('joint_remove.csv',drops)
    write('joint_controls.csv',list(controls()))


if __name__=='__main__':
    main()
