"""Reconstruct inert text only. Run from repository root using the existing deepening cache."""
from pathlib import Path
from difflib import SequenceMatcher
import sys
from itertools import groupby

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent/'deepening'))
from corpus import CACHE, ROOT, base_key, gold, legacy_patch, positions, read, role
from process import gather
from replay import rebuild
from structural import sections
from check import check, save
from trace26 import TREE


def changes(before, after, reverse=False):
    # Opposite traversal exposes ambiguous alignments of repeated lines.
    a,b = [s.removesuffix('\n').split('\n') if s else [] for s in (before,after)]
    n = len(a)
    if reverse:
        a,b = a[::-1],b[::-1]
    start = end = 0
    while start < min(len(a),len(b)) and a[start]==b[start]:
        start += 1
    while end < min(len(a),len(b))-start and a[-end-1]==b[-end-1]:
        end += 1
    matcher = SequenceMatcher(None, a[start:len(a)-end], b[start:len(b)-end], autojunk=False)
    result = set()
    for kind,i,j,_,_ in matcher.get_opcodes():
        if kind=='equal':
            continue
        i,j = i+start,j+start
        if reverse:
            i,j = n-j,n-i
        result.update([2*i+1] if i==j else range(2*i+2,2*j+1,2))
    return result


def classify(seq):
    if not seq:
        return 'unknown'
    if seq[-1]:
        return 'interrupted' if False in seq[seq.index(True):] else 'sustained'
    return 'lost' if any(seq) else 'never'


def reconstruct(r, actions, reference):
    a,t = r['agent'],r['instance_id']
    patch = legacy_patch(r)
    files,added,actual = positions(patch)
    parts = sections(patch)
    src = sorted(f for f in files-added if role(t,f)=='source' and f.endswith('.py'))
    base,updates = {},[]
    for f in src:
        text = (CACHE/base_key(t,f)).read_text(encoding='utf-8-sig')
        base[f] = text
        status,snaps = rebuild(text,parts[f],f,[e for e in actions if e['src'] and f in e['files']])
        check(status=='ok',(t,a,status))
        updates.extend((step,f,s,flag) for step,s,flag in snaps)
    current = dict(base)
    target = {(f,i) for f,i in positions(reference)[2] if role(t,f)=='source' and f.endswith('.py')}
    check(bool(target), t)
    hits = [{f:set() for f in src} for _ in range(2)]
    versions,steps,tests = {},[],[]
    meta = dict(sample=r['sample'],task=t,agent=a,success=int(r['status']=='success'))
    def version(files):
        text = tuple(s.removesuffix('\n') for s in files.values())
        return versions.setdefault(text,len(versions))
    version(base)
    final = dict(base)
    for k,f,s,flag in sorted(updates):
        final[f] = s
    submitted = version(final)
    writes = [e['step'] for e in actions if e['event']=='edit' and not e['has_error']
              and any(TREE.search(f) for f in e['files'])]
    by_step = {k:list(items) for k,items in groupby(sorted(updates),key=lambda x:x[0])}
    for e in actions:
        k = e['step']
        if k in by_step:
            for _,f,s,flag in by_step[k]:
                current[f] = s
                for rev in range(2):
                    hits[rev][f] = {(f,i) for i in changes(base[f],s,rev)} & target
            x,y = [set().union(*h.values()) for h in hits]
            steps.append(dict(**meta,step=k,version=version(current),snapshot=flag,
                              forward=len(x),reverse=len(y),same_hits=int(x==y),
                              common=len(x&y),possible=len(x|y),gold=len(target)))
        if e['test'] in ('pass','fail'):
            tests.append(dict(**meta,step=k,summary=e['test'],version=version(current),
                              same_source=int(version(current)==submitted),
                              later_test_edit=int(any(i>k for i in writes)),
                              later_source_edit=int(k<max(by_step))))
    known = actual & target
    check(version(current)==submitted,t)
    forward = classify([z['forward']>0 for z in steps])
    reverse = classify([z['reverse']>0 for z in steps])
    agree = all(z['same_hits'] for z in steps) and x==known and y==known
    passes = [z for z in tests if z['summary']=='pass']
    stable = [z for z in passes if z['same_source'] and not z['later_test_edit']]
    row = dict(**meta,edits=len(steps),strict_snapshots=int(all(z['snapshot']=='match' for z in steps)),
               forward=forward,reverse=reverse,endpoint=int(x==known and y==known),
               path=forward if agree else 'uncertain',first_hit=next(
                   (z['step'] for z in steps if z['common'] and agree),None),
               final_hit=int(bool(known)),passes=len(passes),compatible=len(stable),
               pass_before_change=sum(1-z['same_source'] for z in passes),
               changed_test_after=sum(z['later_test_edit'] for z in passes),
               conflicting=int(bool(stable and any(z['step']>stable[-1]['step'] and
                   z['summary']=='fail' and z['same_source'] for z in tests))))
    return row,steps,tests


def main():
    refs = gold()
    pool = {(r['instance_id'],r['agent']):r for r in read(ROOT/'deepening/replay_runs.csv')}
    runs,steps,tests = [],[],[]
    for r,actions in gather():
        item = pool[r['instance_id'],r['agent']]
        if item['status']!='ok':
            continue
        run,s,v = reconstruct(r,actions,refs[r['instance_id']]['patch'])
        check(int(item['edits'])==len(s),run['task'])
        runs.append(run)
        steps.extend(s)
        tests.extend(v)
    check((len(pool),len(runs),len(steps))==(182,157,535),'scope')
    for name,rows in [('runs',runs),('steps',steps),('tests',tests)]:
        save(OUT/(name+'.csv'),rows)
        print(name,len(rows))


if __name__=='__main__':
    main()
