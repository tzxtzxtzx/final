"""Transfer the unique-failure warning to non-Django report panels without mutants."""
from collections import defaultdict, Counter
from benchmark import load, write


def family(agent):
    if agent.startswith('oh_') or agent=='openhands':
        return 'openhands'
    if agent.startswith('swe'):
        return 'sweagent'
    return agent.split('_')[0]


def evaluate():
    patches=defaultdict(lambda:defaultdict(set))
    for r in load('panel_records'):
        if r['status']=='failure':
            patches[r['task']][r['patch']].add(family(r['agent']))
    vectors=defaultdict(list)
    for r in load('panel_vectors'):
        vectors[r['task'],r['role']].append((r['vector'],int(r['count'])))
    for (task,role),rows in sorted(vectors.items()):
        keys=sorted(patches[task])
        # Requiring complete labels across submissions fixes the method set.
        if any('?' in v for v,_ in rows) or sum(n for _,n in rows)<2:
            continue
        assert all(len(v)==len(keys) for v,_ in rows)
        totals=[sum(n for v,n in rows if v[i]=='F') for i in range(len(keys))]
        for i,key in enumerate(keys):
            train=[j for j,k in enumerate(keys) if patches[task][k].isdisjoint(patches[task][key])]
            if not train:
                continue
            counts=Counter()
            for vector,n in rows:
                lost=vector[i]=='F' and totals[i]==1
                warn=any(vector[j]=='F' and totals[j]==1 for j in train)
                counts[('tp' if lost else 'fp') if warn else ('fn' if lost else 'tn')]+=n
            yield dict(task=task,role=role,patch=key,train=len(train),
                       **{k:counts[k] for k in ['tp','fp','fn','tn']})


def summarize(detail):
    for repo in ['ALL']+sorted({r['task'].split('__')[0] for r in detail}):
        for role in ['FAIL_TO_PASS','PASS_TO_PASS']:
            group=[r for r in detail if r['role']==role and
                   (repo=='ALL' or r['task'].startswith(repo+'__'))]
            if group:
                yield dict(repo=repo,role=role,tasks=len({r['task'] for r in group}),patches=len(group),
                           **{k:sum(r[k] for r in group) for k in ['tp','fp','fn','tn']})


if __name__=='__main__':
    detail=list(evaluate())
    write('decay_external.csv',detail)
    write('decay_transfer.csv',list(summarize(detail)))
