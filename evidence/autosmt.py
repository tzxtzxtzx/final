"""Static, typed Python assertion subset. Opaque observations are never evaluated."""
import ast
from contextvars import ContextVar

TEXT_LIMIT=ContextVar("text_limit", default=300)
from collections import defaultdict
import copy
from context_ast import blocks, changes, norm
import z3 as z


class Skip(ValueError):
    pass


def literal(n):
    if isinstance(n,ast.Set):
        raise Skip()
    try:
        obj=ast.literal_eval(n)
    except (TypeError,ValueError,SyntaxError,RecursionError):
        raise Skip()
    def ok(x):
        if type(x) in (tuple,list):
            return len(x)<=40 and all(ok(v) for v in x)
        if type(x)==dict:
            return len(x)<=40 and all(type(k)==str and ok(v) for k,v in x.items())
        return type(x) in (int,bool,str,type(None)) and len(str(x))<(TEXT_LIMIT.get() if type(x)==str else 300) and (
            type(x)!=str or ('\\u{' not in x and all(ord(c)<0x20000 for c in x)))
    if not ok(obj):
        raise Skip()
    return obj


def path(node):
    fields=[]
    while isinstance(node,ast.Subscript):
        key=literal(node.slice)
        if type(key) not in (int,str) or type(key)==int and key<0:
            raise Skip()
        fields.insert(0,key)
        node=node.value
    if not isinstance(node,(ast.Name,ast.Attribute,ast.Call)):
        raise Skip()
    return (norm(node),*fields)


OPS={ast.Eq:'eq',ast.NotEq:'ne',ast.Is:'is',ast.IsNot:'isnot',
     ast.Gt:'gt',ast.GtE:'ge',ast.Lt:'lt',ast.LtE:'le',ast.In:'has',ast.NotIn:'absent'}
METHODS={'assertEqual':'eq','assertNotEqual':'ne','assertIs':'is','assertIsNot':'isnot',
         'assertLess':'lt','assertLessEqual':'le','assertGreater':'gt','assertGreaterEqual':'ge',
         'assertIn':'has','assertNotIn':'absent','assertIsNone':'is','assertIsNotNone':'isnot',
         'assert_array_equal':'eq','assert_equal':'eq'}


def atom(node,op,v):
    size=isinstance(node,ast.Call) and norm(node.func)=='len' and len(node.args)==1 and not node.keywords
    if size:
        node=node.args[0]
        if type(v)!=int or op not in ('eq','ne','ge','gt','le','lt'):
            raise Skip()
    if op in ('is','isnot') and type(v) not in (bool,type(None)):
        raise Skip()
    return path(node),op,v,size


def expression(node):
    if isinstance(node,ast.BoolOp):
        if not isinstance(node.op,ast.And):
            raise Skip()
        return [a for child in node.values for a in expression(child)]
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute):
        if node.func.attr in ('startswith','endswith') and len(node.args)==1 and not node.keywords:
            return [atom(node.func.value,node.func.attr,literal(node.args[0]))]
    if not isinstance(node,ast.Compare) or len(node.ops)!=1:
        raise Skip()
    left,right=node.left,node.comparators[0]
    op=OPS[type(node.ops[0])]
    if op in ('has','absent'):
        return [atom(right,op,literal(left))]
    return [atom(left,op,literal(right))]


def extract(stmt):
    if isinstance(stmt,ast.Assert):
        return expression(stmt.test)
    c=stmt.value
    name=norm(c.func)
    method=name.split('.')[-1]
    if not name.startswith(('self.','np.testing.','numpy.testing.')) and method!=name:
        raise Skip()
    op=METHODS[method]
    if c.keywords:
        raise Skip()
    if method in ('assertIsNone','assertIsNotNone'):
        if len(c.args) not in (1,2):
            raise Skip()
        return [atom(c.args[0],op,None)]
    if len(c.args) not in (2,3):
        raise Skip()
    a,b=c.args[:2]
    if op in ('has','absent'):
        a,b=b,a
    if method in ('assert_array_equal','assert_equal') and not isinstance(b,(ast.Tuple,ast.List)):
        raise Skip()
    return [atom(a,op,literal(b))]


class Substitute(ast.NodeTransformer):
    def __init__(self,env):
        self.env=env

    def visit_Name(self,n):
        return self.env.get(n.id,n) if isinstance(n.ctx,ast.Load) else n


def groups(src,touched):
    out=defaultdict(list)
    attempts=converted=0
    def visit(body,scope,bindings=None,depth=0):
        nonlocal attempts,converted
        env=dict(bindings or {})
        epoch=0
        for s in body:
            if isinstance(s,ast.Assign) and len(s.targets)==1 and isinstance(s.targets[0],ast.Name):
                epoch+=1
                key=s.targets[0].id
                env.pop(key,None)
                try:
                    if type(literal(s.value)) in (int,str,bool,type(None)):
                        env[key]=s.value
                except (Skip,TypeError):
                    pass
                continue
            if isinstance(s,ast.For) and depth==0 and isinstance(s.target,ast.Name) and not s.orelse:
                if (isinstance(s.iter,(ast.Tuple,ast.List)) and len(s.iter.elts)<=16 and
                    all(isinstance(v,ast.Constant) and type(v.value) in (int,str) for v in s.iter.elts)
                    and all(isinstance(q,ast.Assert) for q in s.body)):
                    for item in s.iter.elts:
                        visit(s.body,scope+(norm(s.target)+'='+norm(item),),{**env,s.target.id:item},1)
                env.clear()
                continue
            if isinstance(s,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)):
                visit(s.body,scope+(s.name,))
                continue
            if not (isinstance(s,ast.Assert) or isinstance(s,ast.Expr) and isinstance(s.value,ast.Call)
                    and norm(s.value.func).split('.')[-1].startswith('assert')):
                if not isinstance(s,ast.Pass):
                    env.clear()
                    epoch+=1
                continue
            hit=bool(touched.intersection(range(s.lineno,s.end_lineno+1)))
            attempts+=int(hit)
            try:
                facts=extract(Substitute(env).visit(copy.deepcopy(s)))
                if len({p[0] for p,_,_,_ in facts})!=1:
                    raise Skip()
            except (KeyError,ValueError,TypeError,RecursionError):
                continue
            converted+=int(hit)
            for fact in facts:
                out[scope+(str(epoch),),fact[0][0]].append((fact,hit,s.lineno))
    for tree,mode in blocks(src):
        visit(tree.body,())
    return out,attempts,converted


