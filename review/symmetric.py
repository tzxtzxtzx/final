"""Trace and final patch evidence for the same 182 runs."""
from pathlib import Path
import json
import re
import sys
from collections import defaultdict, Counter
import numpy as np
from scipy.stats import fisher_exact, binomtest
from check import OUT, read, save, check, positions, adjust
from trace26 import TREE
sys.path.insert(0,'src')
import events

D=Path('data')
METRICS=['edited','write','submitted','existing_change','new_test','removed_line','root_py']


def collect():
    rows=[]
    for r in read(Path('explore/patches.csv')):
        a,t=r['agent'],r['instance_id']
        main=r['sample']=='original'
        path=D/('raw' if main else 'validation/deep')/a/(t+'.json')
        folder=D/'oracle'/a/t if main else D/'extension'/t/a
        raw=json.loads(path.read_bytes())
        actions=[e for e in events.parse(a,t,raw) if e['event']!='error']
        patch=(folder/'patch.diff').read_text('utf8')
        files,added,_=positions(patch)
        changed=set()
        deleted=set()
        def test_delta(diff):
            items=[]
            for part in re.split('^diff --git ', diff, flags=re.M)[1:]:
                f=part.splitlines()[0].split(' b/')[1]
                if TREE.search(f):
                    items.extend((f,l) for l in part.splitlines() if l.startswith(('+','-'))
                                 and l[1:].strip() and not l.startswith(('+++','---')))
            return Counter(items)
        ref=D/'oracle/references'/(t+'.json') if main else D/'extension'/t/'reference/row.json'
        gold=json.loads(ref.read_bytes())['rows'][0]['row']
        check(gold['instance_id']==t,t)
        delta=test_delta(patch)
        common=delta & test_delta(gold['test_patch'])
        deleted={f for f,l in delta if l.startswith('-') and not l[1:].strip().startswith('#')}
        for part in re.split('^diff --git ',patch,flags=re.M)[1:]:
            f=part.splitlines()[0].split(' b/')[1]
            if TREE.search(f) and any(line.startswith(('+','-')) and line[1:].strip()
                                      and not line.startswith(('+++','---')) for line in part.splitlines()):
                changed.add(f)
        hits=[e for e in actions if e['event']=='edit' and not e['has_error']
              and any(TREE.search(f) for f in e['files'])]
        writes=[e for e in hits if e['subtype']!='restore']
        ev={f for e in hits for f in e['files'] if TREE.search(f)}
        def names(x):
            return '|'.join(sorted(x))
        success=json.loads((folder/'report.json').read_bytes())[t]['resolved']
        check(success==(r['status']=='success'),t)
        rows.append(dict(sample=r['sample'],agent=a,task=t,success=int(success),
                    edited=int(bool(hits)),write=int(bool(writes)),removed_line=int(bool(deleted)),
                    delta_lines=sum(delta.values()),common_lines=sum(common.values()),submitted=int(bool(changed)),
                    existing_change=int(bool(changed-added)),new_test=int(bool(changed&added)),
                    root_py=int(any('/' not in f and f.endswith('.py') for f in added)),
                    match=int(float(r['coverage'])==1 and int(r['context_overlap'])),
                    strict=int(r['actual_overlap']),steps='|'.join(str(e['step']) for e in hits),
                    touched=names(ev),existing_paths=names(changed-added),new_paths=names(changed&added),
                    blank_only=names({f for f in files if TREE.search(f)}-changed)))
    check(len(rows)==len({(r['agent'],r['task']) for r in rows})==182,'runs')
    for old in read(OUT/'trace26.csv'):
        x,=[r for r in rows if (r['agent'],r['task'])==(old['agent'],old['task'])]
        check(x['steps']==old['edit_steps'] and x['match'],old['id'])
    return rows


def test(rows):
    results=[]
    for name,group in [('original',[r for r in rows if r['sample']=='original']),
                       ('extension',[r for r in rows if r['sample']=='extension']),
                       ('aligned',[r for r in rows if r['sample']=='original' and r['match']]),
                       ('combined',rows)]:
        pairs=defaultdict(dict)
        for r in group:
            pairs[r['task']][r['success']]=r
        for scope in ['sweagent','openhands','paired']:
            family=[]
            for m in METRICS:
                rng=np.random.default_rng(2026)
                if scope=='paired':
                    ps=[(p[1][m],p[0][m]) for p in pairs.values() if len(p)==2]
                    x,y=map(list,zip(*ps))
                    draws=rng.choice(np.subtract(x,y),size=(10000,len(x))).mean(axis=1)
                    hi=sum(i>j for i,j in ps)
                    lo=sum(i<j for i,j in ps)
                    p=binomtest(hi,hi+lo).pvalue if hi+lo else 1.
                else:
                    x,y=[[r[m] for r in group if r['agent']==scope and r['success']==flag] for flag in (1,0)]
                    draws=(rng.choice(x,size=(10000,len(x))).mean(axis=1)
                           -rng.choice(y,size=(10000,len(y))).mean(axis=1))
                    hi=lo=''
                    p=fisher_exact([[sum(x),len(x)-sum(x)],[sum(y),len(y)-sum(y)]]).pvalue
                family.append(dict(sample=name,scope=scope,metric=m,success_hits=sum(x),success_n=len(x),
                                   failure_hits=sum(y),failure_n=len(y),only_success=hi,only_failure=lo,
                                   gap=sum(x)/len(x)-sum(y)/len(y),ci_low=np.quantile(draws,.025),ci_high=np.quantile(draws,.975),p=p))
            for row,p in zip(family,adjust([r['p'] for r in family])):
                results.append(dict(**row,holm7=p))
    save(OUT/'symmetric_tests.csv',results)


if __name__=='__main__':
    rows=collect()
    save(OUT/'symmetric_runs.csv',rows)
    test(rows)
