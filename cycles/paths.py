"""Follow exact reconstructed states without using detection as the inclusion rule."""
from archive import HERE,ROOT,read,save
from collections import defaultdict
from episodes import decode


def walk(ref,g):
    roots={0:0}
    edges=set()
    paths=[]
    prev=0
    for k,a in sorted(ref.items()):
        root=roots[a] if a is not None else k
        roots[k]=root
        edge=(prev,root)
        paths.append(dict(step=k,origin=root,anchor=a,repeat=edge in edges))
        edges.add(edge)
        prev=root
    seen=set()
    for i,p in enumerate(paths):
        k,a=p['step'],p['anchor']
        if a is None:
            continue
        subsequent=paths[i+1:]
        home=p['origin']
        route=next((j for j,x in enumerate(paths) if x['step']>a),None)
        next_old=paths[route]['origin']
        known={0}|{x['origin'] for x in paths[:i+1]}
        if not subsequent:
            branch='no_next'
        elif subsequent[0]['origin']==next_old:
            branch='same_edge'
        elif subsequent[0]['origin'] in known:
            branch='other_old'
        else:
            branch='unseen'
        endpoint=paths[-1]['origin']
        old=[x for x in g[a:k-1] if x['phase']=='T']
        fail={x['request'] for x in old if x['test']=='fail'}
        later=[x for x in g[k:] if x['phase']=='T']
        pass_ids={x['request'] for x in later if x['test']=='pass' and not x['error']}
        evidence=bool(pass_ids & fail)
        revisit=any(x['origin']==home for x in subsequent)
        fresh=any(x['origin'] not in known for x in subsequent)
        repeated=any(x['repeat'] for x in subsequent)
        # Conservative screen for a repeated path confined to already-seen states.
        closed=repeated and not fresh and not evidence
        yield dict(step=k,anchor=a,branch=branch,first=int(not seen),again=int(revisit),edge=int(repeated),
                   new_state=int(fresh),new_endpoint=int(endpoint not in known),back_at_anchor=int(endpoint==home),
                   fail=int(bool(fail)),recovery=int(evidence),closed=int(closed),pass_later=int(bool(pass_ids)))
        seen.add(k)


def main():
    rows=[]
    for sample in ('development','new'):
        src=ROOT/'diagnostics' if sample=='development' else HERE
        seq=defaultdict(list)
        for r in read(src/('events.csv' if sample=='development' else 'steps.csv')):
            seq[r['agent'],r['instance_id']].append(r)
        refs=defaultdict(dict)
        for r in read(src/('revisits.csv' if sample=='development' else 'edits.csv')):
            if sample=='new' and not r['check']:
                continue
            a=r['prior_text_step' if sample=='development' else 'prior']
            refs[r['agent'],r['instance_id']][int(r['step'])]=int(a) if a else None
        for r in read(src/'runs.csv'):
            key=r['agent'],r['instance_id']
            g=decode(seq[key])
            ref=refs[key]
            if not ref or len(ref)!=sum(x['phase']=='S' for x in g):
                continue
            for z in walk(ref,g):
                rows.append(dict(sample=sample,batch=r.get('batch','development'),agent=key[0],instance_id=key[1],
                                 **z,resolved=int(r['resolved']) if r['resolved'] else None))
    save('exact_paths',rows)
    stats=[]
    for sample in ('development','new'):
        for cut in ('all','first'):
            group=[r for r in rows if r['sample']==sample and (cut=='all' or r['first'])]
            for key in ('overall','unseen','same_edge','other_old','no_next','first','second','snapshot'):
                sub=[x for x in group if key in ('overall',x['branch'],x['batch'])]
                if not sub:
                    continue
                stats.append(dict(sample=sample,unit=cut,group=key,n=len(sub),
                                  **{v:sum(x[v] for x in sub) for v in ('again','edge','new_state','new_endpoint',
                                    'back_at_anchor','fail','recovery','closed','pass_later')},
                                  labeled=sum(x['resolved'] is not None for x in sub),
                                  success=sum(x['resolved'] or 0 for x in sub)))
    save('path_summary',stats)


if __name__=='__main__':
    main()
