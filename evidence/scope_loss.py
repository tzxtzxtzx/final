"""Audit archived SWE-agent command transitions. Never execute logged commands."""
import json
import re
import sys
from benchmark import load
from hashlib import sha256
from contrast import write
from validate_holdout import events, query_kind, scopes, state_of, summaries
from snapshots import CACHE, DATA
from archive import BASE, IDS


def inputs():
    seen=set()
    initial={r['task']:r['sha256'] for r in load('scope_cohort')}
    extra='--extra' in sys.argv
    for root in [DATA/'replicate_clean',BASE/'sweagent',CACHE/'deep/sweagent',DATA/'raw/sweagent']:
        for p in sorted(root.glob('**/*__*.json') if root.name=='replicate_clean' else root.glob('*__*.json')):
            t=p.stem
            if t.startswith('django__') or t in seen:
                continue
            if (t in initial)==extra:
                continue
            if not extra and sha256(p.read_bytes()).hexdigest()!=initial[t]:
                continue
            try:
                raw=json.loads(p.read_bytes())
            except (ValueError, UnicodeError):
                print('Unreadable',t)
                continue
            if 'trajectory' in raw:
                seen.add(t)
                yield t,raw,p
    if not extra and seen!=set(initial):
        raise ValueError(sorted(set(initial)-seen))


def calls(t,raw):
    traj=raw['trajectory']
    actions=[e for e in events.parse('sweagent',t,raw) if e['event']!='error']
    for e,(_,cmd,obs,_) in zip(actions,events.sweagent(raw),strict=True):
        if e['event']!='test' or query_kind(cmd):
            continue
        result=state_of(summaries(obs))
        i=e['source_index']
        if not i or result not in ('pass','fail'):
            continue
        a,b=[scopes(traj[j]['state'].get('diff'),t) for j in (i-1,i)]
        if a is not None and a==b:
            yield e['step'],result,b,cmd.strip(),obs


def pairs(rows):
    # Adjacent stable, decidable calls only. No skipping past a source change.
    for x,y in zip(rows,rows[1:]):
        i,r,a,c,o=x
        j,s,b,d,q=y
        if r!=s and a[0]==b[0]:
            yield dict(first=i,second=j,transition=r+'_'+s,
                       same_command=int(c==d),same_tests=int(a[1]==b[1]),
                       same_other=int(a[2]==b[2]))


def failed(obs):
    return sorted(set(re.findall(r'(?m)^FAILED\s+(\S+::\S+)',obs)))


def single(before,after):
    """Only a direct pytest file to one top-level function in the same file."""
    pat=r'(?:^|\s)pytest\s+([a-zA-Z0-9_./-]+\.py)'
    x=re.search(pat+r'(?=\s|$)',before)
    y=re.search(pat+r'::(test_\w+)(?=\s|$)',after)
    if not x or not y or x[1]!=y[1] or any(s in after.split('pytest ')[-1] for s in ('|','&',';')):
        return ''
    if not all(tok.startswith('-') for tok in after[y.end():].split()):
        return ''
    return y[1]+'::'+y[2]


def audit(t,rows):
    indexed={x[0]:x for x in rows}
    for pair in pairs(rows):
        x,y=[indexed[pair[k]] for k in ('first','second')]
        bad=x if x[1]=='fail' else y
        ids=failed(bad[4])
        selected=single(x[3],y[3]) if pair['transition']=='fail_pass' and pair['same_tests'] else ''
        yield dict(task=t,**pair,single=selected,failed_nodes=len(ids),
                   node_digest=sha256('\n'.join(ids).encode()).hexdigest() if ids else '',
                   cmd_a=sha256(x[3].encode()).hexdigest(),cmd_b=sha256(y[3].encode()).hexdigest())


def main():
    cases,cohort=[],[]
    for t,raw,p in inputs():
        rows=list(calls(t,raw))
        cohort.append(dict(task=t,sha256=sha256(p.read_bytes()).hexdigest(),stable=len(rows)))
        cases.extend(audit(t,rows))
        # Private inspection material stays under ignored data/.
        if list(pairs(rows)):
            dest=DATA/'scope_review'
            dest.mkdir(exist_ok=True)
            (dest/(t+'.json')).write_text(json.dumps(rows),encoding='utf8')
    prefix='scope_extra_' if '--extra' in sys.argv else 'scope_'
    write(prefix+'cohort.csv',sorted(cohort,key=lambda r:r['task']))
    write(prefix+'pairs.csv',sorted(cases,key=lambda r:(r['task'],r['first'])))
    if '--extra' in sys.argv:
        initial={r['task'] for r in load('scope_cohort')}
        available={r['task'] for r in cohort}
        write('scope_attempts.csv',[dict(task=t,complete=int(t in available)) for t in IDS
                                    if not t.startswith('django__') and t not in initial])
    print(len(cohort),len(cases))


if __name__=='__main__':
    main()