class Model:
    def __init__(self):
        self.types={}
        self.v={}
        self.domain=[]
        self.keys=defaultdict(set)

    def var(self,p,k):
        if (p,k) not in self.v:
            self.v[p,k]={'num':z.Int,'size':z.Int,'str':z.String,'has':z.Bool,
                         'null':z.Bool,'bool':z.Bool}[k]('v'+str(len(self.v)))
            if k=='size':
                self.domain.append(self.v[p,k]>=0)
        return self.v[p,k]

    def use(self,p,k):
        if k!=self.types.setdefault(p,k):
            raise Skip()

    def valid(self,p):
        guards=[]
        for i in range(1,len(p)):
            key=p[i]
            if type(key)==int:
                self.use(p[:i],'sequence')
                guards.append(self.var(p[:i],'size')>key)
            else:
                self.use(p[:i],'dict')
                self.keys[p[:i]].add(key)
                guards.append(self.var(p[:i+1],'has'))
        return z.And(*guards)

    def eq(self,p,v):
        if v is None:
            self.use(p,'nullable')
            return self.var(p,'null')
        if type(v) in (list,tuple,dict):
            self.use(p,'dict' if type(v)==dict else 'sequence')
            self.use(p+(None,),type(v).__name__)
            items=v.items() if type(v)==dict else enumerate(v)
            return z.And(self.var(p,'size')==len(v),*[z.And(self.valid(p+(k,)),self.eq(p+(k,),x)) for k,x in items])
        kind={str:'str',bool:'bool',int:'num'}[type(v)]
        self.use(p,kind)
        return self.var(p,kind)==v

    def term(self,f):
        p,op,v,size=f
        valid=self.valid(p)
        if size:
            x=self.var(p,'size')
        elif op in ('eq','ne','is','isnot'):
            test=self.eq(p,v)
            return z.And(valid,z.Not(test) if op in ('ne','isnot') else test)
        elif op in ('has','absent','startswith','endswith'):
            if type(v)!=str:
                raise Skip()
            self.use(p,'str')
            x=self.var(p,'str')
            func={'has':z.Contains,'absent':z.Contains,'startswith':lambda a,b:z.PrefixOf(b,a),
                  'endswith':lambda a,b:z.SuffixOf(b,a)}[op]
            test=func(x,z.StringVal(v))
            return z.And(valid,z.Not(test) if op=='absent' else test)
        elif type(v)==int:
            self.use(p,'num')
            x=self.var(p,'num')
        else:
            raise Skip()
        return z.And(valid,{'eq':x==v,'ne':x!=v,'ge':x>=v,'gt':x>v,'lt':x<v,'le':x<=v}[op])

    def finish(self):
        for p,keys in self.keys.items():
            self.domain.append(self.var(p,'size')>=z.Sum([z.If(self.var(p+(k,),'has'),1,0) for k in keys]))
        for (p,k),v in list(self.v.items()):
            if k=='size':
                kind=self.types.get(p)
                if kind=='str':
                    self.domain.append(v==z.Length(self.var(p,'str')))
                elif kind not in (None,'dict','sequence'):
                    raise Skip()
        return z.And(*self.domain)


def solve(left,right):
    m=Model()
    old=z.And(*[m.term(f) for f in left])
    new=[m.term(f) for f in right]
    both=z.And(*new)
    domain=m.finish()
    solver=z.Solver()
    solver.set(timeout=500,random_seed=0)
    solver.add(domain)
    def check(test):
        solver.push()
        solver.add(test)
        result=str(solver.check())
        solver.pop()
        return result
    values=[check(t) for t in (old,both,z.And(both,z.Not(old)),z.And(old,z.Not(both)),
                                z.And(new[0],z.Not(old),z.Not(both)))]
    a,b,g,l,w=values
    if 'unknown' in values:
        status='unknown'
    elif 'unsat' in (a,b):
        status='empty'
    else:
        status={('sat','sat'):'both',('sat','unsat'):'wider',('unsat','sat'):'narrower',
                ('unsat','unsat'):'equal'}[g,l]
    return dict(status=status,old_sat=a,new_sat=b,escape=g,reject=l,blocked=w)


def compare_unit(x,y):
    sides=[groups(s,d) for s,d in zip((x,y),changes(x,y))]
    a,b=[v[0] for v in sides]
    rows=[]
    for key in sorted(a.keys()&b.keys()):
        if not any(hit for _,hit,_ in a[key]+b[key]):
            continue
        left,right=([f for f,_,_ in side[key]] for side in (a,b))
        try:
            row=solve(left,right)
        except (ValueError,KeyError,TypeError,z.Z3Exception):
            row=dict(status='unsupported',old_sat='',new_sat='',escape='',reject='',blocked='')
        rows.append((key,len(left),len(right),row))
    return [v[1:] for v in sides],rows
