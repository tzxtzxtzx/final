"""Audit statement coverage separately from solver completeness."""
import ast
from autosmt import TEXT_LIMIT,groups,changes,blocks
from autosmt_sources import population,digest
from transfer_inputs import fragments
from benchmark import load,write


def inspect_pair(x,y):
    sides=[]
    targets=[]
    token=TEXT_LIMIT.set(4096)
    try:
        for src,hits in zip((x,y),changes(x,y)):
            trees=blocks(src)
            facts,n,m=groups(src,hits)
            lines={j for j,line in enumerate(src.splitlines(),1)
                   if j in hits and line.strip() and not line.strip().startswith('#')}
            spans=set()
            for tree,_ in trees:
                for node in ast.walk(tree):
                    if isinstance(node,ast.Assert) or (isinstance(node,ast.Expr)
                            and isinstance(node.value,ast.Call)
                            and ast.unparse(node.value.func).split('.')[-1].startswith('assert')):
                        spans.update(range(node.lineno,node.end_lineno+1))
            converted={line for terms in facts.values() for _,hit,line in terms if hit}
            starts={node.lineno for tree,_ in trees for node in ast.walk(tree)
                    if isinstance(node,ast.Assert) or (isinstance(node,ast.Expr)
                    and isinstance(node.value,ast.Call)
                    and ast.unparse(node.value.func).split('.')[-1].startswith('assert'))}
            targets.append({k for k,terms in facts.items() if any(hit for _,hit,_ in terms)})
            sides.append((int(len(trees)==1 and trees[0][1]=='full'),len(lines-spans),
                          n-m,len(starts-{line for terms in facts.values() for _,_,line in terms}),
                          len(converted)))
    finally:
        TEXT_LIMIT.reset(token)
    full,gaps,failed,skipped,hits=zip(*sides)
    return dict(full=min(full),gaps=sum(gaps),failed=sum(failed),skipped=sum(skipped),
                matched=int(bool(targets[0]) and targets[0]==targets[1]),
                bilateral=int(min(hits)>0))


def accepted(v):
    return int(all(int(v[k]) for k in ('full','matched','bilateral'))
               and not any(int(v[k]) for k in ('gaps','failed','skipped')))


def main():
    pool=population()
    lookup={(v['task'],v['file'],int(v['hunk'])):v for v in load('autosmt_units')
            if v['layer']=='reference' and int(v['paired'])}
    rows=[]
    for t in sorted({key[0] for key in lookup}):
        for f,k,x,y in fragments(pool[t]):
            v=lookup.get((t,digest(f.encode()),k))
            if not v:
                continue
            info=inspect_pair(x,y)
            rows.append(dict(task=t,unit=v['unit'],**info,pass_guard=accepted(info),
                             initial_failed=sum(int(v[s])-int(v[s+'_ir']) for s in ('old','new'))))
    if len(rows)!=len(lookup):
        raise ValueError('unmatched input')
    base=load('autosmt_results')
    extra={(v['unit'],v['group']):v for v in load('autosmt_text')}
    for v in rows:
        statuses=[]
        for r in base:
            if r['unit']!=v['unit']:
                continue
            e=extra.get((r['unit'],r['group']),{})
            status=r['status']
            if v['initial_failed']:
                status=e.get('extended') or 'needs_rerun'
            elif status=='unknown' and e and not e['conflicts']:
                status=e['status']
            statuses.append(status)
        v['eligible']=int(v['pass_guard'] and bool(statuses) and all(
            s in ('both','narrower','wider','equal') for s in statuses))
        v['outcomes']='|'.join(statuses) if v['eligible'] else ''
    write('semantic_guard.csv',rows)


if __name__=='__main__':
    main()
