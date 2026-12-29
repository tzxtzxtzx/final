"""Compare root pooling and path-based components, preserving unmatched old statements."""
import json
from whole_score import game,Skip,z
from whole_inputs import LOCAL,DATA,signature,load,write
from autosmt import groups,changes,TEXT_LIMIT,blocks
from autosmt_sources import population,digest
from transfer_inputs import fragments
from whole_binding import fingerprints,compare


def linked(a,b):
    for p,*_ in a:
        for q,*_ in b:
            n=min(len(p),len(q))
            if p[:n]==q[:n]:
                return True
    return False


def components(lines):
    remaining=list(range(len(lines)))
    while remaining:
        part=[remaining.pop(0)]
        for i in part:
            for j in remaining.copy():
                if linked(lines[i],lines[j]):
                    part.append(j)
                    remaining.remove(j)
        yield sorted(part)


def analyze(x,y,key,summary,contrib,visible=False):
    limit=TEXT_LIMIT.set(4096)
    try:
        sides=[groups(s,touched) for s,touched in zip((x,y),changes(x,y))]
    finally:
        TEXT_LIMIT.reset(limit)
    a,b=[s[0] for s in sides]
    if not a.keys()&b.keys():
        return
    env=fingerprints(x),fingerprints(y)
    intact=all(len(trees)==1 and trees[0][1]=='full' for trees in (blocks(x),blocks(y)))
    for k in sorted(a.keys()&b.keys()):
        def byline(side):
            out={}
            for q,hit,line in side[k]:
                if hit or visible:
                    out.setdefault(line,[]).append(q)
            return out
        old,new=byline(a),byline(b)
        if visible and (not any(h for _,h,_ in a[k]+b[k]) or all(h for _,h,_ in a[k]+b[k])):
            continue
        if not old or not new:
            continue
        lines=list(old.values())+list(new.values())
        parts=list(components(lines))
        for mode,indices in [('root',list(range(len(lines))))]+(
                [('path',p) for p in parts] if len(parts)>1 else []):
            left=[lines[i] for i in indices if i<len(old)]
            right=[lines[i] for i in indices if i>=len(old)]
            row=dict(**key,view='visible' if visible else 'changed',group=signature(repr(k)),mode=mode,components=len(parts),
                     binding=compare(k[1],*env,old,new),full_parse=int(intact),
                     block=indices[0],unconverted=sum(n-m for _,n,m in sides),
                     old=len(left),new=len(right),atoms='',status='unpaired')
            for method in ('coarse','fine','balanced'):
                row[method]=''
            row.update(joint='',smallest='',sets='')
            summary.append(row)
            if not left or not right:
                continue
            try:
                g=game(left,right)
            except (Skip,TypeError,z.Z3Exception):
                row['status']='budget' if len(right)>8 else 'unresolved'
                continue
            r=g['fine']
            row.update(status='ok',atoms=g['atoms'],joint=r['synergy'],smallest=r['size'],
                       sets='|'.join(str(s) for s in r['sets']))
            for method in ('coarse','fine','balanced'):
                row[method]=str(g[method]['score'])
            for pos,line in enumerate([j-len(old) for j in indices if j>=len(old)]):
                phi,loss,alone=r['parts'][pos]
                contrib.append(dict(row=len(summary),player=pos,source_line=list(new)[line],fine=str(phi),
                                    coarse=str(g['coarse']['parts'][pos][0]),
                                    balanced=str(g['balanced']['parts'][pos][0]),
                                    loss=str(loss),alone=str(alone)))


def both(x,y,key,summary,contrib):
    analyze(x,y,key,summary,contrib)
    analyze(x,y,key,summary,contrib,True)


def main():
    pool=population()
    rows=[]
    parts=[]
    for v in load('autosmt_units'):
        if not int(v['paired']) or v['layer']!='reference':
            continue
        _,_,x,y=next(w for w in fragments(pool[v['task']])
                     if digest(w[0].encode())==v['file'] and str(w[1])==v['hunk'])
        both(x,y,dict(task=v['task'],source='reference',agent='gold',unit=v['unit'],delta=''),rows,parts)
    for t,a,src,f,k,x,y in json.loads((DATA/'semantic_local.json').read_bytes()):
        if src=='trace':
            continue  # full edit contexts below replace the stripped trace fragments
        analyze('\n'.join(x),'\n'.join(y),dict(task=t,source=src,agent=a,unit=k,
                delta=signature(json.dumps([x,y]))),rows,parts)
    for v,x,y in json.loads((DATA/'whole_context.json').read_bytes())+json.loads(LOCAL.read_bytes()):
        both(x,y,dict(task=v['task'],source=v.get('source','expanded'),agent=v['agent'],unit=v['step'],delta=v['delta']),rows,parts)
    write('whole_groups.csv',rows)
    write('whole_credit.csv',parts)


if __name__=='__main__':
    main()
