"""Read archived reports and prior local G test logs. No patch execution."""
import hashlib,json,re
from collections import defaultdict,Counter
from real_inputs import DATA,AGENTS,CASES,EXTRA,local,SUB
from contrast import write,OUT

TASKS=CASES+EXTRA
ID={t.split('-')[-1]:t for t in TASKS}
assert len(ID)==len(TASKS)


def canonical(s):
    m=re.fullmatch(r'(test\w*) \(([\w.]+)\)',s)
    if m:
        method,path=m.groups()
        if path.endswith('.'+method):
            path=path[:-len(method)-1]
        return path+'.'+method
    if re.fullmatch(r'[\w./-]+\.py::[\w:]+',s) or re.fullmatch(r'test\w+',s):
        return s
    return ''


def archive():
    ledger=[]
    groups=defaultdict(list)
    for t in TASKS:
        for agent in AGENTS:
            rp,pp=[local(agent,t,f) for f in ('report.json','patch.diff')]
            row=dict(task=t,agent=agent,status='missing',patch='',report='',target=0,regression=0,passed=0)
            ledger.append(row)
            if not rp.exists():
                continue
            r=json.loads(rp.read_bytes())[t]
            row['report']=hashlib.sha256(rp.read_bytes()).hexdigest()
            if not r.get('patch_successfully_applied'):
                row['status']='unapplied'
                continue
            if not pp.exists() or not pp.read_bytes().strip():
                row['status']='no_patch'
                continue
            row['patch']=hashlib.sha256(pp.read_bytes()).hexdigest()
            tests={}
            for key,name in [('FAIL_TO_PASS','target'),('PASS_TO_PASS','regression')]:
                for tag in ('success','failure'):
                    raw=r.get('tests_status',{}).get(key,{}).get(tag,[])
                    row[name if tag=='failure' else 'passed']+=len(raw)
                    for label in raw:
                        method=canonical(label)
                        if method:
                            value=(name,int(tag=='failure'))
                            if tests.setdefault(method,value)!=value:
                                tests[method]=None
            row['status']='success' if r['resolved'] else 'failure' if row['target']+row['regression'] else 'unconfirmed'
            if row['status'] in ('success','failure'):
                groups[t,row['patch']].append((row,tests))
    patches,events=[],[]
    for (t,key),items in groups.items():
        first,tests=items[0]
        signature=lambda r:tuple(r[k] for k in ('status','target','regression','passed'))
        if any(signature(r)!=signature(first) or x!=tests for r,x in items):
            for r,_ in items:
                r['status']='conflict'
            continue
        raw=local(first['agent'],t,'patch.diff').read_text(encoding='utf8')
        prefix={'django':'django/','sympy':'sympy/','scikit-learn':'sklearn/'}[t.split('__')[0]]
        parts=[]
        for chunk in raw.split('diff --git ')[1:]:
            name=chunk.splitlines()[0].partition(' b/')[2]
            if not name.startswith(prefix) or '/tests/' in name or '/test_' in name:
                continue
            edits=[s for s in chunk.splitlines() if s.startswith(('+','-')) and not s.startswith(('+++ ','--- '))]
            if edits:
                parts.append((name,edits))
        fingerprint=hashlib.sha256(json.dumps(sorted(parts)).encode()).hexdigest() if parts else ''
        patches.append(dict(fingerprint=fingerprint,task=t,patch=key,agents='|'.join(r['agent'] for r,_ in items),
                            status=first['status'],target=first['target'],regression=first['regression'],
                            passed=first['passed']))
        for method,value in tests.items():
            if value:
                events.append(dict(task=t,patch=key,method=method,kind=value[0],failed=value[1]))
    return ledger,patches,events


def observed(out):
    """Use explicit completion or failure only; skip docstrings without identities."""
    found={}
    for name,status in re.findall(r'^([\w./-]+\.py::[\w:]+) (PASSED|FAILED)',out,re.M):
        found[name]=int(status=='FAILED')
    for name,path,desc in re.findall(r'^(test\w*) \(([\w.]+)\)(.*)$',out,re.M):
        if desc.strip()=='... ok':
            found[canonical(name+' ('+path+')')]=0
    for name,path in re.findall(r'^(?:FAIL|ERROR): (test\w*) \(([\w.]+)\)',out,re.M):
        found[canonical(name+' ('+path+')')]=1
    return found


def logs():
    for p in sorted(DATA.glob('matrix-*-1.txt'))+ [DATA/'ast-old.log',DATA/'ast-new.log']:
        ast=p.suffix=='.log'
        for part in re.split('^RUN ' if ast else '^ROW ',p.read_text(encoding='utf-8-sig'),flags=re.M)[1:]:
            header,_,out=part.partition('\n')
            if ast:
                case,v,mode,repeat,code,_=header.split()
                if v!='G' or repeat!='0':
                    continue
            else:
                case,_,v,mode,_,code=header.split()
                if v!='0':
                    continue
            if mode!='ref' and not mode.startswith('m'):
                continue
            if code not in ('0','1') or ('Ran ' not in out and not re.search(r'1 (passed|failed)',out)):
                continue
            yield ID[case],mode,observed(out),'ast' if ast else 'manual'


def mutation():
    by=defaultdict(dict)
    result=[]
    for t,m,tests,source in logs():
        assert m not in by[t]
        by[t][m]=tests
    for t,runs in by.items():
        for method,hit in runs['ref'].items():
            if hit:
                continue
            mutants={m:v[method] for m,v in runs.items() if m!='ref' and method in v}
            if not mutants:
                continue
            result.append(dict(task=t,method=method,source='ast' if t in CASES and t.startswith('django') else 'manual',
                               total=len(mutants),hits=sum(mutants.values()),modes='|'.join(sorted(mutants)),
                               killed='|'.join(sorted(m for m,val in mutants.items() if val))))
    return result


if __name__=='__main__':
    ledger,patches,events=archive()
    tests=mutation()
    ids={(r['task'],r['method']) for r in tests}
    write('real_failures.csv',[e for e in events if e['failed']])
    write('real_configs.csv',[dict(agent=a,submission=SUB[a]) for a in AGENTS])
    for name,rows in [('ledger',ledger),('patches',patches),('mutations',tests),
                      ('matched',[e for e in events if (e['task'],e['method']) in ids])]:
        write('real_'+name+'.csv',rows)
        print(name,len(rows),len({r['task'] for r in rows}),Counter(r.get('status') for r in rows))
