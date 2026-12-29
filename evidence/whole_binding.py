"""Local def-use fingerprints. Unknown bindings never certify identical inputs."""
import ast
from context_ast import blocks,norm,names
from autosmt_sources import digest


def fingerprints(src):
    bindings={}
    def visit(body,env):
        for s in body:
            if isinstance(s,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
                visit(s.body,{})
            elif isinstance(s,ast.Assign) and len(s.targets)==1 and isinstance(s.targets[0],ast.Name):
                deps=sorted((k,env.get(k)) for k in names(s.value))
                env[s.targets[0].id]=digest(repr((norm(s.value),deps)).encode())
            elif isinstance(s,ast.Assert) or (isinstance(s,ast.Expr) and
                    isinstance(s.value,ast.Call) and norm(s.value.func).split('.')[-1].startswith('assert')):
                bindings[s.lineno]=dict(env)
            elif not isinstance(s,ast.Pass):
                env.clear()
    for tree,mode in blocks(src):
        visit(tree.body,{})
    return bindings


def compare(root,old,new,left,right):
    required=names(ast.parse(root,mode='eval'))
    def resolve(env,lines):
        return {tuple((k,env.get(j,{}).get(k)) for k in sorted(required)) for j in lines}
    a,b=resolve(old,left),resolve(new,right)
    if len(a)!=1 or len(b)!=1:
        return 'ambiguous'
    x,y=map(dict,(next(iter(a)),next(iter(b))))
    if any(x[k] and y[k] and x[k]!=y[k] for k in required):
        return 'changed'
    if not required or not all(x[k] and y[k] for k in required):
        return 'unknown'
    return 'same_local'
