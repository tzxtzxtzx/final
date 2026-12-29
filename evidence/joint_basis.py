"""Construct restricted external requirements from the official test delta."""
import ast
import json
import re
import textwrap
from context_ast import blocks,norm,align
from context_inputs import LOCAL
from constraint_run import gold,load,write,digest


def reference_literals(patch):
    """Join adjacent quoted lines, but never across file/hunk/sign boundaries."""
    file=None
    buf=[]
    for line in patch.splitlines()+['']:
        if line.startswith('+++ b/'):
            file=line[6:]
        if line.startswith('+') and line[1:].strip().startswith(('"',"'")):
            buf.append(line[1:].strip())
            if not buf[-1].endswith(','):
                continue
        if buf:
            try:
                value=ast.literal_eval('('+' '.join(buf).removesuffix(',')+')')
                if isinstance(value,str):
                    yield file,value
            except (ValueError,SyntaxError):
                pass
            buf=[]


def diagnostic(text):
    m=re.search(r"\b(\w+)\[(\d+)\]' refers to '([^']+)'",text)
    if m:
        return m[1],int(m[2]),m[3]


def messages(src):
    for tree,_ in blocks(src):
        for n in ast.walk(tree):
            if isinstance(n,ast.Call) and norm(n.func)=='checks.Error' and n.args:
                if isinstance(n.args[0],ast.Constant) and isinstance(n.args[0].value,str):
                    yield n.args[0].value


def placeholders(patch):
    """Verify an explicit Django message template against the independent reference example."""
    for part in re.split('^@@ ',patch,flags=re.M)[1:]:
        text='\n'.join(l[1:] for l in part.splitlines()[1:] if l.startswith('+'))
        try:
            tree=ast.parse(textwrap.dedent(text))
        except SyntaxError:
            continue
        for fn in ast.walk(tree):
            if not isinstance(fn,ast.FunctionDef):
                continue
            templates=[]
            for n in ast.walk(fn):
                if isinstance(n,ast.Assign) and isinstance(n.value,ast.Call) and len(n.targets)==1:
                    for kw in n.value.keywords:
                        if kw.arg=='error_messages':
                            try:
                                tpl=ast.literal_eval(kw.value)['invalid_choice']
                            except (ValueError,SyntaxError,TypeError,KeyError):
                                continue
                            if isinstance(tpl,str) and '%(value)s' in tpl:
                                templates.append((norm(n.targets[0]),tpl))
            for call in ast.walk(fn):
                if isinstance(call,ast.Call) and norm(call.func)=='self.assertFormErrors' and len(call.args)==3:
                    try:
                        output=ast.literal_eval(call.args[0])
                        value=ast.literal_eval(call.args[2])
                    except (ValueError,SyntaxError):
                        continue
                    for var,tpl in templates:
                        if norm(call.args[1])==var+'.clean' and [tpl.replace('%(value)s',str(value))]==output:
                            yield tpl,value


def main():
    data=json.loads(LOCAL.read_bytes())
    ref=gold()
    rows=[]
    tasks=sorted({r['task'] for r in load('constraint_units')})
    for task in tasks:
        patch=ref[task]['test_patch']
        for tpl,value in placeholders(patch):
            rows.append(dict(task=task,unit=0,source='reference',basis='custom_template',
                             requirement=digest(tpl),before='',after='',exact='',
                             transfer='same_template_only'))
        specs=[(f,s,diagnostic(s)) for f,s in reference_literals(patch) if diagnostic(s)]
        if not specs:
            continue
        for j,(r,x,y) in enumerate(data,1):
            if r['task']!=task or not int(r['removed']):
                continue
            for f,text,(name,i,bad) in specs:
                if f!=r['file']:
                    continue
                prefix=f'{name}[{i}]'
                old=[s for s in messages(x) if prefix in s]
                new=[s for s in messages(y) if prefix in s]
                if len(old)!=1 or len(new)!=1 or old==new:
                    continue
                def bound(src):
                    for tree,_ in blocks(src):
                        for n in ast.walk(tree):
                            if isinstance(n,ast.Assign) and any(norm(t)==name for t in n.targets):
                                try:
                                    values=ast.literal_eval(n.value)
                                    if isinstance(values,(list,tuple)) and values[i]==bad:
                                        return True
                                except (IndexError,ValueError,SyntaxError):
                                    pass
                    return False
                rows.append(dict(task=task,unit=j,source=r['source'],basis='diagnostic_field',
                                 requirement=digest(text),before=int(repr(bad) in old[0]),
                                 after=int(repr(bad) in new[0]),exact=int(text==new[0]),
                                 transfer='same_field' if bound(x) and bound(y) else 'context_missing'))
    write('joint_basis.csv',rows)


if __name__=='__main__':
    main()
