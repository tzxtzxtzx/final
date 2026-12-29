"""Two conservative recognizers: immutable string aliases and pre-save observations."""
import ast
from context_ast import blocks,norm
from joint_core import Rule,candidates


def functions(src):
    for tree,mode in blocks(src):
        if mode!='full':
            continue
        for node in ast.walk(tree):
            if isinstance(node,ast.FunctionDef) and node.name.startswith('test'):
                yield node.name,node.body


def aliases(x,y):
    """Pair exact checks on str(expr) with a unique local alias of that expression."""
    def exact(src):
        rows={}
        for scope,body in functions(src):
            env={}
            checks=[]
            for s in body:
                if isinstance(s,ast.Assign) and len(s.targets)==1 and isinstance(s.targets[0],ast.Name):
                    env[norm(s.targets[0])]=s.value
                    continue
                if not (isinstance(s,ast.Expr) and isinstance(s.value,ast.Call)):
                    continue
                c=s.value
                if norm(c.func) not in ('self.assertIn','self.assertEqual') or len(c.args)!=2:
                    continue
                eq=norm(c.func)=='self.assertEqual'
                target,val=c.args if eq else c.args[::-1]
                value=env.get(norm(val),val)
                expr=env.get(norm(target),target)
                if not (isinstance(expr,ast.Call) and norm(expr.func)=='str' and len(expr.args)==1
                        and isinstance(value,ast.Constant) and isinstance(value.value,str)):
                    continue
                checks.append((norm(expr),norm(target),Rule((),'eq' if eq else 'has',value.value)))
            for expr,name,r in checks:
                if r.op=='eq':
                    key=scope,expr
                    rows[key]=None if key in rows else (name,[item for e,n,item in checks if e==expr])
        return rows
    left,right=exact(x),exact(y)
    for key in sorted(left.keys() & right.keys()):
        if not left[key] or not right[key]:
            continue
        a,old=left[key]
        b,new=right[key]
        if a!=b and len(old)==1 and len(new)>1 and old[0] in new:
            yield *key,'alias_retained',old,new,0,candidates(old,new),False


def initial(src):
    """Select None checks on an assigned object's attribute strictly before its first save."""
    index={}
    for scope,body in functions(src):
        bindings={}
        for s in body:
            if isinstance(s,ast.Assign) and len(s.targets)==1 and isinstance(s.targets[0],ast.Name):
                bindings[norm(s.targets[0])]=norm(s.value)
            if not isinstance(s,ast.Expr) or not isinstance(s.value,ast.Call):
                continue
            call=s.value
            if not isinstance(call.func,ast.Attribute) or call.func.attr!='save':
                continue
            name=norm(call.func.value)
            if name not in bindings:
                break
            for q in body[:body.index(s)]:
                if not isinstance(q,ast.Expr) or not isinstance(q.value,ast.Call):
                    continue
                c=q.value
                if not c.args or not isinstance(c.args[0],ast.Attribute) or norm(c.args[0].value)!=name:
                    continue
                if norm(c.func) in ('self.assertIsNone','self.assertIsNotNone'):
                    key=scope,norm(c.args[0]),bindings[name]
                    index[key]=None if key in index else norm(c.func)=='self.assertIsNone'
            break
    return index


def phases(x,y):
    a,b=initial(x),initial(y)
    for scope,target,init in sorted(a.keys()&b.keys()):
        key=scope,target,init
        if a[key] is not None and b[key] is not None and a[key]!=b[key]:
            # True = observed value is None. No claim about concrete class or post-save equality.
            yield scope,target,'pre_save_nullness',[Rule((),'eq',a[key])],[Rule((),'eq',b[key])],0,[True,False],False
