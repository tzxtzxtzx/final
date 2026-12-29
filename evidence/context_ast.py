"""Fragment-local AST analysis. No execution, attribute lookup or import of observed code."""
import ast
from collections import defaultdict
from dataclasses import dataclass
import difflib
import textwrap
from constraint_ast import Check, parse, ERRORS, compare


def norm(n):
    return ast.unparse(n)


def names(n):
    return {i.id for i in ast.walk(n) if isinstance(i,ast.Name) and isinstance(i.ctx,ast.Load)}


def changes(x,y):
    out=[set(),set()]
    for op,i,j,k,l in difflib.SequenceMatcher(None,x.splitlines(),y.splitlines(),autojunk=False).get_opcodes():
        if op!='equal':
            out[0].update(range(i+1,j+1))
            out[1].update(range(k+1,l+1))
    return out


def blocks(src):
    # Prefer a complete parse. Recover complete functions from cut-off hunk edges.
    lines=src.splitlines()
    def attempt(lo,hi):
        try:
            return ast.increment_lineno(ast.parse(textwrap.dedent('\n'.join(lines[lo:hi]))),lo)
        except (ValueError,SyntaxError,RecursionError):
            return None
    tree=attempt(0,len(lines))
    if tree is not None:
        return [(tree,'full')]
    # Preserve bindings in a leading, partially indented hunk before the next method.
    result=[]
    i=0
    for j,line in enumerate(lines):
        if line.lstrip().startswith(('def ','class ','async def ')):
            if j and lines[0].strip()=='' and any(l.strip() for l in lines[:j]):
                head=attempt(0,j)
                if head:
                    result.append((head,'fragment'))
                    i=j
            break
    while i<len(lines):
        start=lines[i].lstrip()
        if start.startswith(('def ','async def ','class ','assert ','self.assert','with self.assert')):
            end=i+1
            indent=len(lines[i])-len(start)
            while end<len(lines) and (not lines[end].strip() or len(lines[end])-len(lines[end].lstrip())>indent
                                      or lines[end].strip().startswith((')',']','}'))):
                if end>i and lines[end].strip().startswith(('self.assert','assert ')) and not start.startswith(('def ','class ','with ','async def ')):
                    break
                end+=1
            tree=attempt(i,end)
            if tree and tree.body:
                result.append((tree,'fragment'))
                i=end
                continue
        i+=1
    return result


def fold(node,env):
    """Only allow literal containers and bounded integer arithmetic."""
    if isinstance(node,ast.Name) and node.id in env:
        return env[node.id]
    if isinstance(node,ast.BinOp) and isinstance(node.op,(ast.Add,ast.Sub)):
        a,b=fold(node.left,env),fold(node.right,env)
        if type(a)==type(b)==int:
            return a+b if isinstance(node.op,ast.Add) else a-b
        raise ValueError
    if isinstance(node,(ast.List,ast.Tuple,ast.Set)):
        return {ast.List:list,ast.Tuple:tuple,ast.Set:set}[type(node)](fold(v,env) for v in node.elts)
    if isinstance(node,ast.Dict):
        return {fold(k,env):fold(v,env) for k,v in zip(node.keys,node.values)}
    if isinstance(node,(ast.Constant,ast.UnaryOp)):
        return ast.literal_eval(node)
    raise ValueError


def project(stmt,env):
    src=norm(stmt)
    if isinstance(stmt,ast.With):
        if len(stmt.items)!=1 or len(stmt.body)!=1:
            return
        call=stmt.items[0].context_expr
        if not isinstance(call,ast.Call) or not call.args:
            return
        method=norm(call.func)
        if method not in ('self.assertRaises','self.assertRaisesMessage','self.assertRaisesRegex'):
            return
        expr=stmt.body[0]
        if not isinstance(expr,ast.Expr) or not isinstance(expr.value,ast.Call):
            return
        target=expr.value
        exc=norm(call.args[0])
        check=Check(norm(target),'raises',exc) if method=='self.assertRaises' and exc in ERRORS else None
        return target,check,method
    if isinstance(stmt,ast.Assert):
        test=stmt.test
        target=test.left if isinstance(test,ast.Compare) else test
        if isinstance(test,ast.Compare) and len(test.ops)==1 and isinstance(test.ops[0],(ast.In,ast.NotIn)):
            target=test.comparators[0]
        if isinstance(test,ast.UnaryOp) and isinstance(test.op,ast.Not):
            target=test.operand
        method='assert'
        rhs=test.comparators[0] if isinstance(test,ast.Compare) and len(test.ops)==1 and isinstance(test.ops[0],ast.Eq) else None
    elif isinstance(stmt,ast.Expr) and isinstance(stmt.value,ast.Call):
        call=stmt.value
        method=norm(call.func)
        if not method.startswith('self.assert') or not call.args:
            return
        target=call.args[0]
        if method in ('self.assertIn','self.assertNotIn') and len(call.args)>1:
            target=call.args[1]
        rhs=call.args[1] if method=='self.assertEqual' and len(call.args)==2 and not call.keywords else None
    else:
        return
    check=parse(src)
    if not check and rhs is not None and isinstance(target,(ast.Name,ast.Attribute,ast.Subscript,ast.Call)):
        try:
            val=fold(rhs,env)
            check=Check(norm(target),'eq',val)
        except (ValueError,TypeError,RecursionError):
            pass
    if isinstance(target,ast.Call) and norm(target.func)=='len' and len(target.args)==1 and not target.keywords:
        target=target.args[0]
        if check:
            check.target=norm(target)
            check.size=True
    return target,check,method


