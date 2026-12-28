"""Validation against SWE-agent's logged workspace diffs, independent of edit replay."""
import json
import re
from reconstruct import ROOT, OUT, CACHE, legacy_patch, role, TREE, read, save, check
from corpus import positions, gold, LEGACY, extra_trace, DATA
from process import trace


def scopes(diff, task):
    if not isinstance(diff,str) or (diff.strip() and not diff.startswith('diff --git ')):
        return None
    parts = [[],[],[]]
    for chunk in re.split('^diff --git ',diff,flags=re.M)[1:]:
        header,_,body = chunk.partition('\n')
        left,marker,f = header.partition(' b/')
        if not marker or left!='a/'+f or not body.strip():
            return None
        kind = 1 if TREE.search(f) else 0 if role(task,f)=='source' else 2
        if kind!=2 and 'Binary files ' in body:
            return None
        # Archive serialization drops trailing blank context when a file is last.
        # Preserve +/- blank edits, metadata and blob IDs. Never strip actual changes.
        lines = chunk.splitlines()
        while lines and not lines[-1].strip():
            lines.pop()
        parts[kind].append('\n'.join(lines))
    return tuple(tuple(sorted(group)) for group in parts)


def collect(targets):
    frozen = {(r['instance_id'],r['agent'],r['artifact']):r['sha256']
              for r in read(ROOT/'results/paired_60/inputs.csv')}
    proxy = {(r['task'],int(r['step'])):r for r in read(OUT/'tests.csv') if r['agent']=='sweagent'}
    calls,flips,states = [],[],[]
    for r in LEGACY:
        if r['agent']!='sweagent':
            continue
        t = r['instance_id']
        path = DATA/'raw/sweagent'/(t+'.json') if r['sample']=='original' else CACHE/extra_trace(t,'sweagent')
        raw = json.loads(path.read_bytes())['trajectory']
        actions = trace(r,frozen)
        patches = [x['state'].get('diff') for x in raw]
        final = scopes(legacy_patch(r),t)
        check(final is not None,t)
        meta = dict(sample=r['sample'],task=t,success=int(r['status']=='success'))
        previous = {}
        pool = [dict(),dict(),dict()]
        for e in actions:
            i,k = e['source_index'],e['step']
            if e['test'] not in ('pass','fail'):
                continue
            a = scopes(patches[i-1],t) if i else None
            b = scopes(patches[i],t)
            stable = a is not None and b is not None and a[:2]==b[:2]
            key = (t,k)
            pred = proxy.get(key)
            fields = dict(source_equal='',test_equal='',other_equal='',same_both='',
                          src_id='',test_id='',other_id='')
            if stable:
                ids = [m.setdefault(x,len(m)) for m,x in zip(pool,b)]
                fields.update(source_equal=int(b[0]==final[0]),test_equal=int(b[1]==final[1]),
                              other_equal=int(b[2]==final[2]),same_both=int(b[:2]==final[:2]),
                              src_id=ids[0],test_id=ids[1],other_id=ids[2])
                cmd = raw[i]['action'].strip()
                if cmd in previous:
                    step,state,old = previous[cmd]
                    if state!=e['test']:
                        flips.append(dict(**meta,prior=step,step=k,before=state,after=e['test'],
                                          source_changed=int(old[0]!=b[0]),tests_changed=int(old[1]!=b[1]),
                                          other_changed=int(old[2]!=b[2])))
                previous[cmd] = k,e['test'],b
            calls.append(dict(**meta,step=k,summary=e['test'],stable=int(stable),**fields,
                              proxy=int(pred['same_source']=='1' and pred['later_test_edit']=='0') if pred else ''))
        seen = []
        for i,diff in enumerate(patches):
            scope = scopes(diff,t)
            if scope is not None and scope[0]:
                loc = set()
                for part in scope[0]:
                    loc.update(positions('diff --git '+part)[2])
                seen.append((i+1,bool(loc & targets[t])))
        known = set()
        for part in final[0]:
            known.update(positions('diff --git '+part)[2])
        valid = all(scopes(d,t) is not None for d in patches)
        first = next((k for k,hit in seen if hit),'')
        states.append(dict(**meta,complete=int(valid),first=first,final_hit=int(bool(known & targets[t])),
                           end_agrees=int(scopes(patches[-1],t) is not None and scopes(patches[-1],t)[0]==final[0])))
    check(len(states)==91,'SWE runs')
    for name,rows in [('snapshots',calls),('switches',flips),('paths',states)]:
        save(OUT/(name+'.csv'),rows)
        print(name,len(rows))


if __name__=='__main__':
    targets = {t:positions(v['patch'])[2] for t,v in gold().items()}
    collect(targets)
