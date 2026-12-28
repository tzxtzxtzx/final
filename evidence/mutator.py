"""Generate localized, parse-verified single AST replacements without executing code."""
import ast
import copy
import hashlib
import re


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def apply_diff(text,diff):
    """Apply one unified diff, verifying context and hunk lengths."""
    lines=text.splitlines(True)
    out=[]
    pos=0
    added=set()
    if not diff.endswith('\n'):
        diff+='\n'
    hunks=re.split(r'(?m)^@@ ',diff)
    assert len(hunks)>1 and diff.count('diff --git ')==1
    for chunk in hunks[1:]:
        header,body=chunk.split('\n',1)
        m=re.match(r'-(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@',header)
        a,n,b,k=[int(x or 1) for x in m.groups()]
        start=a-1 if n else a
        assert pos<=start
        out.extend(lines[pos:start])
        pos=start
        assert len(out)==(b-1 if k else b)
        for l in body.splitlines(True):
            if l.startswith('\\ No newline'):
                if out and prev!='-':
                    out[-1]=out[-1].rstrip('\n')
                continue
            prev=l[0]
            if prev in ' -':
                assert lines[pos].rstrip('\n')==l[1:].rstrip('\n'),(pos,l)
                pos+=1
            if prev in ' +':
                out.append(l[1:])
            if prev=='+':
                added.add(len(out))
        # Some archive serializers drop trailing blank context, never synthesize edits.
        while pos<start+n and pos<len(lines) and not lines[pos].strip():
            out.append(lines[pos])
            pos+=1
        assert pos==start+n and len(out)==(b-1 if k else b)+k
    return ''.join(out+lines[pos:]),added


def alternatives(node,parent):
    if isinstance(parent,(ast.If,ast.IfExp,ast.Assert)) and node is parent.test:
        yield 'negate',ast.UnaryOp(ast.Not(),node)
    if isinstance(node,ast.Compare) and len(node.ops)==1:
        flip={ast.Eq:ast.NotEq,ast.Lt:ast.GtE,ast.LtE:ast.Gt,ast.In:ast.NotIn,ast.Is:ast.IsNot}
        flip.update({v:k for k,v in flip.items()})
        if type(node.ops[0]) in flip:
            yield 'compare',ast.Compare(node.left,[flip[type(node.ops[0])]()],node.comparators)
    if isinstance(node,ast.BoolOp):
        yield 'logic',ast.BoolOp(ast.Or() if isinstance(node.op,ast.And) else ast.And(),node.values)
    if isinstance(node,ast.Constant):
        if type(node.value)==bool:
            yield 'boolean',ast.Constant(not node.value)
        elif type(node.value)==int:
            yield 'boundary',ast.Constant(node.value+1)
    if isinstance(node,ast.BinOp) and isinstance(node.op,(ast.Add,ast.Sub)):
        yield 'arithmetic',ast.BinOp(node.left,ast.Sub() if isinstance(node.op,ast.Add) else ast.Add(),node.right)
    if isinstance(node,ast.Name) and node.id in ('min','max') and isinstance(parent,ast.Call) and parent.func is node:
        yield 'extreme',ast.Name('min' if node.id=='max' else 'max',ast.Load())
    if isinstance(parent,ast.Return) and parent.value is node and not isinstance(node,ast.Constant):
        yield 'return_none',ast.Constant(None)
    if isinstance(node,ast.Call) and not isinstance(parent,ast.Expr):
        yield 'call_none',ast.Constant(None)


def generate(text,added,task,limit=4):
    tree=ast.parse(text)
    lines=text.encode().splitlines(True)
    starts=[0]
    for line in lines:
        starts.append(starts[-1]+len(line))
    seen={digest(ast.dump(tree))}
    candidates=[]
    for parent in ast.walk(tree):
        for node in ast.iter_child_nodes(parent):
            if not isinstance(node,ast.expr):
                continue
            dist=min((abs(node.lineno-i) for i in added),default=99)
            if dist>3:
                continue
            for op,new in alternatives(node,parent):
                start=starts[node.lineno-1]+node.col_offset
                end=starts[node.end_lineno-1]+node.end_col_offset
                code=(text.encode()[:start]+('('+ast.unparse(new)+')').encode()+text.encode()[end:]).decode()
                try:
                    parsed=ast.parse(code)
                    compile(parsed,'<mutant>','exec')
                except (SyntaxError,ValueError):
                    continue
                expected=copy.deepcopy(tree,{id(node):new})
                key=digest(ast.dump(parsed))
                if key in seen or ast.dump(expected)!=ast.dump(parsed):
                    continue
                seen.add(key)
                candidates.append((dict(task=task,line=node.lineno,col=node.col_offset,operator=op,
                                        distance=dist,sha256=digest(code),rank=digest('2026/'+task+'/'+key)),code))
    used=set()
    ordered=[]
    while candidates:
        pick=min(candidates,key=lambda z:(z[0]['distance']!=0,z[0]['operator'] in used,z[0]['rank']))
        candidates.remove(pick)
        used.add(pick[0]['operator'])
        pick[0]['selected']=len(ordered)+1 if len(ordered)<limit else 0
        ordered.append(pick)
    return ordered
