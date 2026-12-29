"""Post-hoc sensitivity analysis. Keep the c546625 baseline untouched."""
import ast
import copy
from collections import Counter
import json
import textwrap
from autosmt import compare_unit,Substitute,path
from autosmt_sources import population,digest
from transfer_inputs import fragments,LOCAL
from context_inputs import LOCAL as DJANGO
from benchmark import load,write


def lower(src):
    """Inline fresh local aliases of constant-key paths defined earlier in this block."""
    tree=ast.parse(textwrap.dedent(src))
    count=0
    def visit(body):
        nonlocal count
        aliases={}
        assigned=set()
        out=[]
        for s in body:
            if isinstance(s,(ast.FunctionDef,ast.ClassDef)):
                s.body=visit(s.body)
                out.append(s)
                continue
            if isinstance(s,ast.Assign) and len(s.targets)==1 and isinstance(s.targets[0],ast.Name):
                name=s.targets[0].id
                node=s.value
                if isinstance(node,ast.Subscript) and name not in assigned:
                    base=node
                    while isinstance(base,ast.Subscript):
                        base=base.value
                    try:
                        path(node)
                    except ValueError:
                        base=None
                    if isinstance(base,ast.Name) and base.id in assigned and base.id!=name:
                        aliases[name]=Substitute(aliases).visit(copy.deepcopy(node))
                        assigned.add(name)
                        count+=1
                        continue
                assigned.add(name)
                aliases={}
            elif isinstance(s,ast.Assert) or (isinstance(s,ast.Expr) and isinstance(s.value,ast.Call)
                    and ast.unparse(s.value.func).split('.')[-1].startswith('assert')):
                s=Substitute(aliases).visit(s)
            else:
                aliases={}
                assigned.clear()
            out.append(s)
        return out
    tree.body=visit(tree.body)
    return ast.unparse(tree),count


def alias_probe(x,y):
    a,p=lower(x)
    b,q=lower(y)
    if p+q==0:
        return
    counts,results=compare_unit(a,b)
    return dict(aliases=p+q,untranslated=sum(i-j for i,j in counts),
                outcomes='|'.join(d['status'] for _,_,_,d in results) or 'no_changed_pair',
                shared_old_retained=int(set(a.splitlines())<=set(b.splitlines())))


def main():
    # Only revisit grouped rows originally called "wider".
    pool=population()
    units=load('autosmt_units')
    revised=[]
    for r in load('autosmt_results'):
        if r['status']!='wider' or max(int(r['left']),int(r['right']))<2 or r['layer']!='reference':
            continue
        u=units[int(r['unit'])-1]
        _,_,x,y=next(v for v in fragments(pool[r['task']])
                     if digest(v[0].encode())==u['file'] and str(v[1])==u['hunk'])
        probe=alias_probe(x,y)
        if probe:
            revised.append(dict(unit=r['unit'],task=r['task'],**probe))
    if revised:
        write('autosmt_alias.csv',revised)
    dev=[]
    for source,filename in [('other',LOCAL),('django',DJANGO)]:
        for j,(meta,x,y) in enumerate(json.loads(filename.read_bytes()),1):
            if not int(meta['removed']):
                continue
            counts,out=compare_unit(x,y)
            solved=[(l,h) for _,l,h,d in out if d['status'] in ('both','equal','narrower','wider')]
            dev.append(dict(sample=source,unit=j,task=meta['task'],source=meta['source'],paired=len(out),
                            solved=len(solved),joint=sum(max(pair)>1 for pair in solved)))
    write('autosmt_development.csv',dev)


if __name__=='__main__':
    main()
