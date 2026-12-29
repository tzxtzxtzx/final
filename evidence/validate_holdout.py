"""Fixed trajectory check. Only parse archive text."""
import json
from statistics import mean
import numpy as np
from snapshots import scopes, TREE
from corpus import LEGACY, digest, source_edit, summaries, state_of
from sensitivity import query_kind
import events
from fetch_check import GROUPS, files
from contrast import write


def extract(group, t, raw, patch):
    traj = raw['trajectory']
    final = scopes(patch, t)
    if final is None:
        raise ValueError(t)
    actions = [e for e in events.parse('sweagent', t, raw) if e['event'] != 'error']
    src = max((e['step'] for e in actions if source_edit(e, t)), default=0)
    tests = max((e['step'] for e in actions if e['event']=='edit' and not e['has_error']
                 and any(TREE.search(f) for f in e['files'])), default=0)
    pool = [{}, {}, {}]
    commands = {}
    for e, (_, cmd, obs, _) in zip(actions, events.sweagent(raw), strict=True):
        if e['event'] != 'test' or query_kind(cmd):
            continue
        result = state_of(summaries(obs))
        if result not in ('pass', 'fail'):
            continue
        i, k = e['source_index'], e['step']
        a = scopes(traj[i-1]['state'].get('diff'), t) if i else None
        b = scopes(traj[i]['state'].get('diff'), t)
        stable = a is not None and b is not None and a[:2] == b[:2]
        ids = [m.setdefault(x,len(m)) for m,x in zip(pool,b)] if stable else ['']*3
        eq = [int(x==y) for x,y in zip(b,final)] if stable else ['']*3
        yield dict(sample=group, task=t, step=k, summary=result, stable=int(stable),
                   command=commands.setdefault(cmd.strip(), len(commands)),
                   src_id=ids[0], test_id=ids[1], other_id=ids[2],
                   source_equal=eq[0], test_equal=eq[1], other_equal=eq[2],
                   same_both=int(all(eq[:2])) if stable else '',
                   simple=int(k>=src), strict=int(k>=max(src,tests)))


def evaluate(t, rows):
    out = dict(task=t, repo=t.rsplit('-',1)[0], calls=len(rows))
    for key in ('simple','strict'):
        fp = sum(r[key]>r['same_both'] for r in rows)
        fn = sum(r[key]<r['same_both'] for r in rows)
        out.update({key+'_fp':fp, key+'_fn':fn, key+'_error':(fp+fn)/len(rows)})
    out['gain'] = out['simple_error']-out['strict_error']
    return out


def main(groups=GROUPS, prefix='check', inputs=files):
    manifest, calls, tasks, results, drops = [], [], [], [], []
    used = {r['instance_id'] for r in LEGACY}
    for group, ids in groups.items():
        for t in ids:
            assert t not in used
            used.add(t)
            (p,_),(q,_) = inputs(t)
            hashes = [digest(f.read_bytes()) if f.exists() else '' for f in (p,q)]
            status = 'missing'
            rows = []
            if all(hashes):
                patch = q.read_bytes().decode('utf8')
                status = 'invalid_patch' if scopes(patch,t) is None else 'ok'
                if status=='ok':
                    rows = list(extract(group,t,json.loads(p.read_bytes()),patch))
            calls.extend(rows)
            passes = [r for r in rows if r['summary']=='pass']
            ok = [r for r in passes if r['stable']]
            manifest.append(dict(sample=group,task=t,trace_sha256=hashes[0],patch_sha256=hashes[1],
                                 status=status,passes=len(passes),eligible=len(ok)))
            if ok:
                tasks.append(dict(sample=group, **evaluate(t,ok)))
        cohort = [r for r in tasks if r['sample']==group]
        if not cohort:
            continue
        d = [r['gain'] for r in cohort]
        boot = np.random.default_rng(2026).choice(d,(10000,len(d))).mean(axis=1)
        lo,hi = np.percentile(boot,[2.5,97.5])
        row = dict(sample=group,n=len(d),calls=sum(r['calls'] for r in cohort),
                   gain=mean(d),low=lo,high=hi,better=sum(x>0 for x in d),worse=sum(x<0 for x in d))
        for key in ('simple','strict'):
            for name in ('fp','fn'):
                col = key+'_'+name
                row[col] = sum(r[col] for r in cohort)
                row[col+'_macro'] = mean(r[col]/r['calls'] for r in cohort)
            row[key] = mean(r[key+'_error'] for r in cohort)
        results.append(row)
        print(row)
        for repo in sorted({r['repo'] for r in cohort}):
            rem = [r['gain'] for r in cohort if r['repo']!=repo]
            drops.append(dict(sample=group,excluded=repo,n=len(rem),gain=mean(rem) if rem else ''))
    for name, data in zip(('inputs','calls','tasks','metrics','omit'),(manifest,calls,tasks,results,drops)):
        if data:
            write(prefix+'_'+name+'.csv',data)


if __name__=='__main__':
    main()