@dataclass
class Entry:
    scope:str
    target:str
    check:object
    text:str
    dep:tuple
    fixtures:tuple
    touched:bool
    mode:str
    expected:tuple
    line:int
    multiline:bool


def scan(src,modified):
    entries=[]
    def visit(body,scope,mode,env,deps,fixtures,guards):
        for stmt in body:
            if isinstance(stmt,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
                visit(stmt.body,scope+'.'+stmt.name,mode,{},{},[],())
                continue
            def inputs(expr):
                return tuple(sorted((key,deps[key]) for key in names(expr) if key in deps))
            if isinstance(stmt,ast.Assign) and len(stmt.targets)==1 and isinstance(stmt.targets[0],ast.Name):
                key=stmt.targets[0].id
                deps[key]=(norm(stmt.value),inputs(stmt.value))
                try:
                    env[key]=fold(stmt.value,env)
                except (ValueError,TypeError,RecursionError):
                    env.pop(key,None)
            info=project(stmt,env)
            if info:
                target,c,method=info
                key=c.target if c else norm(target)
                expected=tuple(sorted((n,deps[n]) for n in names(stmt)-names(target) if n in deps))
                entries.append(Entry(scope,key,c,norm(stmt),inputs(target),tuple(fixtures)+guards,
                                     bool(modified.intersection(range(stmt.lineno,stmt.end_lineno+1))),
                                     mode,expected,stmt.lineno,stmt.end_lineno>stmt.lineno))
            elif isinstance(stmt,(ast.Expr,ast.Assign)) and isinstance(stmt.value,ast.Call):
                call=stmt.value
                if isinstance(call.func,ast.Attribute) and call.func.attr in (
                        'create','bulk_create','save','delete','update','add','set','append','extend','clear'):
                    fixtures.append((norm(call),inputs(call)))
            if isinstance(stmt,(ast.For,ast.If,ast.With,ast.Try,ast.While)):
                for branch in ('body','orelse','finalbody'):
                    guard=norm(stmt).splitlines()[0]+branch
                    visit(getattr(stmt,branch,[]),scope+('/'+guard if isinstance(stmt,ast.With) else ''),mode,env.copy(),deps.copy(),fixtures.copy(),guards+(guard,))
                env.clear()
                deps.clear()
            if isinstance(stmt,(ast.AugAssign,ast.Delete,ast.AnnAssign)):
                env.clear()
                deps.clear()
    for tree,mode in blocks(src):
        visit(tree.body,'',mode,{},{},[],())
    return entries


def align(x,y):
    sides=[]
    for src,modified in zip((x,y),changes(x,y)):
        d=defaultdict(list)
        for e in scan(src,modified):
            d[e.scope,e.target].append(e)
        sides.append(d)
    a,b=sides
    matched=[]
    def groups(left,right):
        # Distinguish repeated targets only by a balanced, unique assertion method.
        def method(e):
            return e.text.partition('(')[0] if e.text.startswith('self.assert') else 'other'
        if len(left)==len(right)>1:
            kinds=[method(e) for e in left]
            if ('other' not in kinds and len(set(kinds))==len(kinds)
                    and sorted(kinds)==sorted(method(e) for e in right)):
                for e in left:
                    yield [e],[r for r in right if method(r)==method(e)]
                return
        yield left,right
    for left,right in (g for k in sorted(a.keys() & b.keys()) for g in groups(a[k],b[k])):
        if len(left)!=1 or len(right)!=1:
            if len(left)!=len(right):
                continue
            # Exclude unchanged, untouched repetitions only when both sides agree.
            keep=lambda e: (e.text,e.dep,e.fixtures,e.expected)
            if [keep(e) for e in left if not e.touched]!=[keep(e) for e in right if not e.touched]:
                continue
            left,right=[e for e in left if e.touched],[e for e in right if e.touched]
            if len(left)!=1 or len(right)!=1:
                continue
        l,r=left[0],right[0]
        dep=l.dep!=r.dep
        fixture=l.fixtures!=r.fixtures
        if not (l.touched or r.touched or dep or fixture or l.check!=r.check or l.expected!=r.expected):
            continue
        status='binding+setup' if dep and fixture else 'binding' if dep else 'setup' if fixture else 'unverified'
        direction=compare(l.check,r.check)[0] if l.check and r.check else 'structural'
        matched.append((l,r,status,direction))
    return a,b,matched
