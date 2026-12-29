"""Single-statement static projections. Never invoke repository code."""
import ast
import operator
from dataclasses import dataclass
from collections import defaultdict

OPS = {'eq':operator.eq,'ne':operator.ne,'ge':operator.ge,'gt':operator.gt,
       'le':operator.le,'lt':operator.lt,'is':operator.is_,'isnot':operator.is_not}
METHODS = {'Equal':'eq','NotEqual':'ne','Is':'is','IsNot':'isnot','Greater':'gt',
           'GreaterEqual':'ge','Less':'lt','LessEqual':'le','True':'truth',
           'False':'false','IsNone':'is','IsNotNone':'isnot','In':'contains',
           'NotIn':'excludes'}
ERRORS = {'Exception':None,'ValueError':'Exception','TypeError':'Exception',
          'LookupError':'Exception','IndexError':'LookupError','KeyError':'LookupError',
          'RuntimeError':'Exception','ZeroDivisionError':'ArithmeticError',
          'ArithmeticError':'Exception','AssertionError':'Exception'}


@dataclass
class Check:
    target: str
    op: str
    value: object
    size: bool=False

    def accept(self,y):
        if self.op=='raises':
            while y is not None:
                if y==self.value:
                    return True
                y=ERRORS.get(y)
            return False
        try:
            x=len(y) if self.size else y
            if self.op=='truth':
                return bool(x)
            if self.op=='false':
                return not x
            if self.op in ('contains','excludes'):
                return (self.value in x)==(self.op=='contains')
            return OPS[self.op](x,self.value)
        except (ValueError,TypeError):
            return None


def literal(node):
    # Flat built-in data only.
    atoms=(str,int,float,bool,type(None))
    if isinstance(node,ast.Call):
        if isinstance(node.func,ast.Name) and node.func.id=='set' and not node.args and not node.keywords:
            return set()
        raise ValueError
    value=ast.literal_eval(node)
    if type(value) in atoms:
        return value
    if type(value) in (list,tuple,set,dict) and len(value)<=80:
        if all(type(v) in atoms for v in value) and (type(value)!=dict or all(type(v) in atoms for v in value.values())):
            return value
    raise ValueError


def parse(line):
    if len(line)>3000:
        return
    try:
        stmt,=ast.parse(line.strip()).body
        val=None
        if isinstance(stmt,ast.Assert):
            expr=stmt.test
            if isinstance(expr,ast.Compare):
                opnode,=expr.ops
                op=type(opnode).__name__.lower()
                op={'gte':'ge','lte':'le','noteq':'ne'}.get(op,op)
                target=expr.left
                if op in ('in','notin'):
                    val=literal(target)
                    target=expr.comparators[0]
                    op='contains' if op=='in' else 'excludes'
                elif op in OPS:
                    val=literal(expr.comparators[0])
                else:
                    return
            elif isinstance(expr,ast.UnaryOp) and isinstance(expr.op,ast.Not):
                target,op=expr.operand,'false'
            elif isinstance(expr,(ast.Name,ast.Attribute,ast.Subscript,ast.Call)):
                target,op=expr,'truth'
            else:
                return
        elif isinstance(stmt,ast.Expr) and isinstance(stmt.value,ast.Call):
            call=stmt.value
            name=ast.unparse(call.func)
            if name=='self.assertRaises' and len(call.args)>=2 and not call.keywords:
                exc=ast.unparse(call.args[0])
                if exc in ERRORS:
                    return Check(ast.unparse(ast.Call(call.args[1],call.args[2:],[])),'raises',exc)
                return
            if not name.startswith('self.assert') or call.keywords:
                return
            method=name[len('self.assert'):]
            op=METHODS[method]
            args=call.args
            n=1 if method in ('True','False','IsNone','IsNotNone') else 2
            if len(args) not in (n,n+1):
                return
            target=args[0]
            if op in ('contains','excludes'):
                target,val=args[1],literal(args[0])
            elif n==2:
                val=literal(args[1])
        else:
            return
        if op in ('is','isnot') and type(val) not in (bool,type(None)):
            return
        size=isinstance(target,ast.Call) and ast.unparse(target.func)=='len' and len(target.args)==1 and not target.keywords
        if size:
            target=target.args[0]
        if isinstance(target,(ast.Name,ast.Attribute,ast.Subscript,ast.Call)):
            return Check(ast.unparse(target),op,val,size)
    except (SyntaxError,KeyError,ValueError,TypeError,RecursionError,OverflowError):
        return


def checks(lines):
    result=defaultdict(list)
    for line in lines:
        c=parse(line)
        if c:
            result[c.target].append(c)
    return result


def pairs(old,new):
    a,b=checks(old),checks(new)
    return [(a[t][0],b[t][0]) for t in sorted(a.keys() & b.keys()) if len(a[t])==len(b[t])==1]


def variants(x):
    yield x
    if type(x) in (int,float):
        yield from (x-1,x+1,0,-1,1)
    elif type(x) is str:
        yield from ('',x[:-1],x+'!',x.swapcase(),x[::-1],'#'+x[1:])
    elif type(x) in (list,tuple):
        yield from (x[:0],x[:-1],x[::-1],x+type(x)([None]))
        for i,item in enumerate(x):
            yield x[:i]+type(x)(['#' if item!='#' else '!'])+x[i+1:]
    elif type(x) is set:
        yield from (set(),x|{'#'})
        for item in sorted(x,key=repr):
            yield x-{item}
    elif type(x) is dict:
        yield from ({},dict(x,extra=True))
        for key,item in x.items():
            yield {k:v for k,v in x.items() if k!=key}
            yield {**x,key:'#' if item!='#' else '!'}


def probes(a,b):
    if 'raises' in (a.op,b.op):
        if a.op==b.op:
            yield from ERRORS
            yield None
        return
    for c in (a,b):
        if c.size:
            if type(c.value)==int and 0<=c.value<=100:
                for n in (max(0,c.value-1),c.value,c.value+1):
                    yield [None]*n
        else:
            yield from variants(c.value)
            if c.op in ('contains','excludes'):
                yield [c.value]
                yield [c.value,None]
    yield from (None,True,False,0,1,-1,'','x',[],[None],{},set(),())


def compare(a,b):
    if (a.op=='raises')!=(b.op=='raises'):
        return 'unknown',{}
    found={}
    valid=0
    for y in probes(a,b):
        before,after=a.accept(y),b.accept(y)
        if before is None or after is None:
            continue
        valid+=1
        if before!=after:
            found.setdefault('gain' if after else 'loss',y)
    return ('both' if len(found)==2 else next(iter(found),'same_sample' if valid else 'unknown')),found
