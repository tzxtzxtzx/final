"""Exact text replay on submitted existing source files, with endpoint and snapshot checks."""
from collections import Counter

from corpus import CACHE, digest, file_index, gold, legacy_patch, panel, positions, role, save
from structural import apply_text, atoms, sections, signed, syntax
from process import compare_pairs, gather, study


def replace(text, old, new):
    if not old or text.count(old)!=1:
        raise ValueError('nonunique')
    return text.replace(old, new, 1)


def distance(a, b):
    return sum((a-b).values()) + sum((b-a).values())


def rebuild(base, patch, path, edits):
    expected = apply_text(base, patch)
    current = base
    snapshots = []
    for event in edits:
        if 'replace' not in event:
            return 'unsupported', []
        try:
            current = replace(current, *event['replace'])
        except ValueError:
            return 'nonunique', []
        check = 'none'
        diff = event.get('snapshot')
        if diff:
            try:
                lines = sections(diff).get(path)
                candidate = apply_text(base, lines) if lines else base
                check = 'match' if current.removesuffix('\n')==candidate.removesuffix('\n') else 'mismatch'
            except (IndexError, ValueError):
                check = 'unreadable'
        snapshots.append((event['step'], current, check))
    if current.removesuffix('\n')!=expected:
        return 'wrong_endpoint', snapshots
    if any(check=='mismatch' for _,_,check in snapshots):
        return 'snapshot_conflict', snapshots
    return 'ok', snapshots


def path_metrics(steps):
    """L1 path length, change cancellation and progress relative to the verified endpoint."""
    total = sum(s['change'] for s in steps)
    net = steps[-1]['net']
    assert total>=net and steps[-1]['remaining']==0
    return dict(edits=len(steps),path=total,net=net,cancel=1-net/total if total else None,
                first_retained=steps[0]['retained'],first_progress=steps[0]['progress'],
                retreat=sum(b['remaining']>a['remaining'] for a,b in zip(steps,steps[1:])),
                restores=int(any(x['net']==0 for x in steps[:-1])),
                revisits=int(len({x['state'] for x in steps})<len(steps)),
                before_end=int(any(x['remaining']==0 for x in steps[:-1])))


def measure(initial, changes):
    # Concatenate per-file signed changes relative to the base. A file's scope is in each key.
    updated, movements = {}, []
    baseline = {f:atoms(syntax(text)) for f,text in initial.items()}
    for step, f, text, check in sorted(changes):
        new = atoms(syntax(text))
        delta = distance(updated.get(f, baseline[f]), new)
        updated[f] = new
        now = Counter()
        for name, state in updated.items():
            now.update(signed(baseline[name], state, name))
        movements.append((step, check, delta, now))
    end = movements[-1][-1]
    seq = []
    for step, check, delta, now in movements:
        retained = sum((end & now).values())
        seq.append(dict(step=step,snapshot=check,change=delta,net=sum(now.values()),
                        remaining=distance(now,end),retained=retained/sum(now.values()) if now else None,
                        progress=retained/sum(end.values()) if end else None,
                        state=digest(repr(sorted(now.items(),key=repr)).encode())[:24]))
    return seq


def replay(items, index):
    rows, steps, runs, curves = [], [], [], []
    for r, events in items:
        t, a = r['instance_id'], r['agent']
        meta = dict(sample=r['sample'],instance_id=t,agent=a)
        text = legacy_patch(r)
        paths, added, _ = positions(text)
        submitted = {f for f in paths-added if role(t,f)=='source' and f.endswith('.py')}
        patches = sections(text)
        endpoint, changes = {}, []
        touched = {f for x in events if x['src'] for f in x['files'] if role(t,f)=='source'}
        for number, f in enumerate(sorted(submitted), 1):
            seq = [e for e in events if e['src'] and f in e['files']]
            base = (CACHE/index[t,f]).read_text(encoding='utf-8-sig')
            try:
                status, snaps = rebuild(base,patches[f],f,seq) if seq else ('no_editor',[])
            except ValueError:
                status, snaps = 'invalid_hunk', []
            if status=='ok':
                endpoint[f] = base
                changes.extend((step,f,state,check) for step,state,check in snaps)
            rows.append(dict(**meta,file_no=number,attempts=len(seq),status=status,
                             checks=sum(s=='match' for _,_,s in snaps),
                             conflicts=sum(s=='mismatch' for _,_,s in snaps)))
        reason = ('no_source' if not submitted else 'file_failed' if submitted!=set(endpoint)
                  else 'scope_mismatch' if submitted!=touched else 'ok')
        entry = dict(**meta,resolved=int(r['status']=='success'),submitted=len(submitted),touched=len(touched))
        stats = dict.fromkeys(('edits','path','net','cancel','first_retained','first_progress','retreat',
                              'restores','revisits','before_end','strict_snapshots'))
        if reason=='ok':
            try:
                seq = measure(endpoint, changes)
                stats.update(path_metrics(seq))
                stats['strict_snapshots'] = int(all(x['snapshot']=='match' for x in seq))
                if stats['net']>0:
                    for decile in range(11):
                        stop = decile*len(events)//10
                        state = next((x for x in reversed(seq) if x['step']<=stop),None)
                        curves.append(dict(**meta,decile=decile,resolved=entry['resolved'],edits=len(seq),
                                           progress=state['progress'] if state else 0,
                                           distance=(state['remaining']/stats['net']) if state else 1))
                steps.extend(dict(**meta,order=i,**x) for i,x in enumerate(seq,1))
            except (SyntaxError, ValueError, RecursionError):
                reason='ast_failure'
        runs.append(dict(**entry,status=reason,**stats))
    save('replay_files',rows)
    save('replay_steps',steps)
    save('progress',curves)
    save('replay_runs',runs)
    save('replay_pairs',compare_pairs(runs,['edits','cancel','first_progress','first_retained','retreat']))
    print('Replay', Counter(x['status'] for x in runs), flush=True)


def main():
    data = gather()
    study(data)
    index = {(t,f): k for t,f,k,_ in file_index(gold(),panel())}
    replay(data,index)


if __name__=='__main__':
    main()
